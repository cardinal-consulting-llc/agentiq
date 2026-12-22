#!/usr/bin/env python3
"""Chart measures from daily OHLCV data. Standard library only; no network.
CSV columns: date,open,high,low,close,volume (open is optional; gaps need it). Use split-adjusted prices."""
import argparse, csv, datetime as dt, json, math, pathlib, statistics as st, sys

AVERAGES = (10, 20, 50, 100, 200)
CROSSES = ((10, 20), (20, 50), (20, 100), (20, 200), (50, 100), (50, 200))


def sma(x, n):
    out, s = [None] * len(x), 0.0
    for i, v in enumerate(x):
        s += v - (x[i - n] if i >= n else 0)
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(x, n):
    """Exponential average seeded with the first simple average; None before that."""
    out = [None] * len(x)
    if len(x) >= n:
        out[n - 1] = sum(x[:n]) / n
        for i in range(n, len(x)):
            out[i] = out[i - 1] + (x[i] - out[i - 1]) * 2 / (n + 1)
    return out


def rsi(x, n=14):
    out, g, l = [None] * len(x), 0.0, 0.0
    for i in range(1, len(x)):
        up, dn = max(x[i] - x[i - 1], 0), max(x[i - 1] - x[i], 0)
        if i <= n:
            g, l = g + up / n, l + dn / n
        else:
            g, l = (g * (n - 1) + up) / n, (l * (n - 1) + dn) / n
        if i >= n:
            out[i] = 100 * g / (g + l) if g + l else 50.0
    return out


def atr(h, l, c, n=14):
    """Wilder average true range, starting from the second bar."""
    out = [None] * len(c)
    tr = [None] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]
    if len(c) > n:
        out[n] = sum(tr[1:n + 1]) / n
        for i in range(n + 1, len(c)):
            out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def macd(x):
    """MACD line, signal, and the same pair as a percentage (PPO)."""
    a, b = ema(x, 12), ema(x, 26)
    line = [p - q if q is not None else None for p, q in zip(a, b)]
    ppo = [(p / q - 1) * 100 if q is not None else None for p, q in zip(a, b)]
    def signal(s):
        start = next((i for i, v in enumerate(s) if v is not None), len(s))
        return [None] * start + ema(s[start:], 9)
    return line, signal(line), ppo, signal(ppo)


def obv(c, v):
    out = [0.0]
    for i in range(1, len(c)):
        out.append(out[-1] + (v[i] if c[i] > c[i - 1] else -v[i] if c[i] < c[i - 1] else 0))
    return out


def money_flow(h, l, c, v):
    """Accumulation/distribution volume for each bar."""
    return [((2 * c[i] - h[i] - l[i]) / (h[i] - l[i]) if h[i] > l[i] else 0) * v[i] for i in range(len(c))]


def weekly(rows):
    """Completed weeks built from daily bars: date, open, high, low, close, volume."""
    out = []
    for r in rows:
        key = r["date"].isocalendar()[:2]
        if out and out[-1]["key"] == key:
            w = out[-1]
            w.update(date=r["date"], high=max(w["high"], r["high"]), low=min(w["low"], r["low"]), close=r["close"], volume=w["volume"] + r["volume"])
        else:
            out.append({**r, "key": key})
    if out and out[-1]["date"].weekday() < 4:
        out.pop()  # drop an unfinished week (a Thursday holiday close is dropped too)
    return out


def last_cross(fast, slow):
    """Index and direction of the latest crossover, or None."""
    for i in range(len(fast) - 1, 0, -1):
        if None in (fast[i], slow[i], fast[i - 1], slow[i - 1]):
            return None
        now, before = fast[i] - slow[i], fast[i - 1] - slow[i - 1]
        if now > 0 >= before or now < 0 <= before:
            return i, "up" if now > 0 else "down"
    return None


def zscore(x, n):
    if len(x) < n:
        return None
    w = x[-n:]
    sd = st.pstdev(w)
    return (w[-1] - st.fmean(w)) / sd if sd else 0.0


def regression(x, n=126):
    """Straight-line fit of closes: yearly slope as % of the fitted value, and distance from the line in residual SDs."""
    if len(x) < n:
        return None
    y, t = x[-n:], range(n)
    tm, ym = (n - 1) / 2, st.fmean(y)
    slope = sum((i - tm) * (v - ym) for i, v in zip(t, y)) / sum((i - tm) ** 2 for i in t)
    res = [v - (ym + slope * (i - tm)) for i, v in zip(t, y)]
    sd = math.sqrt(sum(r * r for r in res) / (n - 2))
    fit = y[-1] - res[-1]
    return {"slope_per_year": slope * 252 / fit, "position_sd": res[-1] / sd if sd else 0.0, "residual_sd": sd}


def swings(h, l, k=5, window=126):
    """Confirmed swing highs and lows: the extreme of k bars on each side."""
    rng = range(max(k, len(h) - window), len(h) - k)
    return ([i for i in rng if h[i] == max(h[i - k:i + k + 1])], [i for i in rng if l[i] == min(l[i - k:i + k + 1])])


def gaps(rows, minimum=0.02, window=126):
    """Untraded price ranges between neighboring days that later trading has not fully filled."""
    out = []
    for i in range(max(1, len(rows) - window), len(rows)):
        a, b = rows[i - 1], rows[i]
        if b["low"] > a["high"] * (1 + minimum):
            lo, hi = a["high"], min([b["low"]] + [r["low"] for r in rows[i + 1:]])
            if hi > lo:
                out.append({"date": str(b["date"]), "direction": "up", "open_range": [round(lo, 2), round(hi, 2)]})
        elif b["high"] < a["low"] * (1 - minimum):
            hi, lo = a["low"], max([b["high"]] + [r["high"] for r in rows[i + 1:]])
            if hi > lo:
                out.append({"date": str(b["date"]), "direction": "down", "open_range": [round(lo, 2), round(hi, 2)]})
    return out


def retests(rows, avg, tolerance=0.01, window=20):
    """Recent days whose range came within the tolerance of the average, and which side they closed on."""
    out = []
    for i in range(max(1, len(rows) - window), len(rows)):
        m, r = avg[i], rows[i]
        if m and r["low"] <= m * (1 + tolerance) and r["high"] >= m * (1 - tolerance):
            out.append({"date": str(r["date"]), "closed": "above" if r["close"] > m else "below"})
    return out


def divergence(price, flow, highs, lows):
    """Compare the last two confirmed swings in price with the same bars of a flow line."""
    out = []
    if len(highs) > 1 and price[highs[-1]] > price[highs[-2]] and flow[highs[-1]] < flow[highs[-2]]:
        out.append("bearish: higher price high, lower volume-flow high")
    if len(lows) > 1 and price[lows[-1]] < price[lows[-2]] and flow[lows[-1]] > flow[lows[-2]]:
        out.append("bullish: lower price low, higher volume-flow low")
    return out


def stage(weekly_close):
    """Rule-based trend stage from the 30-week average and its 4-week slope."""
    m = sma(weekly_close, 30)
    if len(m) < 34 or m[-5] is None:
        return None
    slope, above = m[-1] / m[-5] - 1, weekly_close[-1] > m[-1]
    if slope > 0.01:
        return "2 advancing" if above else "3 topping or pullback"
    if slope < -0.01:
        return "1 basing or rebound" if above else "4 declining"
    return "1 or 3, sideways"


def load(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            r = {k.strip().lower(): v for k, v in r.items() if k}
            try:
                rows.append({"date": dt.date.fromisoformat(r["date"][:10]), **{k: float(r[k]) for k in ("high", "low", "close", "volume")},
                             "open": float(r["open"]) if r.get("open") else None})
            except (KeyError, ValueError) as e:
                sys.exit(f"error: {path}: bad or missing value ({e})")
    rows.sort(key=lambda r: r["date"])
    if len({r["date"] for r in rows}) != len(rows):
        sys.exit("error: duplicate dates")
    for r in rows:
        if not 0 < r["low"] <= r["close"] <= r["high"] or r["volume"] < 0 or (r["open"] and not r["low"] <= r["open"] <= r["high"]):
            sys.exit(f"error: impossible prices on {r['date']}")
    if len(rows) < 30:
        sys.exit("error: at least 30 daily bars are needed")
    return rows


def analyze(rows, bench=None):
    d = [r["date"] for r in rows]
    h, l, c, v = ([r[k] for r in rows] for k in ("high", "low", "close", "volume"))
    n, last = len(c), c[-1]
    avg = {k: sma(c, k) for k in AVERAGES}
    line, sig, ppo, psig = macd(c)
    flow = money_flow(h, l, c, v)
    adl = [sum(flow[:1])]
    for x in flow[1:]:
        adl.append(adl[-1] + x)
    wk = weekly(rows)
    wflow = money_flow(*([w[k] for w in wk] for k in ("high", "low", "close", "volume")))
    share = lambda f, vol, k: sum(f[-k:]) / sum(vol[-k:]) if len(f) >= k and sum(vol[-k:]) else None
    a, r, base = atr(h, l, c), rsi(c), sum(v[-21:-1]) / 20
    hi, lo = swings(h, l)
    o = obv(c, v)
    out = {
        "date": str(d[-1]), "bars": n, "close": last,
        "averages": {k: None if avg[k][-1] is None else {"value": avg[k][-1], "price_vs": last / avg[k][-1] - 1,
                     "rising": None if n < k + 10 else avg[k][-1] > avg[k][-11]} for k in AVERAGES},
        "crossovers": {}, "rsi14": r[-1], "atr14": a[-1], "atr_pct": a[-1] / last if a[-1] else None,
        "macd": line[-1], "macd_signal": sig[-1], "ppo": ppo[-1], "ppo_signal": psig[-1],
        "relative_volume": v[-1] / base if base else None,
        "obv_20d_share": (o[-1] - o[-21]) / sum(v[-20:]) if sum(v[-20:]) else None,
        "ad_20d_share": share(flow, v, 20), "ad_10w_share": share(wflow, [w["volume"] for w in wk], 10),
        "divergence": divergence(c, adl, hi, lo),
        "z_20d": zscore(c, 20), "z_10w": zscore([w["close"] for w in wk], 10),
        "regression_126d": regression(c), "stage": stage([w["close"] for w in wk]),
        "support": max((l[i] for i in lo if l[i] < last), default=None), "resistance": min((h[i] for i in hi if h[i] > last), default=None),
        "open_gaps": gaps(rows), "retests_50d": retests(rows, avg[50]), "retests_200d": retests(rows, avg[200]),
    }
    if n >= 250:  # a one-year download is usually 250 to 252 bars
        top, low = max(h[-252:]), min(l[-252:])
        out["range_52w"] = {"high": top, "low": low, "from_high": last / top - 1, "from_low": last / low - 1}
    for f, s in CROSSES:
        x = last_cross(avg[f], avg[s])
        out["crossovers"][f"{f}/{s}"] = {"direction": x[1], "date": str(d[x[0]]), "bars_ago": n - 1 - x[0]} if x else None
    if bench:
        both = [i for i in range(n) if d[i] in bench]
        if both and both[-1] == n - 1:
            out["excess_return"] = {k: last / c[both[-1 - k]] - bench[d[-1]] / bench[d[both[-1 - k]]] for k in (5, 20, 63) if len(both) > k}
    return out


def show(o):
    p = lambda x: "-" if x is None else f"{x:+.1%}"
    q = lambda x, k=2: "-" if x is None else f"{x:.{k}f}"
    print(f"close {o['close']:g} on {o['date']} ({o['bars']} bars) | stage: {o['stage'] or 'needs 34 completed weeks'}")
    print("averages: " + ", ".join(f"{k}d {'-' if not a else f'''{a['value']:.2f} ({p(a['price_vs'])}{'' if a['rising'] is None else ', rising' if a['rising'] else ', falling'})'''}" for k, a in o["averages"].items()))
    print("latest crossovers: " + ", ".join(f"{k} {'none in data' if not x else x['direction'] + ' ' + x['date']}" for k, x in o["crossovers"].items()))
    print(f"RSI14 {q(o['rsi14'], 1)} | ATR14 {q(o['atr14'])} ({p(o['atr_pct']).lstrip('+')}) | MACD {q(o['macd'])} vs {q(o['macd_signal'])} | PPO {q(o['ppo'])} vs {q(o['ppo_signal'])}")
    print(f"volume {q(o['relative_volume'])}x 20-day | OBV 20d {p(o['obv_20d_share'])} | A/D 20d {p(o['ad_20d_share'])}, 10 weeks {p(o['ad_10w_share'])} of volume | {'; '.join(o['divergence']) or 'no volume divergence at the last two swings'}")
    g = o["regression_126d"]
    print(f"z-score 20d {q(o['z_20d'])}, 10 weeks {q(o['z_10w'])} | 126-day trend " + (f"{p(g['slope_per_year'])} a year, price {g['position_sd']:+.1f} SD from the line" if g else "-"))
    w = o.get("range_52w")
    print(f"support {q(o['support'])} | resistance {q(o['resistance'])} | " + (f"52-week {w['low']:g}-{w['high']:g}, {p(w['from_high'])} from high" if w else "52-week range needs 250 bars"))
    print("unfilled gaps: " + (", ".join(f"{x['direction']} {x['date']} {x['open_range'][0]:g}-{x['open_range'][1]:g}" for x in o["open_gaps"]) or "none"))
    for k in ("50d", "200d"):
        t = o["retests_" + k]
        print(f"{k} average touched in the last 20 days: {len(t)}" + (f", last {t[-1]['date']} closing {t[-1]['closed']}" if t else ""))
    if "excess_return" in o:
        print("excess return vs benchmark: " + ", ".join(f"{k}d {p(x)}" for k, x in o["excess_return"].items()))
    print("Named chart patterns, Wyckoff and Elliott readings are judgment, not calculated here.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file")
    ap.add_argument("--benchmark", help="CSV with date,close")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    bench = None
    if a.benchmark:
        with open(a.benchmark, newline="", encoding="utf-8-sig") as f:
            bench = {dt.date.fromisoformat(r["date"][:10]): float(r["close"]) for r in csv.DictReader(f)}
    o = analyze(load(a.file), bench)
    print(json.dumps(o, indent=1)) if a.json else show(o)


if __name__ == "__main__":
    main()
