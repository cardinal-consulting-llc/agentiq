# Full study
Work through the areas in order. Mark each one yes, partly or no, with the source or the gap. An unavailable source is a gap, never a neutral or positive finding.

| Area | Enough to mark "yes" |
|---|---|
| Prices | Dated price per ticker, official close kept apart from after-hours, history and a benchmark over the same dates |
| News | Last 24 hours, 7 days and 30 days; duplicates removed; major claims confirmed with a primary source or two independent ones |
| Upcoming dates | Next earnings date or "unconfirmed", and major economic releases for 10 trading days |
| Economy and rates | One dated indicator each for growth, inflation, rates and credit, plus a competing reading |
| Company filings | Latest 10-K or 10-Q (or 20-F and 6-K) read through notes and risk factors; otherwise name what was read |
| Valuation | Low, middle and high case with stated drivers, plus what growth today's price implies |
| Charts | Trend, volume and volatility from `scripts/technicals.py`; signal claims checked against `evidence.md` |
| Portfolio risk | Weights, concentration, correlation, worst drop and a stated shock |
| Challenge to the findings | Strongest opposing case written out, key figures recomputed, a search for evidence against each main point |

## Funds, foreign stocks and thin data
- **Funds:** use holdings overlap, fees, tracking and concentration instead of company earnings. Do not force a P/E scenario.
- **Foreign stocks:** state exchange, currency and ADR ratio before comparing prices.
- **Loss-making or very uneven companies:** use `analytics.py path` with a year-by-year range, or say no range is defensible.
- **Short history:** say which measures are unavailable.

## Lay out the result
Write one JSON file and run `python3 scripts/report.py build study.json`. It lists stocks alphabetically and refuses ranks, statuses, entries, targets and position sizes.
```
{"asof": "2030-01-02 16:00 ET",
 "items": [{"ticker": "EXAMPLE-A", "price": 100, "evidence": "mixed", "filing": "10-Q for period, filed date",
   "scenarios": {"1": [70, 105, 130]}, "assumptions": "sales growth of 2%, 8% and 12%",
   "for": ["..."], "against": ["..."], "watch": ["..."], "event": "Jan 30 earnings", "gaps": ["..."]}],
 "coverage": {"Prices": {"done": "yes", "note": "source and time"}}}
```
`evidence` is strong, mixed or thin and describes the research, not the stock. Lead the written answer with the most important finding about the portfolio, then the table, then both sides for each stock, then gaps.
