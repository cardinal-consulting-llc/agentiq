#!/usr/bin/env python3
"""Keep a stock watch file, write the hourly post, and build the dashboard page. Standard library only; no network."""
import argparse, copy, datetime as dt, json, math, os, pathlib, sys

TEMPLATE = pathlib.Path(__file__).resolve().parent.parent / "assets" / "dashboard.html"
SESSIONS = ("open", "pre", "after", "closed")
KEEP_NEWS, KEEP_HISTORY = 30, 39


def fail(msg):
    sys.exit(f"error: {msg}")


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f, parse_constant=lambda c: fail(f"{path}: {c} is not a number"))
    except (OSError, json.JSONDecodeError) as e:
        fail(f"{path}: {e}")


def save(path, data):
    tmp = str(path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False, allow_nan=False)
    os.replace(tmp, path)


def stamp(text, what):
    try:
        t = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        fail(f"{what}: {text!r} is not an ISO time")
    if t.tzinfo is None:
        fail(f"{what}: time needs a UTC offset")
    return t


def positive(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def check(w):
    stamp(w.get("asof"), "asof")
    if w.get("session") not in SESSIONS:
        fail(f"session must be one of {', '.join(SESSIONS)}")
    names = [t.get("ticker") for t in w.get("tickers", [])]
    if not names or None in names or len(set(names)) != len(names):
        fail("tickers must be a non-empty list without duplicates")
    for t in w["tickers"]:
        for k in ("price", "prev_close", "warning", "ma50", "ma200", "high52"):
            if t.get(k) is not None and not positive(t[k]):
                fail(f"{t['ticker']}: {k} must be a positive number or null")


def move(t):
    return t["price"] / t["prev_close"] - 1 if t.get("price") and t.get("prev_close") else None


def update(a):
    """Merge one check. Prices not supplied are kept and marked stale."""
    old, new = load(a.watch), load(a.update)
    check(old)
    w = copy.deepcopy(old)
    now = stamp(new.get("asof"), "update asof")
    if now <= stamp(old["asof"], "asof"):
        fail("this check is not newer than the last one")
    if new.get("session") not in SESSIONS:
        fail(f"session must be one of {', '.join(SESSIONS)}")
    known = {t["ticker"]: t for t in w["tickers"]}
    unknown = (set(new.get("quotes", {})) | {n.get("ticker") for n in new.get("news", [])}) - set(known) - {"Market"}
    if unknown:
        fail(f"not on the watchlist: {', '.join(map(str, sorted(unknown, key=str)))}")
    lines = []
    seen = {(n["ticker"], n.get("url") or n["text"]) for n in old.get("news", [])}
    news = [n for n in new.get("news", []) if n.get("text") and (n["ticker"], n.get("url") or n["text"]) not in seen]
    for n in news:
        stamp(n.get("time"), f"{n['ticker']} news time")
    for name, t in known.items():
        q, before = new.get("quotes", {}).get(name), t.get("price")
        t["stale"] = q is None
        if q:
            if not positive(q.get("price")) or not positive(q.get("prev_close")):
                fail(f"{name}: price and prev_close must be positive")
            if q["prev_close"] != t.get("prev_close"):
                t["reported"] = None  # a new session: moves count afresh
            t["price"], t["prev_close"] = q["price"], q["prev_close"]
            if t.get("high52"):
                t["high52"] = max(t["high52"], q["price"])
        m, why, urgent = move(t), [], 0
        if q and before and t.get("warning") and before > t["warning"] >= t["price"]:
            why.append(f"fell to or below its warning level of ${t['warning']:,.2f}")
            urgent = 2
        if q and before and t.get("ma50") and before <= t["ma50"] < t["price"]:
            why.append("rose above its 50-day average")
        last = t.get("reported")
        big = bool(q) and m is not None and abs(m) >= a.threshold and (last is None or abs(m - last) >= a.repeat)
        mine = [n for n in news if n["ticker"] == name]
        why += [n["text"].rstrip(".") for n in mine[:1]]
        if big or why:
            t["reported"] = m
            shown = "no fresh price" if t["stale"] or m is None else f"{m:+.1%} at ${t['price']:,.2f}"
            detail = "; ".join(why) or "no clear reason found"
            lines.append((urgent, bool(mine and mine[0].get("major")), abs(m or 0), f"{name} {shown}: {detail}."))
    lines.sort(reverse=True)
    market = [n["text"].rstrip(".") + "." for n in news if n["ticker"] == "Market"]
    items = [x[3] for x in lines]
    if market and not (lines and lines[0][0]):
        lead, rest = market[0], items
    elif items:
        lead, rest = items[0], items[1:]
    else:
        lead, rest = "Nothing notable since the last check.", []
    stale = [n for n, t in known.items() if t["stale"]]
    if len(stale) == len(known):
        lead, rest = "No live prices were available in this check.", items
    old_line = {"asof": old["asof"], "headline": old.get("headline", "")}
    w.update(asof=new["asof"], session=new["session"], headline=lead,
             news=(news + old.get("news", []))[:KEEP_NEWS], history=([old_line] + old.get("history", []))[:KEEP_HISTORY])
    save(a.watch, w)
    post = [f"Your hourly stock watch: {lead}"] + [f"- {x}" for x in rest[:8]]
    if len(rest) > 8:
        post.append(f"- Plus {len(rest) - 8} more on the dashboard.")
    if stale and len(stale) < len(known):
        post.append(f"No fresh price for {', '.join(stale)}.")
    if len(items) < len(known) and len(stale) < len(known):
        post.append("The others had no notable move or news." if items else "")
    if new["session"] != "open":
        post.append({"pre": "The market hasn't opened yet.", "after": "Regular trading has ended."}.get(new["session"], "The market is closed."))
    print("\n".join(x for x in post if x))


def build(a):
    w = load(a.watch)
    check(w)
    data = json.dumps(w, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = TEMPLATE.read_text(encoding="utf-8")
    if page.count("__DATA__") != 1:
        fail("the dashboard template is damaged")
    pathlib.Path(a.out).write_text(page.replace("__DATA__", data), encoding="utf-8")
    print(f"wrote {a.out}: {len(w['tickers'])} tickers as of {w['asof']}")


def init(a):
    """Create a watch file from a decision-engine run plus a details file."""
    run, d = load(a.run), load(a.details)
    out = []
    by = {c["ticker"]: c for c in run["candidates"]}
    for name, x in d["tickers"].items():
        c = by.get(name, {})
        s = c.get("scenarios", {}).get("3")
        out.append({"ticker": name, "group": x.get("group", "Other"), "price": x.get("price", c.get("price")),
                    "prev_close": x.get("prev_close"), "warning": x.get("warning", c.get("invalidation")),
                    "ma50": x.get("ma50"), "ma200": x.get("ma200"), "high52": x.get("high52"),
                    "status": x.get("status"), "quality": c.get("quality"),
                    "base3y": round((s[1] / c["price"]) ** (1 / 3) - 1, 4) if s else None, "stale": False, "reported": None})
    w = {k: d.get(k) for k in ("asof", "session", "headline", "research_date", "note")}
    w.update(tickers=out, news=d.get("news", []), calendar=d.get("calendar", []), history=[])
    check(w)
    save(a.watch, w)
    print(f"created {a.watch} with {len(out)} tickers")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("run"); s.add_argument("details"); s.add_argument("watch"); s.set_defaults(fn=init)
    s = sub.add_parser("update"); s.add_argument("watch"); s.add_argument("update"); s.set_defaults(fn=update)
    s.add_argument("--threshold", type=float, default=0.03, help="move since last close worth reporting")
    s.add_argument("--repeat", type=float, default=0.02, help="further change needed to report the same stock again that day")
    s = sub.add_parser("build"); s.add_argument("watch"); s.add_argument("out"); s.set_defaults(fn=build)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
