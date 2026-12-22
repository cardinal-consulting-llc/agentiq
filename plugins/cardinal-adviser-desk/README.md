# Cardinal Adviser Desk
Draft investment research for qualified professionals. Adviser Desk runs a ten-stage study covering prices, news, filings, valuation, charts, portfolio risk and a critical review, then prepares draft rankings and statuses for you to check.

**Every result is a draft until a qualified person reviews it.** Rankings start with a draft label. Approve in your firm's own system or in the chat; the plugin records the reviewer's name, credential, date and your record number against that version, and any later change to a ranking cancels it. The plugin does not verify credentials and does not replace your firm's supervision, suitability checks or record keeping. Tell clients when AI was used. Private investors should use Cardinal Portfolio Lens instead.

## Install
In Claude Code:
```
/plugin install cardinal-adviser-desk --marketplace cardinal-consulting-llc/agentiq
```

## Try it
1. "Prepare a draft review of this model portfolio, with risk by holding and what blocks each idea."
2. "Build bear, base and bull cases for this company and show which assumption matters most."
3. "Score my forecast log and show where I was overconfident."

## Test with sample data
The skill includes three fictional stocks and an index in `skills/adviser-desk/examples`. From the `skills/adviser-desk` folder:
```
python3 scripts/analytics.py portfolio examples/data --weights examples/weights.csv --benchmark EXAMPLE-INDEX --cap 0.60
python3 scripts/technicals.py examples/data/EXAMPLE-A.csv --benchmark examples/data/EXAMPLE-INDEX.csv
python3 scripts/decision_engine.py examples/run.json
```

## What it runs, reads and sends
- Runs the Python scripts in this plugin's `scripts` folder. They need Python 3.10 or later, use no other packages and make no network calls.
- Reads only files and prices you give it, or that a data tool you connected returns. It includes no market data.
- Uses the web search and data tools already in your Claude session to look up public information. Ticker symbols appear in those searches.
- Sends nothing to Cardinal Consulting. The plugin has no server, account or usage tracking.
- Creates files, dashboards or scheduled checks only when you ask.

Use a price source you have the right to use. Many free websites do not allow automated or commercial use.

## Troubleshooting
| Problem | What to do |
|---|---|
| No live prices | Connect a market-data tool, or attach a CSV with `date,close` (add `open,high,low,volume` for chart measures) |
| "fewer than 30 shared dates" | The price files cover different dates; export the same period for each |
| INSUFFICIENT DATA in a signal test | Use more years or more tickers |
| A script fails | Run `python3 scripts/selftest.py` from the skill folder and include the output when you contact support |

## Limits
Outputs can be wrong or out of date. Check figures against the source. No signal in the bundled dated test was supported, and the plugin has no proven track record. It places no trades. Leave client names and account numbers out of files and dashboards.

## Support, privacy and license
Support: cardinalcapitaladmin@gmail.com. Privacy: see `PRIVACY.md`. License: Apache 2.0, see `LICENSE`.
