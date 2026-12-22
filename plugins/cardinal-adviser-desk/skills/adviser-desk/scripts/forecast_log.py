#!/usr/bin/env python3
"""Append-only forecast log with scoring. Standard library only; no network."""
import argparse, csv, datetime as dt, hashlib, math, os, sys

FROZEN = ["id", "created", "ticker", "direction", "prob", "entry", "horizon_end", "benchmark",
          "bench_entry", "bear", "base", "bull", "signal", "thesis", "invalidation"]
FIELDS = FROZEN + ["fingerprint", "status", "resolved_on", "exit", "bench_exit", "error_category", "note"]
RELATIVE = ("outperform", "underperform")
ERRORS = ("none", "valuation", "timing", "macro", "catalyst", "data", "other")


def fingerprint(row):
    return hashlib.sha256("\x1f".join(row[f] for f in FROZEN).encode()).hexdigest()[:16]


def load(path, must_exist=True):
    if not os.path.exists(path):
        if must_exist:
            sys.exit(f"error: no log at {path}")
        return []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            sys.exit("error: this file does not have the expected log columns")
        return list(reader)


def save(path, rows):
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def positive(text):
    v = float(text)
    if not math.isfinite(v) or v <= 0:
        raise argparse.ArgumentTypeError("must be a positive number")
    return v


def probability(text):
    v = float(text)
    if not 0 < v < 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return v


def add(a):
    rows = load(a.log, must_exist=False)
    if a.horizon_end <= a.created:
        sys.exit("error: horizon end must be after the forecast date")
    if a.direction in RELATIVE and not (a.benchmark and a.bench_entry):
        sys.exit("error: relative forecasts need --benchmark and --bench-entry")
    targets = [x for x in (a.bear, a.base, a.bull) if x is not None]
    if targets != sorted(targets):
        sys.exit("error: targets must satisfy bear <= base <= bull")
    row = dict.fromkeys(FIELDS, "")
    row["id"] = f"F{max([int(r['id'][1:]) for r in rows], default=0) + 1:04d}"
    for k in FROZEN[1:]:
        v = getattr(a, k)
        row[k] = "" if v is None else str(v)
    row["ticker"] = row["ticker"].upper()
    row["fingerprint"], row["status"] = fingerprint(row), "open"
    save(a.log, rows + [row])
    print(f"recorded {row['id']} {row['ticker']} {row['direction']} p={row['prob']} by {row['horizon_end']}")


def find(rows, id_):
    for r in rows:
        if r["id"] == id_:
            if r["status"] != "open":
                sys.exit(f"error: {id_} is already {r['status']}")
            if fingerprint(r) != r["fingerprint"]:
                sys.exit(f"error: {id_} was edited after it was recorded")
            return r
    sys.exit(f"error: no forecast {id_}")


def resolve(a):
    rows = load(a.log)
    r = find(rows, a.id)
    if a.date < dt.date.fromisoformat(r["horizon_end"]):
        sys.exit("error: the horizon has not ended; early resolution would bias the record")
    if r["direction"] in RELATIVE and not a.bench_exit:
        sys.exit("error: this forecast needs --bench-exit")
    r.update(status="resolved", resolved_on=str(a.date), exit=str(a.exit),
             bench_exit=str(a.bench_exit or ""), error_category=a.error_category, note=a.note)
    save(a.log, rows)
    print(f"{a.id}: {'HIT' if outcome(r) else 'MISS'}, return {float(r['exit'])/float(r['entry'])-1:+.1%}")


def void(a):
    rows = load(a.log)
    r = find(rows, a.id)
    r.update(status="void", resolved_on=str(a.date), note=a.reason)
    save(a.log, rows)
    print(f"{a.id}: void, kept in the log")


def outcome(r):
    move = float(r["exit"]) / float(r["entry"]) - 1
    if r["direction"] in RELATIVE:
        move -= float(r["bench_exit"]) / float(r["bench_entry"]) - 1
    return int(move > 0 if r["direction"] in ("up", "outperform") else move < 0)


def score(a):
    rows = load(a.log)
    edited = [r["id"] for r in rows if fingerprint(r) != r["fingerprint"]]
    good = [r for r in rows if r["id"] not in edited]
    done = [r for r in good if r["status"] == "resolved"]
    overdue = [r["id"] for r in good if r["status"] == "open" and r["horizon_end"] <= str(a.date)]
    voided = [r["id"] for r in good if r["status"] == "void"]
    print(f"forecasts {len(rows)} | resolved {len(done)} | open {sum(r['status']=='open' for r in good)} "
          f"| overdue {overdue or 'none'} | void {voided or 'none'} | edited and excluded {edited or 'none'}")
    if not done:
        print("No resolved forecasts yet: accuracy is unknown.")
        return
    n = len(done)
    p = [float(r["prob"]) for r in done]
    y = [outcome(r) for r in done]
    brier = sum((q - o) ** 2 for q, o in zip(p, y)) / n
    print(f"hit rate {sum(y)}/{n} = {sum(y)/n:.0%} | average stated probability {sum(p)/n:.0%}")
    print(f"Brier {brier:.3f} (coin flip 0.250; lower is better)")
    print("calibration (stated -> happened):")
    for lo in range(0, 10, 2):
        idx = [i for i in range(n) if lo / 10 <= p[i] < (lo + 2) / 10]
        if idx:
            print(f"  {lo*10}-{lo*10+20}%: {sum(p[i] for i in idx)/len(idx):.0%} -> "
                  f"{sum(y[i] for i in idx)/len(idx):.0%} (n={len(idx)})")
    t = [r for r in done if r["base"]]
    if t:
        err = sum(abs(float(r["base"]) / float(r["exit"]) - 1) for r in t) / len(t)
        naive = sum(abs(float(r["entry"]) / float(r["exit"]) - 1) for r in t) / len(t)
        print(f"base target error {err:.1%} vs no-change forecast {naive:.1%} (n={len(t)})")
    c = [r for r in done if r["bear"] and r["bull"]]
    if c:
        inside = sum(float(r["bear"]) <= float(r["exit"]) <= float(r["bull"]) for r in c)
        print(f"ended inside bear-bull range {inside}/{len(c)}")
    for key in ("signal", "error_category"):
        groups = {}
        for r, o in zip(done, y):
            groups.setdefault(r[key] or "unspecified", []).append(o)
        print(f"by {key}: " + ", ".join(f"{k} {sum(v)}/{len(v)}" for k, v in sorted(groups.items())))
    if n < 30:
        print(f"CAUTION: {n} resolved forecasts is too few to show skill (30 minimum).")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    today = dt.date.today()
    day = dt.date.fromisoformat
    def command(name, fn):
        s = sub.add_parser(name)
        s.add_argument("--log", default="forecasts.csv")
        s.set_defaults(fn=fn)
        return s
    s = command("add", add)
    s.add_argument("--ticker", required=True)
    s.add_argument("--direction", required=True, choices=("up", "down") + RELATIVE)
    s.add_argument("--prob", required=True, type=probability)
    s.add_argument("--entry", required=True, type=positive)
    s.add_argument("--horizon-end", required=True, type=day)
    s.add_argument("--created", type=day, default=today)
    for k in ("bear", "base", "bull", "bench-entry"):
        s.add_argument("--" + k, type=positive)
    for k in ("benchmark", "signal", "thesis", "invalidation"):
        s.add_argument("--" + k, default="")
    s = command("resolve", resolve)
    s.add_argument("--id", required=True)
    s.add_argument("--exit", required=True, type=positive)
    s.add_argument("--bench-exit", type=positive)
    s.add_argument("--error-category", default="none", choices=ERRORS)
    s.add_argument("--note", default="")
    s.add_argument("--date", type=day, default=today)
    s = command("void", void)
    s.add_argument("--id", required=True)
    s.add_argument("--reason", required=True)
    s.add_argument("--date", type=day, default=today)
    s = command("score", score)
    s.add_argument("--date", type=day, default=today)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
