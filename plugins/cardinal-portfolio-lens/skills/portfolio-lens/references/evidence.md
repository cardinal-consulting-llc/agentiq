# Evidence and signal tests
## Claims
Separate what was observed, what was calculated and what is judgment. Confirm decision-critical claims with a primary source or two independent ones; copies of one story count once. Show conflicts, do not average them. Recheck splits, units, currency and earnings basis before comparing figures.

## Has this chart signal worked?
`python3 scripts/signal_test.py DATA_DIR --horizon 5,20,60` tests 15 price rules on daily closes the user supplies or a licensed tool provides, one CSV per ticker with `date,close`. It keeps the last 30% of history for checking, subtracts each stock's average return and costs, and adjusts for the number of rules tried.
- SUPPORTED, NOT SUPPORTED and INSUFFICIENT DATA are the only verdicts. Quote them as printed.
- "Tested" is not "validated". Even a supported result describes the past and is not a reason to trade.
- Dated result: on December 21, 2026, 15 rules on 18 large US stocks and one gold fund over about five years gave 45 tests, and none was supported. The stocks were chosen in hindsight. Mention it when someone treats a chart signal as proven, described as the plugin publisher's own test that has not been checked by anyone else, and give outside evidence as well.
- Volume rules, chart patterns and options flow are not tested.

## Past cycles
Compare the present with at least one severe case, one quick recovery and one middle case, using the same index and closing prices. Say what is different now. Never average a few cases into a forecast.

## Script checks
`python3 scripts/selftest.py` checks the calculations against separately written formulas and hand-worked answers. It proves the arithmetic, not that any signal works. Do not use a script whose check fails.
