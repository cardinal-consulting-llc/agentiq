#!/usr/bin/env python3
"""Valuation, switching and portfolio risk calculations from supplied data. Standard library only; no network."""
import argparse, csv, math, pathlib, statistics as st, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from signal_test import read


def triple(text):
    v = [float(x) for x in text.split(",")]
    if len(v) != 3 or not all(map(math.isfinite, v)):
        raise argparse.ArgumentTypeError("needs three numbers: bear,base,bull")
    return v


def scenario(a):
    if a.price <= 0 or a.eps <= 0:
        sys.exit("error: price and earnings per share must be positive; otherwise use another method")
    if min(a.growth) <= -1 or min(a.multiple) <= 0:
        sys.exit("error: growth must exceed -100% and multiples must be positive")
    print(f"price {a.price:g}, starting EPS {a.eps:g}, P/E {a.price/a.eps:.1f}. Price only; dividends excluded.")
    print("| Case | EPS growth/yr | Exit P/E | " + " | ".join(f"{y}y price (total, per yr)" for y in (1, 3, 5)) + " |")
    print("|---|---|---|---|---|---|")
    for name, g, m in zip(("Bear", "Base", "Bull"), a.growth, a.multiple):
        cells = []
        for y in (1, 3, 5):
            v = a.eps * (1 + g) ** y * m
            cells.append(f"{v:.2f} ({v/a.price-1:+.0%}, {(v/a.price)**(1/y)-1:+.0%})")
        print(f"| {name} | {g:+.0%} | {m:g} | " + " | ".join(cells) + " |")
    need = (a.price * (1 + a.required) ** 5 / (a.multiple[1] * a.eps)) ** 0.2 - 1
    print(f"Implied: earning {a.required:.0%} a year for 5 years at the base exit P/E needs EPS growth of {need:+.1%} a year.")


def path(a):
    if a.price <= 0 or min(a.eps1 + a.eps3 + a.eps5 + a.multiple1 + a.multiple3 + a.multiple5) <= 0:
        sys.exit("error: price, earnings and multiples must be positive")
    if a.floor is not None and not 0 < a.floor < a.price:
        sys.exit("error: the floor must be positive and below the price")
    print(f"price {a.price:g}" + (f", bear floor {a.floor:g}" if a.floor else "") + ". Price only; dividends excluded.")
    print("| Case | 1y price (total, per yr) | 3y price (total, per yr) | 5y price (total, per yr) |\n|---|---|---|---|")
    table = []
    for i, name in enumerate(("Bear", "Base", "Bull")):
        vals = [e[i] * m[i] for e, m in ((a.eps1, a.multiple1), (a.eps3, a.multiple3), (a.eps5, a.multiple5))]
        if name == "Bear" and a.floor:
            vals = [max(v, a.floor) for v in vals]
        table.append(vals)
        print(f"| {name} | " + " | ".join(f"{v:.2f} ({v/a.price-1:+.0%}, {(v/a.price)**(1/y)-1:+.0%})" for v, y in zip(vals, (1, 3, 5))) + " |")
    if any(list(c) != sorted(c) for c in zip(*table)):
        print("WARNING: bear, base and bull are out of order; check the inputs.")


def payoff(price, low, middle):
    """Loss, gain, gain needed to recover, and the low-case chance at which low and middle cancel out."""
    loss, gain = 1 - low / price, middle / price - 1
    if loss <= 0 or gain <= 0:
        raise ValueError("needs low < price < middle")
    return loss, gain, 1 / (1 - loss) - 1, gain / (gain + loss)


def odds(a):
    if not 0 < a.low <= a.middle <= a.high or a.price <= 0:
        sys.exit("error: needs positive prices with low <= middle <= high")
    print("low / middle / high: " + " / ".join(f"{x/a.price-1:+.1%}" for x in (a.low, a.middle, a.high)))
    try:
        loss, gain, back, p = payoff(a.price, a.low, a.middle)
        print(f"middle-case gain is {gain/loss:.2f}x the low-case loss; after that loss it takes {back:+.1%} to recover")
        print(f"if only the low and middle cases could happen, the average result is zero when the low case is {p:.1%} likely; above that it is a loss")
    except ValueError as e:
        print(f"break-even chance not calculated: {e}")
    if a.chances:
        if len(a.chances) != 3 or min(a.chances) < 0 or abs(sum(a.chances) - 1) > 0.001:
            sys.exit("error: chances must be non-negative and add to 1")
        r = [x / a.price - 1 for x in (a.low, a.middle, a.high)]
        m = sum(c * x for c, x in zip(a.chances, r))
        sd = math.sqrt(sum(c * (x - m) ** 2 for c, x in zip(a.chances, r)))
        print(f"with those chances: average {m:+.1%}, spread (standard deviation) {sd:.1%}")
    print("Excludes dividends, costs and tax. The low case is an estimate, not a floor.")


def flows(text):
    v = [float(x) for x in text.split(",")]
    if not 1 <= len(v) <= 10 or not all(map(math.isfinite, v)):
        raise argparse.ArgumentTypeError("needs 1 to 10 yearly cash flows")
    return v


def dcf_value(cash, rate, terminal):
    """Present value of yearly cash flows, fading growth to the terminal rate by year 10, then a perpetuity."""
    if rate <= terminal:
        raise ValueError("the discount rate must exceed terminal growth")
    if cash[-1] <= 0:
        raise ValueError("the last cash flow must be positive")
    cash = list(cash)
    g = cash[-1] / cash[-2] - 1 if len(cash) > 1 and cash[-2] > 0 else terminal
    left = 10 - len(cash)
    for k in range(1, left + 1):
        cash.append(cash[-1] * (1 + g + (terminal - g) * k / left))
    pv = sum(x / (1 + rate) ** y for y, x in enumerate(cash, 1))
    tail = cash[-1] * (1 + terminal) / (rate - terminal) / (1 + rate) ** len(cash)
    return pv + tail, tail / (pv + tail)


def dcf(a):
    if a.shares <= 0 or a.price <= 0:
        sys.exit("error: shares and price must be positive")
    try:
        ev, tail = dcf_value(a.cash, a.rate, a.terminal)
        per = lambda r, t: (dcf_value(a.cash, r, t)[0] - a.net_debt) / a.shares
        print(f"value per share {per(a.rate, a.terminal):.2f} vs price {a.price:g} ({per(a.rate, a.terminal)/a.price-1:+.0%}); {tail:.0%} of the value comes after year 10")
        rates, grows = [a.rate - .01, a.rate, a.rate + .01], [a.terminal - .01, a.terminal, a.terminal + .01]
        print("| Discount rate | " + " | ".join(f"terminal {t:.1%}" for t in grows) + " |\n|---|---|---|---|")
        for r in rates:
            print(f"| {r:.1%} | " + " | ".join(f"{per(r, t):.2f}" if r > t else "-" for t in grows) + " |")
    except ValueError as e:
        sys.exit(f"error: {e}")
    print("Use enterprise cash flow with WACC and net debt, or equity cash flow with cost of equity and net debt 0. Do not mix them.")


def breakeven_return(keep, cost, tax, gain):
    return (1 + keep) / (1 - cost - tax * max(gain, 0)) - 1


def switch(a):
    if not (0 <= a.cost < 1 and 0 <= a.tax < 1 and a.gain < 1 and a.cost + a.tax * max(a.gain, 0) < 1):
        sys.exit("error: cost, tax and gain must be fractions below 1")
    need = breakeven_return(a.keep, a.cost, a.tax, a.gain)
    print(f"keep earns {a.keep:+.1%}; a replacement must earn {need:+.1%} to match it; cash earns {a.cash_yield:+.1%}")
    print(f"hurdle gap vs cash {a.keep - a.cash_yield:+.1%}. Ignores tax due later on the holding, so it overstates the hurdle. Not tax advice.")


def incremental_roic(a):
    if a.capital_end <= a.capital_start:
        sys.exit("error: invested capital did not grow, so incremental return on capital is not meaningful")
    r = (a.nopat_end - a.nopat_start) / (a.capital_end - a.capital_start)
    print(f"incremental return on invested capital {r:.1%} vs cost of capital {a.wacc:.1%}: " + ("above" if r > a.wacc else "at or below") + ". Check for acquisitions and one-off items.")


def max_drawdown(r):
    level = peak = 1.0
    low = 0.0
    for x in r:
        level *= 1 + x
        peak = max(peak, level)
        low = min(low, level / peak - 1)
    return low


def cov_matrix(R, names, shrink=0.2):
    """Sample covariance pulled part-way toward zero correlation, to limit noise."""
    return [[st.covariance(R[x], R[y]) * (1 if x == y else 1 - shrink) for y in names] for x in names]


def cap_simplex(v, total, cap):
    """Nearest weights between 0 and cap that add to total."""
    lo, hi = min(v) - cap - total, max(v)
    for _ in range(100):
        m = (lo + hi) / 2
        if sum(min(cap, max(0, x - m)) for x in v) > total:
            lo = m
        else:
            hi = m
    return [min(cap, max(0, x - hi)) for x in v]


def min_variance(C, total, cap, steps=4000):
    n = len(C)
    w, rate = [total / n] * n, 0.5 / max(sum(abs(x) for x in row) for row in C)
    for _ in range(steps):
        w = cap_simplex([w[i] - rate * 2 * sum(C[i][j] * w[j] for j in range(n)) for i in range(n)], total, cap)
    return w


def portfolio(a):
    w = {}
    with open(a.weights, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            t = r["ticker"].strip().upper()
            if t in w:
                sys.exit(f"error: duplicate {t}")
            w[t] = (float(r["weight"]), (r.get("group") or "ungrouped").strip(), float(r["shock"]) if r.get("shock") else None)
    if min(x[0] for x in w.values()) < 0 or abs(sum(x[0] for x in w.values()) - 1) > 0.005:
        sys.exit("error: weights must be non-negative decimals adding to 1, including CASH")
    risky = [t for t in w if t != "CASH" and w[t][0] > 0]
    px, missing = {}, []
    for t in risky:
        p = a.data_dir / f"{t}.csv"
        px[t] = read(p) if p.exists() else missing.append(t)
    if missing:
        sys.exit(f"error: no price history for {', '.join(missing)}; do not assume zero risk")
    bench = read(a.data_dir / f"{a.benchmark}.csv") if a.benchmark else None
    dates = sorted(set.intersection(*map(set, list(px.values()) + ([bench] if bench else []))))
    if len(dates) < 30:
        sys.exit("error: fewer than 30 shared dates")
    change = lambda s: [s[y] / s[x] - 1 for x, y in zip(dates, dates[1:])]
    R = {t: change(px[t]) for t in risky}
    n, ppy = len(dates) - 1, a.periods
    print(f"{dates[0]} to {dates[-1]}, {n} returns, {ppy} per year; weights held constant")
    top = sorted(w.items(), key=lambda x: -x[1][0])
    hhi = sum(x[0] ** 2 for x in w.values())
    print(f"largest {', '.join(f'{t} {x[0]:.0%}' for t, x in top[:3])} | equal to about {1/hhi:.1f} equal positions by weight")
    groups = {}
    for t, x in w.items():
        groups[x[1]] = groups.get(x[1], 0) + x[0]
    print("groups: " + ", ".join(f"{g} {x:.0%}" for g, x in sorted(groups.items(), key=lambda x: -x[1])))
    port = [sum(w[t][0] * R[t][i] for t in risky) for i in range(n)]
    var = st.variance(port)
    print(f"volatility {math.sqrt(var*ppy):.0%} a year | worst drop in period {max_drawdown(port):.0%} | period return {math.prod(1+r for r in port)-1:+.0%}")
    if bench:
        b = change(bench)
        print(f"beta to {a.benchmark} {st.covariance(port, b)/st.variance(b):.2f} | correlation {st.correlation(port, b):.2f}")
        down = [i for i in range(n) if b[i] < 0]
        if down:
            print(f"in the {len(down)} periods when {a.benchmark} fell, the portfolio moved {sum(port[i] for i in down)/sum(b[i] for i in down):.1f}x as much")
    pairs = sorted(((st.correlation(R[x], R[y]), x, y) for i, x in enumerate(risky) for y in risky[i+1:]), reverse=True)
    if pairs:
        print(f"average pair correlation {st.mean(p[0] for p in pairs):.2f} | highest " + ", ".join(f"{x}-{y} {c:.2f}" for c, x, y in pairs[:4]))
    half = n // 2
    if half >= 20:
        late = lambda f: f(half, n)
        vol = lambda x, y: st.stdev(port[x:y]) * math.sqrt(ppy)
        cor = lambda x, y: st.mean(st.correlation(R[p][x:y], R[q][x:y]) for i, p in enumerate(risky) for q in risky[i+1:]) if len(risky) > 1 else float("nan")
        print(f"first half vs second half: volatility {vol(0, half):.0%} vs {late(vol):.0%}, average correlation {cor(0, half):.2f} vs {late(cor):.2f}")
    print("each holding (volatility, worst drop): " + ", ".join(f"{t} {st.stdev(R[t])*math.sqrt(ppy):.0%}, {max_drawdown(R[t]):.0%}" for t in risky))
    share = {t: w[t][0] * st.covariance(R[t], port) / var for t in risky}
    print("share of risk vs weight: " + ", ".join(f"{t} {s:.0%}/{w[t][0]:.0%}" for t, s in sorted(share.items(), key=lambda x: -x[1])))
    by = {}
    for t in risky:
        by[w[t][1]] = by.get(w[t][1], 0) + share[t]
    if len(by) > 1:
        print("share of risk vs weight by group: " + ", ".join(f"{g} {x:.0%}/{groups[g]:.0%}" for g, x in sorted(by.items(), key=lambda x: -x[1])))
    if all(w[t][2] is not None for t in risky):
        print(f"stress loss from supplied shocks {sum(w[t][0]*w[t][2] for t in risky):+.1%}")
    else:
        print("stress loss not computed: every ticker needs a shock value")
    if a.cap:
        total = 1 - w.get("CASH", (0,))[0]
        if a.cap * len(risky) < total - 1e-9:
            sys.exit("error: the cap is too low to hold the invested share")
        inv = {t: 1 / st.stdev(R[t]) for t in risky}
        mix, free = {}, set(risky)
        while free:
            left = total - sum(mix.values())
            trial = {t: left * inv[t] / sum(inv[k] for k in free) for t in free}
            over = [t for t in free if trial[t] > a.cap + 1e-12]
            if not over:
                mix.update(trial)
                break
            for t in over:
                mix[t] = a.cap
                free.remove(t)
        alt = [sum(mix[t] * R[t][i] for t in risky) for i in range(n)]
        print(f"comparison mix, inverse volatility capped at {a.cap:.0%}: " + ", ".join(f"{t} {x:.0%}" for t, x in sorted(mix.items(), key=lambda x: -x[1])))
        print(f"  its volatility {st.stdev(alt)*math.sqrt(ppy):.0%}, worst drop {max_drawdown(alt):.0%}")
        half = n // 2
        if half >= 20:
            fit = {t: R[t][:half] for t in risky}
            m = dict(zip(risky, min_variance(cov_matrix(fit, risky), total, a.cap)))
            test = [sum(m[t] * R[t][i] for t in risky) for i in range(half, n)]
            print(f"lowest-volatility mix built on the first half, capped at {a.cap:.0%}: " + ", ".join(f"{t} {x:.0%}" for t, x in sorted(m.items(), key=lambda x: -x[1]) if x >= .005))
            print(f"  tested on the second half: volatility {st.stdev(test)*math.sqrt(ppy):.0%} vs {st.stdev(port[half:])*math.sqrt(ppy):.0%} for current weights, worst drop {max_drawdown(test):.0%} vs {max_drawdown(port[half:]):.0%}")
        print("Mixes illustrate past risk. They are not recommended allocations.")
    if a.swap:
        try:
            out, new = (x.strip().upper() for x in a.swap.split("="))
        except ValueError:
            sys.exit("error: --swap needs OLD=NEW")
        if out not in risky or new in w or not (a.data_dir / f"{new}.csv").exists():
            sys.exit("error: --swap needs a current holding and a new ticker with price history")
        q = read(a.data_dir / f"{new}.csv")
        if any(d not in q for d in dates):
            sys.exit(f"error: {new} is missing some of the shared dates")
        z = change(q)
        alt = [port[i] + w[out][0] * (z[i] - R[out][i]) for i in range(n)]
        print(f"swap {out} for {new} at the same weight: volatility {st.stdev(alt)*math.sqrt(ppy):.0%} vs {st.stdev(port)*math.sqrt(ppy):.0%}, worst drop {max_drawdown(alt):.0%} vs {max_drawdown(port):.0%}. Past risk only; says nothing about returns.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scenario")
    s.add_argument("--price", type=float, required=True)
    s.add_argument("--eps", type=float, required=True, help="earnings per share on the same basis as the multiples")
    s.add_argument("--growth", type=triple, required=True, help="yearly growth, e.g. --growth=-0.1,0.08,0.15")
    s.add_argument("--multiple", type=triple, required=True, help="exit P/E, e.g. --multiple=10,16,22")
    s.add_argument("--required", type=float, default=0.10, help="required yearly return for the reverse check")
    s.set_defaults(fn=scenario)
    s = sub.add_parser("path")
    s.add_argument("--price", type=float, required=True)
    for y in (1, 3, 5):
        s.add_argument(f"--eps{y}", type=triple, required=True)
        s.add_argument(f"--multiple{y}", type=triple, required=True)
    s.add_argument("--floor", type=float, help="justified bear-case value per share")
    s.set_defaults(fn=path)
    s = sub.add_parser("odds", help="what a low, middle and high price imply")
    for k in ("price", "low", "middle", "high"):
        s.add_argument("--" + k, type=float, required=True)
    s.add_argument("--chances", type=lambda t: [float(x) for x in t.split(",")], help="low,middle,high adding to 1")
    s.set_defaults(fn=odds)
    s = sub.add_parser("dcf")
    s.add_argument("--cash", type=flows, required=True, help="yearly cash flows, up to 10")
    s.add_argument("--rate", type=float, required=True)
    s.add_argument("--terminal", type=float, required=True)
    s.add_argument("--net-debt", type=float, default=0)
    s.add_argument("--shares", type=float, required=True)
    s.add_argument("--price", type=float, required=True)
    s.set_defaults(fn=dcf)
    s = sub.add_parser("switch", help="return a replacement needs after costs and tax")
    s.add_argument("--keep", type=float, required=True, help="expected return from keeping the holding")
    s.add_argument("--cash-yield", type=float, required=True)
    s.add_argument("--cost", type=float, default=0.001, help="round-trip cost as a fraction")
    s.add_argument("--tax", type=float, default=0, help="tax rate on the gain")
    s.add_argument("--gain", type=float, default=0, help="unrealized gain as a fraction of current value")
    s.set_defaults(fn=switch)
    s = sub.add_parser("roic")
    for k in ("nopat-start", "nopat-end", "capital-start", "capital-end", "wacc"):
        s.add_argument("--" + k, type=float, required=True)
    s.set_defaults(fn=incremental_roic)
    s = sub.add_parser("portfolio")
    s.add_argument("data_dir", type=pathlib.Path, help="TICKER.csv files with date,close")
    s.add_argument("--weights", required=True, help="CSV: ticker,weight,group,shock (CASH allowed)")
    s.add_argument("--benchmark")
    s.add_argument("--periods", type=int, default=252, help="returns per year: 252 daily, 52 weekly")
    s.add_argument("--cap", type=float, help="also show capped lower-risk mixes")
    s.add_argument("--swap", help="OLD=NEW: risk if one holding were replaced")
    s.set_defaults(fn=portfolio)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
