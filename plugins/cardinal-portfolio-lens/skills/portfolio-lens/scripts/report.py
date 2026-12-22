#!/usr/bin/env python3
"""Lay out general stock research with both sides shown, and check a draft for personal advice. No network."""
import json, math, re, sys

AREAS = ["Prices", "News", "Upcoming dates", "Economy and rates", "Company filings", "Valuation", "Charts", "Portfolio risk", "Challenge to the findings"]
ALLOWED = {"ticker", "price", "scenarios", "assumptions", "evidence", "filing", "for", "against", "watch", "event", "gaps"}
ADVICE = [
    r"\b(you|i|we)('d| would| should| could)?\s+(should|recommend|suggest|advise|consider|need to|ought to)[^.\n]{0,60}\b(buy|sell|hold|trim|exit|add|reduce|rebalance|rotate|short)\w*",
    r"\b(strong |speculative )?(buy|sell|hold|avoid)([- ]ready| rating| signal| candidate)?\s*(:|rating\b|signal\b|ready\b)",
    r"\b(buy|sell)-ready\b",
    r"\bconsider (buying|selling|holding|trimming|exiting|adding|reducing)\b",
    r"\btime to (buy|sell|trim|exit|add|get out|get in)\b",
    r"^\W*(buy|sell|trim|exit)\b(?!\w*[- ]side)[^.\n]{0,40}\b(now|today|this|your|before)\b",
    r"\b(might|may) want to (buy|sell|hold|trim|exit|add|reduce|rebalance|rotate|short)\b",
    r"\bworth (buying|selling|holding|trimming|adding|reducing)\b",
    r"\b(good|great|right|best|ideal|attractive) (time|place|price|point|entry)( point)? to (buy|sell|add|exit|get in|get out)",
    r"\b(target|ideal|suggested|recommended) (weight|allocation|entry|position size)",
    r"\b(trim|dump|unload|take profits|average down|double down|load up)\b",
    r"\b(guaranteed|risk-free|can't lose|sure thing)\b",
]


def fail(msg):
    sys.exit(f"error: {msg}")


def positive(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def check(x):
    t = x.get("ticker") or fail("every item needs a ticker")
    extra = set(x) - ALLOWED
    if extra:
        fail(f"{t}: this edition does not use {', '.join(sorted(extra))}; it gives no ranks, statuses, entries, targets or position sizes")
    if x.get("price") is not None and not positive(x["price"]):
        fail(f"{t}: price must be a positive number or left out")
    if x.get("evidence") not in ("strong", "mixed", "thin"):
        fail(f"{t}: evidence must be strong, mixed or thin")
    for k in ("for", "against", "watch"):
        if not isinstance(x.get(k), list) or not x[k]:
            fail(f"{t}: '{k}' needs at least one point, so readers see both sides")
    if x.get("scenarios"):
        if not x.get("price") or not x.get("assumptions"):
            fail(f"{t}: a valuation range needs a price and its assumptions")
        for y, s in x["scenarios"].items():
            if y not in ("1", "3", "5") or len(s) != 3 or not all(map(positive, s)) or list(s) != sorted(s):
                fail(f"{t}: scenarios need years 1, 3 or 5 with low <= middle <= high")


def report(run):
    if not run.get("asof") or not run.get("items"):
        fail("asof and items are required")
    items = run["items"]
    for x in items:
        check(x)
    if len({x["ticker"] for x in items}) != len(items):
        fail("duplicate ticker")
    items = sorted(items, key=lambda x: x["ticker"])
    print(f"As of {run['asof']}. General research prepared with AI. It is not advice about what you should do.\n")
    print("| Ticker | Price | 1-year range (low / middle / high) | Evidence | Latest filing read | Next date |\n|---|---|---|---|---|---|")
    for x in items:
        s = x.get("scenarios", {}).get("1")
        r = " / ".join("0%" if abs(v / x['price'] - 1) < 0.005 else f"{v / x['price'] - 1:+.0%}" for v in s) if s else "not estimated"
        print(f"| {x['ticker']} | {x.get('price') or 'unavailable'} | {r} | {x['evidence']} | {x.get('filing') or 'no'} | {x.get('event') or 'none found'} |")
    print("\nListed alphabetically, not ranked. Ranges show what happens if the stated assumptions hold. They are not forecasts.")
    for x in items:
        print(f"\n**{x['ticker']}**")
        for label, k in (("Supports the case", "for"), ("Argues against it", "against"), ("Would change the picture", "watch"), ("Not known", "gaps")):
            if x.get(k):
                print(f"- {label}: " + "; ".join(p.rstrip(".") for p in x[k]) + ".")
        if x.get("assumptions"):
            print(f"- Range assumes: {x['assumptions'].rstrip('.')}.")
        for y in ("3", "5"):
            if y in x.get("scenarios", {}):
                print(f"- {y}-year range, per year: " + " / ".join(f"{(v / x['price']) ** (1 / int(y)) - 1:+.0%}" for v in x["scenarios"][y]))
    cover = run.get("coverage", {})
    if set(cover) - set(AREAS):
        fail(f"unknown coverage area; use {', '.join(AREAS)}")
    print("\n| Research area | Done | Source or gap |\n|---|---|---|")
    for area in AREAS:
        c = cover.get(area, {})
        if c.get("done") not in (None, "yes", "partly", "no") or (c.get("done") in ("yes", "partly") and not c.get("note")):
            fail(f"{area}: done must be yes, partly or no, with a note naming the source or gap")
        print(f"| {area} | {c.get('done') or 'no'} | {c.get('note') or 'not covered'} |")


def lint(text):
    """Lines that read like personal advice. A prompt for rewording, not a legal check."""
    return [(n, m.group()) for n, line in enumerate(text.splitlines(), 1) for p in ADVICE for m in [re.search(p, line, re.I)] if m]


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("build", "check"):
        fail("usage: report.py build run.json | report.py check draft.md")
    with open(sys.argv[2], encoding="utf-8") as f:
        text = f.read()
    if sys.argv[1] == "build":
        return report(json.loads(text))
    found = lint(text)
    for n, hit in found:
        print(f"line {n}: \"{hit}\" reads like personal advice; describe the evidence instead")
    print(f"{len(found)} line(s) to reword" if found else "no advice wording found")
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
