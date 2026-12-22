# Cardinal Portfolio Lens
Understand what you own. Portfolio Lens gives individual investors general research on stocks and portfolios: how concentrated a portfolio is, how its holdings move together, what a share price assumes, and the evidence on both sides of a stock.

It does not give personal recommendations. There are no buy, sell or hold calls, rankings, entry prices or position sizes. Results are prepared with AI, are general information, and are not investment advice. For a personal recommendation, speak with a licensed adviser.

## Install
In Claude Code:
```
/plugin install cardinal-portfolio-lens --marketplace cardinal-consulting-llc/agentiq
```

## Try it
1. "Here are my tickers and weights. How concentrated am I, and which holdings move together?"
2. "What does the current price of this stock assume about growth, and what is the strongest case against it?"
3. "Someone told me to buy whenever RSI drops below 30. Has that worked on these price files?"

## Test with sample data
The skill includes three fictional stocks and an index in `skills/portfolio-lens/examples`. From the `skills/portfolio-lens` folder:
```
python3 scripts/analytics.py portfolio examples/data --weights examples/weights.csv --benchmark EXAMPLE-INDEX
python3 scripts/technicals.py examples/data/EXAMPLE-A.csv --benchmark examples/data/EXAMPLE-INDEX.csv
python3 scripts/report.py build examples/study.json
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
Outputs can be wrong or out of date. Check figures against the source. No signal in the bundled dated test was supported, and the plugin has no proven track record. It places no trades.

## Support, privacy and license
Support: cardinalcapitaladmin@gmail.com. Privacy: see `PRIVACY.md`. License: Apache 2.0, see `LICENSE`.
