#!/usr/bin/env python3
"""Check the calculation scripts against separately written formulas and hand-worked answers. No network."""
import datetime as dt, math, pathlib, random, statistics as st, subprocess, sys, tempfile
sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analytics as an, technicals as tc

results = []


def check(name, ok):
    results.append(bool(ok))
    print(("pass " if ok else "FAIL ") + name)


def near(a, b, tol=1e-8):
    return a is not None and b is not None and abs(a - b) <= tol * max(1, abs(b))


def bars(n, seed=1):
    rnd, day, c, out = random.Random(seed), dt.date(2020, 1, 1), 100.0, []
    while len(out) < n:
        if day.weekday() < 5:
            o = c * math.exp(rnd.gauss(0, .01))
            c = o * math.exp(rnd.gauss(0, .02))
            out.append({"date": day, "open": o, "high": max(o, c) * (1 + rnd.random() * .01), "low": min(o, c) * (1 - rnd.random() * .01), "close": c, "volume": rnd.randint(1000, 9000)})
        day += dt.timedelta(1)
    return out


def run(script, *args):
    r = subprocess.run([sys.executable, "-B", str(HERE / script), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def chart_checks():
    rows = bars(400)
    h, l, c, v = ([r[k] for r in rows] for k in ("high", "low", "close", "volume"))
    n, o = len(c), tc.analyze(rows)
    check("simple averages", all(near(o["averages"][k]["value"], sum(c[-k:]) / k) for k in tc.AVERAGES))
    # Closed-form weights instead of the running update.
    def ema(x, k):
        a, m = 2 / (k + 1), len(x) - k
        return sum(x[:k]) / k * (1 - a) ** m + sum(a * (1 - a) ** (m - 1 - i) * x[k + i] for i in range(m))
    line = [ema(c[:i], 12) - ema(c[:i], 26) for i in range(26, n + 1)]
    ppo = [100 * (ema(c[:i], 12) / ema(c[:i], 26) - 1) for i in range(26, n + 1)]
    check("MACD and signal", near(o["macd"], line[-1]) and near(o["macd_signal"], ema(line, 9)))
    check("PPO and signal", near(o["ppo"], ppo[-1]) and near(o["ppo_signal"], ema(ppo, 9)))
    def wilder(x, k=14):
        m = len(x) - k
        return sum(x[:k]) / k * (1 - 1 / k) ** m + sum((1 - 1 / k) ** (m - 1 - i) / k * x[k + i] for i in range(m))
    dif = [b - a for a, b in zip(c, c[1:])]
    up, dn = wilder([max(x, 0) for x in dif]), wilder([max(-x, 0) for x in dif])
    check("RSI", near(o["rsi14"], 100 - 100 / (1 + up / dn)))
    check("ATR", near(o["atr14"], wilder([max(h[i], c[i - 1]) - min(l[i], c[i - 1]) for i in range(1, n)])))
    check("OBV share", near(o["obv_20d_share"], sum(math.copysign(v[i], c[i] - c[i - 1]) for i in range(n - 20, n)) / sum(v[-20:])))
    ad = lambda H, L, C, V: ((C - L) - (H - C)) / (H - L) * V
    check("daily A/D share", near(o["ad_20d_share"], sum(ad(h[i], l[i], c[i], v[i]) for i in range(n - 20, n)) / sum(v[-20:])))
    weeks = {}
    for r in rows:
        weeks.setdefault(r["date"] - dt.timedelta(r["date"].weekday()), []).append(r)
    wk = [w for _, w in sorted(weeks.items()) if w[-1]["date"].weekday() == 4]
    W = [(max(r["high"] for r in w), min(r["low"] for r in w), w[-1]["close"], sum(r["volume"] for r in w)) for w in wk]
    check("weekly A/D built from weekly bars", near(o["ad_10w_share"], sum(ad(*w) for w in W[-10:]) / sum(w[3] for w in W[-10:])))
    wed = max(i for i, r in enumerate(rows) if r["date"].weekday() == 2)
    check("unfinished week dropped", tc.weekly(rows[:wed + 1])[-1]["date"].weekday() == 4)
    check("20-day z-score", near(o["z_20d"], (c[-1] - st.fmean(c[-20:])) / st.pstdev(c[-20:])))
    b = st.linear_regression(range(126), c[-126:])
    res = [y - b.slope * i - b.intercept for i, y in enumerate(c[-126:])]
    check("126-day regression distance", near(o["regression_126d"]["position_sd"], res[-1] / math.sqrt(sum(r * r for r in res) / 124), 1e-6))
    ok = True
    for f, s in tc.CROSSES:
        d = [sum(c[i - f + 1:i + 1]) / f - sum(c[i - s + 1:i + 1]) / s for i in range(s - 1, n)]
        k = max((i for i in range(1, len(d)) if d[i] * d[i - 1] < 0), default=None)
        x = o["crossovers"][f"{f}/{s}"]
        ok &= x is None if k is None else x["date"] == str(rows[s - 1 + k]["date"]) and x["direction"] == ("up" if d[k] > 0 else "down")
    check("six crossovers", ok)
    check("52-week range", near(o["range_52w"]["high"], max(h[-252:])) and near(o["range_52w"]["low"], min(l[-252:])))
    flat = lambda i, lo, hi: {"date": dt.date(2024, 1, 1) + dt.timedelta(i), "open": lo, "low": lo, "high": hi, "close": hi, "volume": 1}
    g = [flat(0, 99, 100), flat(1, 110, 112), flat(2, 105, 111)]
    check("gap partly filled", tc.gaps(g)[0]["open_range"] == [100, 105])
    check("gap fully filled", tc.gaps(g + [flat(3, 99, 106)]) == [])
    x = [10, 11, 12, 11, 10, 9, 8, 9, 10, 11, 13, 11, 10]
    check("swing points", tc.swings(x, x, 2) == ([2, 10], [6]))
    check("volume divergence", tc.divergence(x, [5 if i != 10 else 4 for i in range(13)], [2, 10], [6]) != [])
    check("stages", tc.stage([100 * 1.01 ** i for i in range(60)]) == "2 advancing" and tc.stage([100 * .99 ** i for i in range(60)]) == "4 declining")
    # Nothing calculated at a past date may change when later prices arrive.
    ok = True
    for f in (lambda x: tc.sma(x, 50), tc.rsi, lambda x: tc.macd(x)[2], lambda x: tc.macd(x)[3]):
        ok &= f(c)[:300] == f(c[:300])
    check("no look-ahead in chart series", ok)


def value_checks():
    v, tail = an.dcf_value([100] * 10, .10, 0)
    check("DCF equals a level perpetuity", near(v, 1000) and near(tail, 1.1 ** -10))
    v, _ = an.dcf_value([100, 103], .08, .03)
    check("DCF equals a growing perpetuity", near(v, 100 / .05))
    try:
        an.dcf_value([100], .03, .03)
        check("DCF rejects rate at or below growth", False)
    except ValueError:
        check("DCF rejects rate at or below growth", True)
    # $100 position, 50% gain taxed at 20%, 1% cost: $89 left must grow to $110.
    check("switching hurdle", near(an.breakeven_return(.10, .01, .20, .50), 110 / 89 - 1))
    loss, gain, back, p = an.payoff(100, 80, 118)
    check("break-even chance", near(p, 18 / 38) and near(p * 80 + (1 - p) * 118, 100) and near(80 * (1 + back), 100))
    check("worst drop", near(an.max_drawdown([.10, -.50, .20, -.10]), -.5) and near(an.max_drawdown([.1, .1]), 0))
    w = an.min_variance([[.04, 0], [0, .01]], 1, 1)
    check("lowest-volatility mix, two assets", near(w[0], .2, 1e-6) and near(w[1], .8, 1e-6))
    w = an.min_variance([[.04, 0], [0, .01]], 1, .6)
    check("lowest-volatility mix, capped", near(w[1], .6, 1e-6))
    rnd = random.Random(3)
    R = {t: [rnd.gauss(0, .01 * (i + 1)) for _ in range(200)] for i, t in enumerate("ABCD")}
    C = an.cov_matrix(R, list(R))
    var = lambda w: sum(w[i] * w[j] * C[i][j] for i in range(4) for j in range(4))
    w = an.min_variance(C, 1, .5)
    best = min(var([a / 50, b / 50, c / 50, (50 - a - b - c) / 50]) for a in range(26) for b in range(26) for c in range(26) if 0 <= 50 - a - b - c <= 25)
    check("lowest-volatility mix beats a grid search", var(w) <= best * (1 + 1e-6) and near(sum(w), 1, 1e-6) and max(w) <= .5 + 1e-9)


def write(folder, name, closes, start=dt.date(2018, 1, 1)):
    day, out = start, ["date,close"]
    for c in closes:
        while day.weekday() > 4:
            day += dt.timedelta(1)
        out.append(f"{day},{c:.6f}")
        day += dt.timedelta(1)
    (folder / f"{name}.csv").write_text("\n".join(out))


def portfolio_checks():
    with tempfile.TemporaryDirectory() as tmp:
        d, rnd = pathlib.Path(tmp), random.Random(5)
        m = [rnd.gauss(0, .01) for _ in range(200)]
        level = lambda r: [100 * math.prod(1 + x for x in r[:i]) for i in range(len(r) + 1)]
        write(d, "MKT", level(m)); write(d, "DBL", level([2 * x for x in m])); write(d, "ONE", level(m)); write(d, "LOW", level([x / 2 for x in m]))
        (d / "w.txt").write_text("ticker,weight,group\nDBL,0.5,a\nONE,0.5,b\n")
        code, out = run("analytics.py", "portfolio", d, "--weights", d / "w.txt", "--benchmark", "MKT", "--cap", "0.6", "--swap", "DBL=LOW")
        vol = st.stdev(m) * math.sqrt(252)
        check("portfolio beta of 2x and 1x market is 1.5", code == 0 and "1.50" in out)
        check("group share of risk", "by group: a 67%/50%, b 33%/50%" in out)
        check("portfolio volatility", f"volatility {1.5 * vol:.0%} a year" in out)
        check("swap comparison", f"volatility {.75 * vol:.0%} vs {1.5 * vol:.0%}" in out)
        check("two windows and held-out mix reported", "first half vs second half" in out and "tested on the second half" in out)


def signal_checks(trials):
    """False-alarm rate on random prices, and detection of a planted effect."""
    with tempfile.TemporaryDirectory() as tmp:
        false = 0
        for k in range(trials):
            d, rnd = pathlib.Path(tmp) / f"r{k}", random.Random(100 + k)
            d.mkdir()
            for t in range(10):
                x, out = 100.0, []
                for _ in range(1300):
                    x *= math.exp(rnd.gauss(0.0003, .02))
                    out.append(x)
                write(d, f"T{t}", out)
            code, out = run("signal_test.py", d, "--horizon", "5,20")
            false += code != 0 or "  SUPPORTED" in out
        print(f"     random prices: {false} of {trials} datasets gave a false SUPPORTED")
        check("false alarms are rare on random prices", false <= max(1, trials * .15))
        d, rnd = pathlib.Path(tmp) / "planted", random.Random(9)
        d.mkdir()
        for t in range(12):
            x, boost = [100.0], 0
            for _ in range(1800):
                r = rnd.gauss(0, .02) + (.012 if boost > 0 else 0)
                boost -= 1
                x.append(x[-1] * math.exp(r))
                if boost <= 0 and len(x) > 20 and tc.rsi(x[-120:])[-1] < 30:
                    boost = 7
            write(d, f"P{t}", x)
        code, out = run("signal_test.py", d, "--horizon", "5")
        row = next((r for r in out.splitlines() if r.startswith("rsi_below_30")), "")
        check("planted rebound after RSI below 30 is found", row.endswith("  SUPPORTED"))


if __name__ == "__main__":
    chart_checks(); value_checks(); portfolio_checks(); signal_checks(int(sys.argv[1]) if len(sys.argv) > 1 else 5)
    print(f"{sum(results)} of {len(results)} checks passed")
    sys.exit(not all(results))
