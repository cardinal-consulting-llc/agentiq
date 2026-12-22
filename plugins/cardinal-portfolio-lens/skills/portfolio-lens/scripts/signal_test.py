#!/usr/bin/env python3
"""Test common chart signals on past closes, with held-out data. Standard library only; no network."""
import argparse, csv, datetime as dt, math, pathlib, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from technicals import CROSSES, macd, rsi, sma

WARMUP = 200


def read(path):
    out = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            row = {k.strip().lower(): v for k, v in row.items() if k}
            if "date" not in row or "close" not in row:
                sys.exit(f"error: {path.name} needs date and close columns")
            d, c = dt.date.fromisoformat(row["date"].strip()[:10]), float(row["close"])
            if not math.isfinite(c) or c <= 0 or d in out:
                sys.exit(f"error: {path.name} has a bad or duplicate row at {d}")
            out[d] = c
    return out


def signals(x):
    """Each rule is a list of booleans using only data up to that close. An event is the day a rule switches on."""
    s = {k: sma(x, k) for k in (10, 20, 50, 100, 200)}
    r, (_, _, ppo, sig) = rsi(x), macd(x)
    idx = range(len(x))
    rule = lambda f: [i >= WARMUP - 1 and f(i) for i in idx]
    z = lambda i: (x[i] - s[20][i]) / (statistics.pstdev(x[i - 19:i + 1]) or 1)
    out = {
        "above_sma200": rule(lambda i: x[i] > s[200][i]),
        "above_sma50": rule(lambda i: x[i] > s[50][i]),
    }
    for a, b in CROSSES:
        out[f"sma{a}_over_{b}"] = rule(lambda i, a=a, b=b: s[a][i] > s[b][i])
    out.update({
        "ppo_over_signal": rule(lambda i: ppo[i] > sig[i]),
        "rsi_below_30": rule(lambda i: r[i] < 30),
        "rsi_back_above_30": rule(lambda i: r[i] >= 30 > r[i - 1]),
        "z20_below_minus2": rule(lambda i: z(i) < -2),
        "dip_to_50_in_uptrend": rule(lambda i: x[i] < s[50][i] and s[50][i] > s[200][i]),
        "new_200d_high": rule(lambda i: x[i] >= max(x[i - WARMUP + 1:i + 1])),
        "down_40pct_from_200d_high": rule(lambda i: x[i] <= 0.6 * max(x[i - WARMUP + 1:i + 1])),
    })
    return out


def events(flag, start, stop, horizon):
    """Bars where a rule switches on, skipping any that overlap an earlier trade."""
    out, last = [], -10 ** 9
    for i in range(max(start, WARMUP), stop):
        if flag[i] and not flag[i - 1] and i - last > horizon:
            out.append(i)
            last = i
    return out


def evaluate(flags, fwd, start, stop, horizon, shifts=0):
    """Mean excess return, event count, and the same mean after shifting all tickers' dates together by 1..shifts days."""
    span = stop - start
    if span < 2 * horizon:
        return None, 0, []
    ev, ex = {}, {}
    for t in flags:
        base = sum(fwd[t][start:stop]) / span
        ex[t] = [v - base for v in fwd[t][start:stop]]
        ev[t] = [i - start for i in events(flags[t], start, stop, horizon)]
    n = sum(map(len, ev.values()))
    if not n:
        return None, 0, []
    stat = lambda k: sum(ex[t][(i + k) % span] for t in ev for i in ev[t]) / n
    return stat(0), n, [stat(k) for k in range(1, shifts + 1)]


def adjust(results):
    """One-sided p-values. The adjusted one compares each result with the best result among all eligible tests at each
    date shift (max-statistic method), so it accounts for having tried many rules without assuming they are independent."""
    z = {}
    for key, (actual, null) in results.items():
        m, s = statistics.fmean(null), statistics.pstdev(null) or 1
        z[key] = ((actual - m) / s, [(v - m) / s for v in null])
    best = [max(v[1][k] for v in z.values()) for k in range(len(next(iter(z.values()))[1]))] if z else []
    p = lambda x, null: (1 + sum(v >= x for v in null)) / (1 + len(null))
    return {k: (p(x, null), p(x, best)) for k, (x, null) in z.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data_dir", type=pathlib.Path)
    ap.add_argument("--rules", help="test only these rules, chosen before looking at results")
    ap.add_argument("--horizon", default="20", help="holding periods in trading days, e.g. 5,20,60")
    ap.add_argument("--cost-bps", type=float, default=10, help="round-trip cost in basis points")
    a = ap.parse_args()
    try:
        horizons = sorted({int(h) for h in a.horizon.split(",")})
    except ValueError:
        sys.exit("error: --horizon needs whole numbers")
    if horizons[0] < 1 or a.cost_bps < 0:
        sys.exit("error: horizons must be at least 1 and cost cannot be negative")
    raw = {p.stem.upper(): read(p) for p in sorted(a.data_dir.glob("*.csv"))}
    if not raw:
        sys.exit("error: no CSV files found")
    dates = sorted(set.intersection(*(set(v) for v in raw.values())))
    px = {t: [v[d] for d in dates] for t, v in raw.items()}
    if len(dates) - horizons[-1] - 1 <= WARMUP + 4 * horizons[-1]:
        print(f"INSUFFICIENT DATA: only {len(dates)} dates shared by all {len(raw)} tickers.")
        return
    sig = {t: signals(x) for t, x in px.items()}
    names = list(next(iter(sig.values())))
    if a.rules:
        wanted = [r.strip() for r in a.rules.split(",")]
        if set(wanted) - set(names):
            sys.exit(f"error: unknown rule; choose from {', '.join(names)}")
        names = wanted
    cost, table, eligible, bounds = a.cost_bps / 1e4, {}, {}, {}
    for h in horizons:
        usable = len(dates) - h - 1
        bounds[h] = (WARMUP + int((usable - WARMUP) * 0.7), usable)
    shifts = min(u - s for s, u in bounds.values()) - 1  # the same shifts for every rule and horizon
    for h in horizons:
        split, usable = bounds[h]
        # Signal at close i, enter at close i+1, exit at close i+1+h.
        fwd = {t: [x[i + 1 + h] / x[i + 1] - 1 for i in range(usable)] for t, x in px.items()}
        train_end = split - h - 1  # gap so training outcomes never reach the held-out period
        for name in names:
            flags = {t: sig[t][name] for t in sig}
            m1, n1, _ = evaluate(flags, fwd, WARMUP, train_end, h)
            m2, n2, null = evaluate(flags, fwd, split, usable, h, shifts)
            table[h, name] = m1, n1, m2, n2
            if n1 >= 30 and n2 >= 30:
                eligible[h, name] = m2, null
    p = adjust(eligible)
    print(f"{len(px)} tickers, {len(dates)} shared dates {dates[0]} to {dates[-1]}, cost {a.cost_bps:g} bps")
    print(f"{len(names)} rules x {len(horizons)} horizons = {len(table)} tests, {len(eligible)} with at least 30 events in both periods")
    print("Excess = return after the signal, minus that stock's average return, minus cost. adj. p allows for all eligible tests.")
    tally = {}
    f = lambda m: "-" if m is None else f"{m - cost:+.2%}"
    for h in horizons:
        print(f"\nHorizon {h} days, held out from {dates[bounds[h][0]]}")
        print(f"{'signal':<27}{'train n':>8}{'excess':>9}{'held-out n':>12}{'excess':>9}{'raw p':>8}{'adj. p':>8}  verdict")
        for name in names:
            m1, n1, m2, n2 = table[h, name]
            raw, adj = p.get((h, name), (None, None))
            verdict = "INSUFFICIENT DATA" if raw is None else "SUPPORTED" if m1 > cost and m2 > cost and adj < 0.05 else "NOT SUPPORTED"
            tally[verdict] = tally.get(verdict, 0) + 1
            g = lambda x: "-" if x is None else f"{x:.3f}"
            print(f"{name:<27}{n1:>8}{f(m1):>9}{n2:>12}{f(m2):>9}{g(raw):>8}{g(adj):>8}  {verdict}")
    print("\nSummary: " + ", ".join(f"{k} {v}" for k, v in sorted(tally.items())))
    print("Past results only. Testing only stocks chosen today adds survivorship and selection bias.")


if __name__ == "__main__":
    main()
