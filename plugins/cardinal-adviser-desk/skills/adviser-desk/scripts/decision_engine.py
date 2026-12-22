#!/usr/bin/env python3
"""Apply the published status rules and rank quality, return and readiness separately. No network."""
import datetime as dt, hashlib, json, math, sys

NAMES = ["Refresh market data", "Scan recent news", "Check upcoming catalysts", "Determine market regime",
         "Audit fundamentals", "Calculate valuation", "Analyze technical structure", "Evaluate portfolio fit",
         "Run critic review", "Publish final rankings"]
STATUSES = ("RUN", "PARTIAL", "NOT RUN")
MIN_RR = 2.0
MIN_STOP = 0.03
ORDER = ["Buy-ready", "Hold", "Wait", "Hold (review)", "Avoid", "Invalidated"]


def fail(msg):
    sys.exit(f"error: {msg}")


def number(c, key):
    v = c.get(key)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        fail(f"{c['ticker']}: {key} must be a positive number")
    return v


def reward_risk(entry, target, stop):
    return (target - entry) / (entry - stop) if stop < entry < target else None


def value_price(c):
    """Highest price that still offers MIN_RR to the target, given the invalidation level."""
    t, s = c.get("target"), c.get("invalidation")
    return (t + MIN_RR * s) / (1 + MIN_RR) if t and s and t > s else None


def check(c):
    if not c.get("ticker"):
        fail("every candidate needs a ticker")
    t = c["ticker"]
    for k in ("price", "invalidation", "target"):
        number(c, k)
    if c.get("price") is None:
        fail(f"{t}: price is required")
    if c.get("evidence", "low") not in ("low", "medium", "high"):
        fail(f"{t}: evidence must be low, medium or high")
    if c.get("critic", "conditional") not in ("pass", "conditional", "fail"):
        fail(f"{t}: critic must be pass, conditional or fail")
    for k in ("held", "trigger_met"):
        if not isinstance(c.get(k, False), bool):
            fail(f"{t}: {k} must be true or false")
    q = c.get("quality")
    if q is not None and (q not in (1, 2, 3, 4, 5) or not c.get("quality_reason")):
        fail(f"{t}: quality must be 1 to 5 with a quality_reason")
    for y, s in c.get("scenarios", {}).items():
        if y not in ("1", "3", "5") or len(s) != 3 or min(s) <= 0 or list(s) != sorted(s):
            fail(f"{t}: scenarios need years 1, 3 or 5 and positive bear <= base <= bull prices")
    e = c.get("entry")
    if e is not None and (len(e) != 2 or not 0 < e[0] <= e[1]):
        fail(f"{t}: entry must be [low, high]")


def annual(price, target, years):
    return (target / price) ** (1 / years) - 1


def decide(c, stages, cash, years, review):
    p, stop, target, entry = c["price"], c.get("invalidation"), c.get("target"), c.get("entry")
    held, scen = c.get("held", False), c.get("scenarios", {}).get(str(years))
    if stop and p <= stop:
        return "Invalidated", [f"price {p:g} is at or below invalidation {stop:g}"]
    if c.get("critic") == "fail":
        return ("Hold (review)" if held else "Avoid"), ["critic review failed"]
    if scen and annual(p, scen[1], years) <= cash:
        return ("Hold (review)" if held else "Avoid"), ["base case does not beat cash"]
    b = [f"stage {i} not fully run" for i in (1, 2, 3) if stages[i] != "RUN"]
    b += [f"stage {i} not run" for i in range(4, 9) if stages[i] == "NOT RUN"]
    if review != "independent":
        b.append("no independent review")
    if not c.get("filing"):
        b.append("latest 10-K or 10-Q not read")
    if not scen:
        b.append("no valuation scenario")
    if c.get("quality") is None or c["quality"] < 3:
        b.append("business quality below 3 or unrated")
    if c.get("evidence", "low") == "low":
        b.append("weak evidence")
    if c.get("critic", "conditional") != "pass":
        b.append("critic review is conditional")
    if c.get("event_risk"):
        b.append(f"event risk: {c['event_risk']}")
    if c.get("trigger") and c.get("trigger_basis") == "supported" and not c.get("trigger_met", False):
        b.append(f"tested trigger not met: {c['trigger']}")
    if not (entry and stop and target):
        b.append("entry, invalidation or target missing")
    else:
        if entry[1] >= target:
            b.append(f"entry range reaches the target of {target:g}, so it offers no return")
        if 1 - stop / p < MIN_STOP:
            b.append("invalidation is within normal daily movement")
        if not entry[0] <= p <= entry[1]:
            b.append(f"price outside entry range {entry[0]:g}-{entry[1]:g}")
        rr = [reward_risk(x, target, stop) for x in (p, entry[1])]
        if None in rr or min(rr) < MIN_RR - 0.01:  # tolerance for rounded prices
            b.append("reward to risk below 2" if None in rr else f"reward to risk {min(rr):.1f}, below 2")
    if not b:
        return "Buy-ready", ["all gates passed"]
    return ("Hold" if held else "Wait"), b


def ranks(items):
    """Equal values share a rank; None stays unranked."""
    vals = sorted((v for v in items.values() if v is not None), reverse=True)
    return {t: "-" if v is None else str(vals.index(v) + 1) for t, v in items.items()}


def review_code(run):
    """Short code for this exact content. Any later change gives a different code, so an old sign-off stops working."""
    body = json.dumps({k: v for k, v in run.items() if k != "signoff"}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()[:12]


def banner(run):
    """Label for the top of a result: a draft, or who approved this exact version."""
    s = run.get("signoff")
    if not s:
        return "DRAFT FOR ADVISER REVIEW. Not for client delivery. AI was used to prepare it."
    for k in ("name", "credential", "date", "code"):
        if not isinstance(s.get(k), str) or not s[k].strip():
            fail(f"signoff needs {k}")
    try:
        dt.date.fromisoformat(s["date"])
    except ValueError:
        fail("signoff date must be YYYY-MM-DD")
    if s["code"] != review_code(run):
        fail("the content changed after this approval, so it needs a new review")
    ref = f", firm record {s['record']}" if s.get("record") else ""
    by = f" Reported by {s['reported_by']}." if s.get("reported_by") else ""
    return f"Reviewed by {s['name']} ({s['credential']}) on {s['date']}{ref}.{by} AI was used to prepare it. Identity and credential were not verified."


def main():
    brief = "--brief" in sys.argv
    args = [x for x in sys.argv[1:] if x != "--brief"]
    if len(args) != 1:
        fail("usage: decision_engine.py run.json [--brief]")
    with open(args[0], encoding="utf-8") as f:
        run = json.load(f)
    cash, years = run.get("cash_yield"), run.get("rank_years", 1)
    if not isinstance(cash, (int, float)) or not -0.05 < cash < 0.5:
        fail("cash_yield must be a decimal such as 0.04")
    if years not in (1, 3, 5) or not run.get("asof") or not run.get("candidates"):
        fail("asof, candidates and rank_years of 1, 3 or 5 are required")
    review = run.get("review", "self")
    if review not in ("self", "independent"):
        fail("review must be self or independent")
    given = run.get("stages", {})
    stages = {i: given.get(str(i), {}).get("status", "NOT RUN") for i in range(1, 11)}
    for i, s in stages.items():
        if s not in STATUSES:
            fail(f"stage {i}: status must be one of {', '.join(STATUSES)}")
        if s == "RUN" and i < 10 and not given[str(i)].get("note"):
            fail(f"stage {i}: RUN needs a note naming the source or work done")
    if stages[9] == "NOT RUN":
        fail("no ranking may be published before the critic review (stage 9)")
    if review == "self" and stages[9] == "RUN":
        stages[9] = "PARTIAL"  # a self-review never counts as a full critic stage
    stages[10] = "RUN"
    cands = run["candidates"]
    for c in cands:
        check(c)
    if len({c["ticker"] for c in cands}) != len(cands):
        fail("duplicate ticker")
    quality, ret = {}, {}
    for c in cands:
        quality[c["ticker"]] = c.get("quality") if stages[5] != "NOT RUN" else None
        s = c.get("scenarios", {}).get(str(years)) if stages[6] != "NOT RUN" else None
        loss = max(1 - s[0] / c["price"], 0.05) if s else None  # floor avoids rewarding a tiny bear case
        ret[c["ticker"]] = round((annual(c["price"], s[1], years) - cash) / loss, 6) if s else None
    qr, rr = ranks(quality), ranks(ret)
    rows = [(c, *decide(c, stages, cash, years, review)) for c in cands]
    rows.sort(key=lambda r: (ORDER.index(r[1]), -(ret[r[0]["ticker"]] if ret[r[0]["ticker"]] is not None else -99)))
    print(banner(run) + "\n")
    print(f"As of {run['asof']} | benchmark {run.get('benchmark', 'not set')} | cash {cash:.2%} | return rank at {years} year(s) | review: {review}\n")
    print("| Ticker | Price | Quality rank | Return rank | Draft status | 1y bear/base/bull | 3y base/yr | 5y base/yr | Evidence |")
    print("|---|---|---|---|---|---|---|---|---|")
    for c, status, _ in rows:
        t, p, sc = c["ticker"], c["price"], c.get("scenarios", {})
        one = " / ".join(f"{x/p-1:+.0%}" for x in sc["1"]) if "1" in sc else "-"
        far = [f"{annual(p, sc[y][1], int(y)):+.0%}" if y in sc else "-" for y in ("3", "5")]
        print(f"| {t} | {p:g} | {qr[t]} | {rr[t]} | {status} | {one} | {far[0]} | {far[1]} | {c.get('evidence', 'low')} |")
    unread = [c["ticker"] for c in cands if not c.get("filing")]
    print(f"\nFilings read: {len(cands) - len(unread)} of {len(cands)}" + (f"; still to read: {', '.join(unread)}" if unread else ""))
    print("\nWhy, and what would change it:")
    for c, status, why in rows:
        stop = f"; invalidation {c['invalidation']:g}" if c.get("invalidation") else ""
        v = value_price(c)
        stop += f"; 2:1 reward to risk at or below {v:.2f}" if v else ""
        if c.get("trigger") and c.get("trigger_basis") != "supported":
            stop += f"; context only, untested: {c['trigger']} ({'met' if c.get('trigger_met') else 'not met'})"
        print(f"- {c['ticker']} ({status}): {'; '.join(why)}{stop}")
    done = [f"{NAMES[i-1].lower()}{' (partly)' if s == 'PARTIAL' else ''}" for i, s in stages.items() if s != "NOT RUN" and i < 10]
    if brief:
        missing = [NAMES[i-1].lower() for i, s in stages.items() if s == "NOT RUN"]
        print(f"\nCovered: {', '.join(done)}. Not covered: {', '.join(missing) or 'nothing'}.")
        print(f"Version code for your records: {review_code(run)}")
        return
    print("\n| Stage | Status | Note |\n|---|---|---|")
    for i, s in stages.items():
        print(f"| {i}. {NAMES[i-1]} | {s} | {given.get(str(i), {}).get('note', '') or '-'} |")
    print(f"\nBuy-ready: {sum(r[1] == 'Buy-ready' for r in rows)} of {len(rows)}. Research status for a qualified reviewer, not an instruction to trade.")
    print(f"Version code for your records: {review_code(run)}")


if __name__ == "__main__":
    main()
