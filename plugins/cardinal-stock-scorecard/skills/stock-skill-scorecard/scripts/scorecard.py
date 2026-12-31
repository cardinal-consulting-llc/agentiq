#!/usr/bin/env python3
"""Lock in stock calls from several AI skills, then grade them all by the same rules.

    scorecard.py open   season.json --log card.jsonl     start a season; its rules cannot change afterwards
    scorecard.py enter  skill.json  --log card.jsonl     add a skill, or a new version of one, from now on
    scorecard.py call   calls.json  --log card.jsonl     lock one skill's calls for a round
    scorecard.py import decision-log.jsonl --log card.jsonl --skill ID --bench PRICE [--asof DATE]
                                                         lock calls from a chained verdict log (format in references/formats.md)
    scorecard.py prices prices.json --log card.jsonl     record the closing prices for one checkpoint
    scorecard.py due    --log card.jsonl                 what is due next
    scorecard.py score  --log card.jsonl [--md FILE] [--json FILE]
    scorecard.py verify --log card.jsonl

File formats are in references/formats.md. Standard library only; makes no network calls.
"""
import argparse, calendar, datetime as dt, hashlib, json, math, os, pathlib, random, sys

CLASSES = {"LONG": 1, "AVOID": -1, "NEUTRAL": 0, "NONE": 0}
CALL_LATE = 4         # days after the price date that a call may still be locked (covers a long weekend)
PRICE_WINDOW = 5      # days after the due date from which a checkpoint close may come
MIN_CALLS = 30        # finished LONG or AVOID calls needed before any verdict
MIN_ROUNDS = 3        # finished rounds that do not overlap needed before any verdict
SHUFFLES = 5000       # at least; more when many skills and checkpoints are being compared
ALPHA = .01           # strict on purpose: results are looked at again every round, and industries move together
SEED = 20300102


class Bad(Exception):
    pass


def need(ok, msg):
    if not ok:
        raise Bad(msg)


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def sha(x):
    return hashlib.sha256(canon(x).encode("utf-8")).hexdigest()


def clock():
    """The real date, unless a test clock is set. Entries made on a test clock are marked for good."""
    t = os.environ.get("SCORECARD_TEST_TODAY")
    return (dt.date.fromisoformat(t), True) if t else (dt.date.today(), False)


def day(text, name):
    try:
        return dt.date.fromisoformat(text)
    except (TypeError, ValueError):
        raise Bad(f"{name}: write dates as YYYY-MM-DD")


def num(x, name, zero=False):
    need(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x), f"{name} must be a number")
    need(x > 0 or (zero and x == 0), f"{name} must be above zero" + (" or zero" if zero else ""))
    return float(x)


def keys(obj, must, may, name):
    need(isinstance(obj, dict), f"{name} must be an object")
    missing, extra = set(must) - set(obj), set(obj) - set(must) - set(may)
    need(not missing, f"{name} is missing: {', '.join(sorted(missing))}")
    need(not extra, f"{name} has unknown fields: {', '.join(sorted(extra))}")


def months_on(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


# ---------- the sealed log ----------
def read(path):
    p = pathlib.Path(path)
    need(p.exists(), f"no log at {path}")
    prev, out = "0" * 64, []
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        try:
            r = json.loads(line)
            good = r["n"] == i and r["previous"] == prev and sha({k: v for k, v in r.items() if k != "seal"}) == r["seal"]
        except (ValueError, KeyError, TypeError):
            good = False
        need(good, f"the log was changed at line {i}")
        prev = r["seal"]
        out.append(r)
    need(out, "the log is empty")
    return out


def write(path, rows, kind, body):
    today, test = clock()
    if rows:
        need(today.isoformat() >= rows[-1]["recorded"], "the clock is earlier than the last entry")
    e = {"n": len(rows) + 1, "previous": rows[-1]["seal"] if rows else "0" * 64, "kind": kind, "recorded": today.isoformat(), "body": body}
    if test:
        e["test_clock"] = True
    e["seal"] = sha(e)
    with open(path, "a", encoding="utf-8") as f:
        f.write(canon(e) + "\n")
    print(f"Entry {e['n']} locked. Seal: {e['seal'][:16]}")
    return e


# ---------- state ----------
def check_skill(s):
    keys(s, ["id", "version", "scale", "conflict"], ["target_rule", "source"], "skill")
    need(isinstance(s["id"], str) and s["id"].strip(), "skill id is empty")
    need(isinstance(s["conflict"], str) and s["conflict"].strip(), f"{s['id']}: write the conflict of interest, or \"none\"")
    need(isinstance(s["scale"], dict), f"{s['id']}: scale must map the skill's own words to {', '.join(CLASSES)}")
    for w, c in s["scale"].items():
        need(c in CLASSES, f"{s['id']}: \"{w}\" maps to {c}, which is not one of {', '.join(CLASSES)}")
    folded = [w.strip().upper() for w in s["scale"]]
    need(len(set(folded)) == len(folded), f"{s['id']}: the scale lists a word twice")
    if "target_rule" in s:
        keys(s["target_rule"], ["long_at", "avoid_at"], [], f"{s['id']} target_rule")
        r = s["target_rule"]
        need(all(isinstance(r[k], (int, float)) for k in r) and r["avoid_at"] < r["long_at"], f"{s['id']}: avoid_at must be below long_at")
    need(s["scale"] or "target_rule" in s, f"{s['id']}: give a scale, a target_rule or both")
    return s


def state(rows):
    need(rows[0]["kind"] == "open", "the log does not start with a season")
    season = rows[0]["body"]
    skills = {s["id"]: {**s, "since": season["opened"]} for s in season["skills"]}
    rounds, closes = {}, {}
    for r in rows[1:]:
        b = r["body"]
        if r["kind"] == "enter":
            skills[b["id"]] = {**b, "since": r["recorded"]}
        elif r["kind"] == "call":
            rounds.setdefault(b["date"], {"bench": b["bench"], "prices": b["prices"], "calls": {}})["calls"][b["skill"]] = b["calls"]
        elif r["kind"] == "prices":
            closes[(b["round"], b["months"])] = b
    return season, skills, rounds, closes


# ---------- commands ----------
def open_season(data, log):
    need(not pathlib.Path(log).exists(), "that log already exists; a season is opened once")
    keys(data, ["name", "opened", "benchmark", "checkpoints", "tickers", "chosen_by", "skills"], ["note", "compete"], "season")
    need(data.get("compete", "index") in ("index", "group"), "compete is index or group")
    today, _ = clock()
    need(day(data["opened"], "opened") == today, f"opened must be today, {today}")
    c = data["checkpoints"]
    need(isinstance(c, list) and c and all(isinstance(m, int) and not isinstance(m, bool) and 1 <= m <= 60 for m in c) and c == sorted(set(c)), "checkpoints: whole months, rising, e.g. [1, 3, 6, 12]")
    t = data["tickers"]
    need(isinstance(t, list) and len(t) >= 5 and all(isinstance(x, str) and x.strip() for x in t) and len(set(t)) == len(t), "tickers: at least five, none twice")
    need(data["benchmark"] not in t, "the benchmark cannot also be graded")
    need(isinstance(data["chosen_by"], str) and data["chosen_by"].strip(), "chosen_by: say what rule picked the stocks")
    need(isinstance(data["skills"], list) and data["skills"], "skills: at least one")
    ids = [check_skill(s)["id"] for s in data["skills"]]
    need(len(set(ids)) == len(ids), "two skills share an id")
    write(log, [], "open", data)


def enter(data, log):
    rows = read(log)
    _, skills, _, _ = state(rows)
    check_skill(data)
    need(data["id"] not in skills, f"{data['id']} is already entered. Give a new version its own id, such as {data['id']}-v2")
    write(log, rows, "enter", data)


def translate(skill, c, price):
    """The class comes from rules locked before the call, never from a judgment made now."""
    keys(c, ["ticker"], ["raw", "target", "prob"], "call")
    t = c["ticker"]
    need(("raw" in c) != ("target" in c), f"{t}: give raw (the skill's own word) or target (its price target), not both")
    if "target" in c:
        need("target_rule" in skill, f"{t}: {skill['id']} has no target_rule, so a price target cannot be graded")
        up = num(c["target"], f"{t} target", zero=True) / price - 1
        r = skill["target_rule"]
        cls = "LONG" if up >= r["long_at"] - 1e-12 else "AVOID" if up <= r["avoid_at"] + 1e-12 else "NEUTRAL"
        out = {"target": c["target"], "class": cls}
    else:
        table = {w.strip().upper(): k for w, k in skill["scale"].items()}
        w = str(c["raw"]).strip().upper()
        need(w in table, f"{t}: \"{c['raw']}\" is not in {skill['id']}'s locked scale. Record what the skill said; if it gave no call, use the word set for that")
        out = {"raw": c["raw"], "class": table[w]}
    if "prob" in c:
        need(isinstance(c["prob"], (int, float)) and 0 <= c["prob"] <= 1, f"{t}: prob is from 0 to 1")
        out["prob"] = c["prob"]
    return out


def call(data, log):
    rows = read(log)
    season, skills, rounds, _ = state(rows)
    keys(data, ["skill", "date", "bench", "prices", "calls"], ["note"], "calls file")
    need(data["skill"] in skills, f"{data['skill']} is not entered in this season")
    skill = skills[data["skill"]]
    today, _ = clock()
    d = day(data["date"], "date")
    need(d <= today, "that date is in the future")
    need((today - d).days <= CALL_LATE, f"those calls are {(today - d).days} days old. They must be locked within {CALL_LATE} days, or they could be chosen after the fact")
    need((d - day(skill["since"], "since")).days >= -CALL_LATE, f"{skill['id']} entered on {skill['since']}; earlier rounds cannot be filled in")
    want = set(season["tickers"])
    need(isinstance(data["prices"], dict) and set(data["prices"]) == want, "prices must cover exactly the season's stocks")
    prices = {t: num(p, f"{t} price") for t, p in data["prices"].items()}
    bench = num(data["bench"], "bench")
    got = [c.get("ticker") for c in data["calls"]] if isinstance(data["calls"], list) else []
    need(len(got) == len(set(got)) and set(got) == want, "every stock needs one call, including the ones the skill passed on. Missing: " + (", ".join(sorted(want - set(got))) or "none") + "; extra or repeated: " + (", ".join(sorted({str(x) for x in got if x not in want or got.count(x) > 1})) or "none"))
    r = rounds.get(data["date"])
    if r:
        need(data["skill"] not in r["calls"], f"{data['skill']} already has calls locked for {data['date']}")
        need(r["bench"] == bench and r["prices"] == prices, "prices differ from the ones already locked for this round. All skills start from the same prices")
    calls = {c["ticker"]: translate(skill, c, prices[c["ticker"]]) for c in data["calls"]}
    body = {"skill": data["skill"], "date": data["date"], "bench": bench, "prices": prices, "calls": calls}
    if "note" in data:
        body["note"] = data["note"]
    write(log, rows, "call", body)
    n = {k: sum(c["class"] == k for c in calls.values()) for k in CLASSES}
    print(f"{data['skill']}, round {data['date']}: " + ", ".join(f"{k} {v}" for k, v in n.items()))


def import_verdicts(path, log, skill, bench, asof):
    """Reads another tool's own chained log and refuses it if any line was altered."""
    prev, got = "0" * 64, []
    for i, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        try:
            r = json.loads(line)
            good = r["n"] == i and r["previous"] == prev and sha({k: v for k, v in r.items() if k != "sha"}) == r["sha"]
        except (ValueError, KeyError, TypeError):
            good = False
        need(good, f"the verdict log was changed at line {i}, or is not in the expected format")
        prev = r["sha"]
        got.append(r)
    got = [r for r in got if asof in (None, r["asof"])]
    need(got, "no verdicts for that date")
    r = got[-1]
    season = state(read(log))[0]
    rows = {v[0]: v for v in r["verdicts"] if v[0] in season["tickers"]}
    for t in season["tickers"]:
        need(t in rows, f"the verdict log has no {t} on {r['asof']}")
        need(rows[t][2] is not None, f"the verdict log has no price for {t}; use the call command instead")
    call({"skill": skill, "date": r["asof"], "bench": bench, "prices": {t: float(rows[t][2]) for t in rows},
          "calls": [{"ticker": t, "raw": rows[t][1]} for t in rows], "note": "verdict log entry " + r["sha"][:16]}, log)


def record_prices(data, log):
    rows = read(log)
    season, _, rounds, closes = state(rows)
    keys(data, ["round", "months", "date", "bench", "stocks", "source"], ["note"], "prices file")
    need(data["round"] in rounds, f"no round on {data['round']}")
    need(data["months"] in season["checkpoints"], f"{data['months']} is not one of this season's checkpoints")
    need((data["round"], data["months"]) not in closes, "that checkpoint is already recorded and cannot be replaced")
    today, _ = clock()
    d, due = day(data["date"], "date"), months_on(day(data["round"], "round"), data["months"])
    need(d <= today, "that date is in the future")
    need(0 <= (d - due).days <= PRICE_WINDOW, f"use the close on {due}, or the next session within {PRICE_WINDOW} days")
    need(isinstance(data["stocks"], dict) and set(data["stocks"]) == set(season["tickers"]), "every stock needs a price. Use 0 for a total loss, or the payout for a takeover. Missing: " + ", ".join(sorted(set(season["tickers"]) - set(data["stocks"]))))
    for t, x in {**data["stocks"], season["benchmark"]: data["bench"]}.items():
        keys(x, ["close"], ["paid", "why"], t)
        num(x["close"], f"{t} close", zero=True)
        num(x.get("paid", 0), f"{t} paid", zero=True)
        need(x["close"] > 0 or x.get("why"), f"{t}: a close of zero needs a why")
    need(isinstance(data["source"], str) and data["source"].strip(), "source: say where the prices came from")
    write(log, rows, "prices", data)


def due(log):
    season, skills, rounds, closes = state(read(log))
    today, _ = clock()
    if not rounds:
        print("No calls yet. Next: lock the first round.")
    if rounds:
        print(f"Next round: the close on {months_on(day(max(rounds), 'round'), season['checkpoints'][0])}, or the next session. Any earlier and it overlaps the last one.")
    for d in sorted(rounds):
        absent = [s for s in skills if s not in rounds[d]["calls"] and skills[s]["since"] <= d]
        if absent:
            print(f"Round {d}: no calls from {', '.join(absent)}")
        for m in season["checkpoints"]:
            if (d, m) not in closes:
                on = months_on(day(d, "round"), m)
                print(f"Round {d}, {m}-month check: " + (f"OVERDUE, was due {on}" if (today - on).days > PRICE_WINDOW else f"ready, due {on}" if today >= on else f"due {on}"))


# ---------- grading ----------
def total(start, x):
    return (x["close"] + x.get("paid", 0)) / start - 1


def separate(dates, months):
    """The rounds, earliest first, whose holding periods do not overlap."""
    out, free = [], None
    for d in sorted(dates):
        if free is None or day(d, "round") >= free:
            out.append(d)
            free = months_on(day(d, "round"), months)
    return out


def mean(xs):
    xs = list(xs)
    return math.fsum(xs) / len(xs) if xs else None


def edge(rounds_data):
    """Average over every stock of (+1 LONG, -1 AVOID, 0 otherwise) x (stock return minus index return)."""
    return mean(CLASSES[k] * e for r in rounds_data for k, e in r)


def within(rounds_data):
    """The same rounds with the group's own average return taken off instead of the index's."""
    out = []
    for r in rounds_data:
        g = mean(e for _, e in r)
        out.append([(k, e - g) for k, e in r])
    return out


def shuffle_p(rounds_data, tries=1):
    """How often the same mix of calls, dealt to the round's stocks at random, does at least as well."""
    rng, real, hits = random.Random(SEED), edge(rounds_data), 0
    n = max(SHUFFLES, 400 * tries)
    for _ in range(n):
        fake = []
        for r in rounds_data:
            ks = [k for k, _ in r]
            rng.shuffle(ks)
            fake.append(list(zip(ks, [e for _, e in r])))
        hits += edge(fake) >= real - 1e-12
    return (hits + 1) / (n + 1)


def grade(rows):
    season, skills, rounds, closes = state(rows)
    today, _ = clock()
    group = season.get("compete", "index") == "group"
    out = {"season": season["name"], "benchmark": season["benchmark"], "tickers": len(season["tickers"]), "chosen_by": season["chosen_by"], "asof": today.isoformat(),
           "compete": season.get("compete", "index"), "seal": rows[-1]["seal"], "test_clock": any(r.get("test_clock") for r in rows), "skills": [{k: s[k] for k in ("id", "version", "conflict", "since")} for s in skills.values()], "checkpoints": []}
    for m in season["checkpoints"]:
        done = sorted(d for d, k in closes if k == m)
        overdue = [d for d in rounds if d not in done and (today - months_on(day(d, "round"), m)).days > PRICE_WINDOW]
        table = []
        for s in skills:
            open_to = [d for d in done if skills[s]["since"] <= d or s in rounds[d]["calls"]]
            mine = [d for d in done if s in rounds[d]["calls"]]
            if not open_to:
                continue
            data, probs = {}, []
            for d in mine:
                c, r = closes[(d, m)], rounds[d]
                b = total(r["bench"], c["bench"])
                data[d] = []
                for t, x in sorted(r["calls"][s].items()):
                    e = total(r["prices"][t], c["stocks"][t]) - b
                    data[d].append((x["class"], e))
                    if "prob" in x:
                        probs.append((x["prob"], e > 0))
            flat = [z for d in mine for z in data[d]]
            by = {k: [e for c, e in flat if c == k] for k in CLASSES}
            directional = len(by["LONG"]) + len(by["AVOID"])
            right = sum(e > 0 for e in by["LONG"]) + sum(e < 0 for e in by["AVOID"])
            sep = separate(mine, m)
            sep_data = [data[d] for d in sep]
            sep_calls = sum(CLASSES[k] != 0 for r in sep_data for k, _ in r)
            row = {"skill": s, "rounds": len(mine), "rounds_missed": len(open_to) - len(mine), "separate_rounds": len(sep), "calls": len(flat), "directional": directional, "right": right,
                   "edge": mean(CLASSES[k] * e for k, e in flat), "group_edge": edge(within([data[d] for d in mine])) if mine else None, "separate_group_edge": edge(within(sep_data)) if sep_data else None, "everything": mean(e for _, e in flat), "long_avg": mean(by["LONG"]), "avoid_avg": mean(by["AVOID"]), "neutral_avg": mean(by["NEUTRAL"] + by["NONE"]),
                   "beat_index": sum(e > 0 for _, e in flat), "separate_edge": edge(sep_data) if sep_data else None, "separate_everything": mean(e for r in sep_data for _, e in r), "separate_calls": sep_calls, "p": None,
                   "brier": mean((p - y) ** 2 for p, y in probs), "brier_n": len(probs)}
            if sep_calls >= MIN_CALLS and len(sep) >= MIN_ROUNDS:
                row["p"] = shuffle_p(sep_data, len(skills) * len(season["checkpoints"]))
            table.append(row)
        for row in table:
            if row["p"] is None:
                row["verdict"] = "TOO EARLY"
            else:
                row["p_adjusted"] = min(1.0, row["p"] * len(skills) * len(season["checkpoints"]))   # one lucky winner among many tries proves nothing
                row["verdict"] = "AHEAD" if row["p_adjusted"] < ALPHA and (row["separate_group_edge"] > 0 if group else row["separate_edge"] > max(0.0, row["separate_everything"])) else "NO EDGE SHOWN"
        by_edge = "group_edge" if group else "edge"
        table.sort(key=lambda r: (r[by_edge] is None, -(r[by_edge] or 0), r["skill"]))
        out["checkpoints"].append({"months": m, "finished_rounds": done, "overdue": overdue, "rows": table})
    return out


def pct(x):
    return "n/a" if x is None else f"{x * 100:+.1f}%"


def markdown(g):
    L = [f"# {g['season']}: scorecard", ""]
    if g["test_clock"]:
        L += ["**TEST DATA. Some entries were made on a test clock. Do not publish this as a real result.**", ""]
    L += [f"As of {g['asof']}. {g['tickers']} stocks against {g['benchmark']}, dividends included. Stocks chosen by: {g['chosen_by']}. Log seal: `{g['seal'][:16]}`", ""]
    for c in g["checkpoints"]:
        L += [f"## {c['months']}-month check", ""]
        if c["overdue"]:
            L += [f"**Overdue, not yet graded: {', '.join(sorted(c['overdue']))}**", ""]
        if not c["rows"]:
            L += ["No finished rounds yet.", ""]
            continue
        L += ["| Skill | Edge in group | Edge vs index | Buying everything | Its buys | Its avoids | Passed on | Right | Rounds | Verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
        for r in c["rows"]:
            miss = f" ({r['rounds_missed']} missed)" if r["rounds_missed"] else ""
            L.append(f"| {r['skill']} | {pct(r['group_edge'])} | {pct(r['edge'])} | {pct(r['everything'])} | {pct(r['long_avg'])} | {pct(r['avoid_avg'])} | {pct(r['neutral_avg'])} | {r['right']} of {r['directional']} | {r['rounds']}{miss} | {r['verdict']} |")
        L.append("")
        if len({(r["rounds"], r["rounds_missed"]) for r in c["rows"]}) > 1:
            L += ["Skills were graded on different rounds, so their numbers are not directly comparable.", ""]
        for r in c["rows"]:
            if r["brier_n"]:
                L += [f"{r['skill']} gave odds on {r['brier_n']} calls. Brier score {r['brier']:.3f}; always saying 50% scores 0.250, and lower is better.", ""]
    L += ["## How to read this", "",
          "- **Edge in group:** did it pick the better stocks on this list? Measured against owning the whole list equally, so buying everything scores zero." + (" **Skills are ranked on this.**" if g["compete"] == "group" else ""),
          "- **Edge vs index:** the average gap to the index per stock, counted for a buy, against an avoid, and as zero when the skill passed. Passing on everything scores zero.",
          "- **Buying everything:** what owning all the stocks equally did against the index. A skill that does not beat this added nothing by choosing.",
          "- **Its buys, its avoids, passed on:** how those stocks did against the index. Good avoids are negative.",
          f"- **TOO EARLY:** fewer than {MIN_CALLS} finished calls or {MIN_ROUNDS} rounds that do not overlap. The order in the table means nothing yet.",
          ("- **AHEAD:** picked better within the group than random picking would, after" if g["compete"] == "group" else "- **AHEAD:** beat the index, beat buying everything, and beat random picking, after") + " allowing for the number of skills and checkpoints tried. It can still be luck: in tests, skills with no ability earned it about 1% to 4% of the time over six rounds. **NO EDGE SHOWN:** it did not, which is not proof that it is useless.",
          "- Stocks in one industry move together, so the real evidence is weaker than the number of calls suggests.", "",
          "## Conflicts of interest", ""]
    L += [f"- {s['id']} (version {s['version']}, since {s['since']}): {s['conflict']}" for s in g["skills"]]
    L += ["", "Research on past calls, not investment advice. Past results do not predict future ones.", ""]
    return "\n".join(L)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="cmd", required=True)
    for c in ("open", "enter", "call", "import", "prices", "due", "score", "verify"):
        p = s.add_parser(c)
        if c in ("open", "enter", "call", "import", "prices"):
            p.add_argument("file")
        p.add_argument("--log", required=True)
        if c == "import":
            p.add_argument("--skill", required=True); p.add_argument("--bench", required=True, type=float); p.add_argument("--asof")
        if c == "score":
            p.add_argument("--md"); p.add_argument("--json")
    o = a.parse_args()
    try:
        load = lambda: json.loads(pathlib.Path(o.file).read_text(encoding="utf-8"))
        if o.cmd == "import":
            import_verdicts(o.file, o.log, o.skill, o.bench, o.asof)
        elif o.cmd in ("open", "enter", "call", "prices"):
            {"open": open_season, "enter": enter, "call": call, "prices": record_prices}[o.cmd](load(), o.log)
        elif o.cmd == "due":
            due(o.log)
        elif o.cmd == "verify":
            r = read(o.log)
            print(f"{len(r)} entries, chain intact. Seal: {r[-1]['seal']}")
        else:
            g = grade(read(o.log))
            text = markdown(g)
            if o.json:
                pathlib.Path(o.json).write_text(json.dumps(g, indent=1), encoding="utf-8")
            if o.md:
                pathlib.Path(o.md).write_text(text, encoding="utf-8")
            print(text)
    except (Bad, OSError, ValueError) as e:
        sys.exit(f"REFUSED: {e}")


if __name__ == "__main__":
    main()
