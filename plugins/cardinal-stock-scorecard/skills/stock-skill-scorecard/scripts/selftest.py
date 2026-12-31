#!/usr/bin/env python3
"""Checks scorecard.py on made-up data with answers worked out by hand. Run after installing or changing it."""
import copy, json, os, pathlib, random, subprocess, sys, tempfile
import scorecard as S

HERE = pathlib.Path(__file__).parent
fails = 0


def check(name, ok, extra=""):
    global fails
    fails += not ok
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"  {extra}"))


def run(tmp, today, cmd, data=None, *more):
    args = [sys.executable, str(HERE / "scorecard.py"), cmd]
    if data is not None:
        f = tmp / "in.json"
        f.write_text(data if isinstance(data, str) else json.dumps(data))
        args.append(str(f))
    r = subprocess.run(args + ["--log", str(tmp / "card.jsonl"), *more], capture_output=True, text=True, env={**os.environ, "SCORECARD_TEST_TODAY": today})
    return r.returncode, r.stdout + r.stderr


T = ["AAA", "BBB", "CCC", "DDD", "EEE"]
SCALE = {"BUY": "LONG", "STARTER": "LONG", "WAIT": "NEUTRAL", "NO DATA": "NONE", "AVOID": "AVOID", "EXIT": "AVOID"}
SEASON = {"name": "Test", "opened": "2030-01-02", "benchmark": "SPY", "checkpoints": [1, 3], "tickers": T, "chosen_by": "made up",
          "skills": [{"id": "one", "version": "1", "conflict": "none", "scale": SCALE}, {"id": "two", "version": "1", "conflict": "owner sells it", "scale": {"NO CALL": "NONE"}, "target_rule": {"long_at": .15, "avoid_at": 0}}]}
P = dict.fromkeys(T, 100.0)
ONE = {"skill": "one", "date": "2030-01-02", "bench": 500, "prices": P, "calls": [{"ticker": t, "raw": w} for t, w in zip(T, ["buy", "AVOID", "WAIT", "BUY", "NO DATA"])]}
TWO = {"skill": "two", "date": "2030-01-02", "bench": 500, "prices": P, "calls": [{"ticker": "AAA", "target": 115, "prob": .8}, {"ticker": "BBB", "target": 100}, {"ticker": "CCC", "target": 110}, {"ticker": "DDD", "target": 90}, {"ticker": "EEE", "raw": "no call"}]}
CLOSE = {"round": "2030-01-02", "months": 1, "date": "2030-02-04", "source": "made up", "bench": {"close": 505, "paid": 5},
         "stocks": {"AAA": {"close": 110, "paid": 2}, "BBB": {"close": 92}, "CCC": {"close": 107}, "DDD": {"close": 0, "why": "bankrupt"}, "EEE": {"close": 102}}}

with tempfile.TemporaryDirectory() as d:
    tmp = pathlib.Path(d)
    go = lambda *a: run(tmp, *a)
    check("season opens", go("2030-01-02", "open", SEASON)[0] == 0)
    check("season cannot be opened twice", go("2030-01-02", "open", SEASON)[0] != 0)
    x = copy.deepcopy(ONE); x["calls"].pop()
    check("a skipped stock is refused", "Missing: EEE" in go("2030-01-02", "call", x)[1])
    x = copy.deepcopy(ONE); x["calls"][0]["raw"] = "probably buy"
    check("a word outside the table is refused", go("2030-01-02", "call", x)[0] != 0)
    check("late calls are refused", "after the fact" in go("2030-01-07", "call", ONE)[1])
    check("calls lock", go("2030-01-02", "call", ONE)[0] == 0)
    check("calls cannot be locked twice", go("2030-01-02", "call", ONE)[0] != 0)
    x = copy.deepcopy(TWO); x["prices"]["AAA"] = 99.0
    check("a different starting price is refused", go("2030-01-02", "call", x)[0] != 0)
    check("second skill locks", go("2030-01-02", "call", TWO)[0] == 0)
    x = copy.deepcopy(SEASON["skills"][0]); 
    check("the same id cannot enter again", go("2030-01-10", "enter", x)[0] != 0)
    check("early prices are refused", go("2030-02-04", "prices", {**CLOSE, "date": "2030-02-01"})[0] != 0)
    x = copy.deepcopy(CLOSE); del x["stocks"]["DDD"]
    check("a missing loser is refused", "Missing: DDD" in go("2030-02-04", "prices", x)[1])
    check("prices record", go("2030-02-04", "prices", CLOSE)[0] == 0)
    check("prices cannot be replaced", go("2030-02-05", "prices", CLOSE)[0] != 0)
    code, text = go("2030-02-05", "score", None, "--json", str(tmp / "s.json"), "--md", str(tmp / "s.md"))
    g = json.loads((tmp / "s.json").read_text())
    r = {x["skill"]: x for x in g["checkpoints"][0]["rows"]}
    # Index: (505+5)/500-1 = +2%. Gaps: AAA +10%, BBB -10%, CCC +5%, DDD -102%, EEE 0%.
    near = lambda a, b: abs(a - b) < 1e-9
    check("edge matches the hand sum (one)", near(r["one"]["edge"], (.10 + .10 - 1.02) / 5), r["one"]["edge"])
    check("edge matches the hand sum (two)", near(r["two"]["edge"], (.10 + .10 + 1.02) / 5), r["two"]["edge"])
    check("buying everything matches", near(r["one"]["everything"], (.10 - .10 + .05 - 1.02) / 5))
    # Group average gap is -19.4%, so AAA +29.4%, BBB +9.4%, CCC +24.4%, DDD -82.6%, EEE +19.4%.
    check("edge in group matches the hand sum", near(r["one"]["group_edge"], (.294 - .094 - .826) / 5) and near(r["two"]["group_edge"], (.294 - .094 + .826) / 5), r["one"]["group_edge"])
    check("right counts", (r["one"]["right"], r["one"]["directional"], r["two"]["right"], r["two"]["directional"]) == (2, 3, 3, 3))
    check("Brier score", near(r["two"]["brier"], .04) and r["two"]["brier_n"] == 1)
    check("small samples say TOO EARLY", all(x["verdict"] == "TOO EARLY" for x in r.values()))
    check("test data is marked", "TEST DATA" in text)
    check("the conflict is printed", "owner sells it" in text)
    check("an ungraded checkpoint shows as overdue", "OVERDUE" in go("2030-05-01", "due")[1] and "Overdue, not yet graded: 2030-01-02" in go("2030-05-01", "score")[1])
    check("a skill that skips a round is named", "no calls from two" in (go("2030-05-02", "call", {**ONE, "date": "2030-05-02"}), go("2030-05-02", "due"))[1][1])
    log = tmp / "card.jsonl"; good = log.read_text()
    log.write_text(good.replace('"class":"AVOID"', '"class":"LONG"', 1))
    check("an edited call is caught", "changed at line 2" in go("2030-05-02", "verify")[1])
    log.write_text("\n".join(good.splitlines()[:1] + good.splitlines()[2:]) + "\n")
    check("a deleted entry is caught", go("2030-05-02", "verify")[0] != 0)

    log.unlink()
    go("2030-01-02", "open", SEASON)
    b = {"n": 1, "previous": "0" * 64, "asof": "2030-01-02", "verdicts": [[t, w, "100.00", None] for t, w in zip(T, ["BUY", "AVOID", "WAIT", "STARTER", "EXIT"])]}
    line = S.canon({**b, "sha": S.sha(b)}) + "\n"
    check("an edited verdict log is refused", go("2030-01-02", "import", line.replace("AVOID", "BUY"), "--skill", "one", "--bench", "500")[0] != 0)
    out = go("2030-01-02", "import", line, "--skill", "one", "--bench", "500")[1]
    check("a verdict log imports", "LONG 2, AVOID 2, NEUTRAL 1, NONE 0" in out, out)

all_buy = [[("LONG", e) for e in (.3, -.1, .2)]]
check("buying everything scores zero in the group", abs(S.edge(S.within(all_buy))) < 1e-12)
check("month ends", str(S.months_on(S.dt.date(2030, 11, 30), 3)) == "2031-02-28")
check("overlapping rounds are dropped", S.separate(["2030-01-02", "2030-02-04", "2030-04-02", "2030-07-02"], 3) == ["2030-01-02", "2030-04-02", "2030-07-02"])

# Random callers should almost never look skilled; a caller that is right 80% of the time should.
rng = random.Random(7); S.SHUFFLES = 300
def fake(skill):
    out = []
    for _ in range(4):
        r = []
        for _ in range(20):
            e = rng.gauss(0, .1); up = (e > 0) if rng.random() < skill else (rng.random() < .5)
            r.append(("LONG" if up else "AVOID", e))
        out.append(r)
    return out
lucky = sum(S.shuffle_p(fake(0)) < .05 for _ in range(200))
found = sum(S.shuffle_p(fake(.6)) < .05 for _ in range(50))
check("random callers rarely pass", lucky <= 20, lucky)
check("skilled callers are found", found >= 45, found)
print(f"\n{'ALL CHECKS PASSED' if not fails else str(fails) + ' FAILED'}  (random callers passing before the correction: {lucky} of 200)")
sys.exit(bool(fails))
