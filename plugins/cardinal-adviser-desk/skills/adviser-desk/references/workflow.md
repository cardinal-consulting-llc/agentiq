# Ten-stage workflow
## Orchestrator, before stage 1
Fix the as-of session, exchange, currency, horizon, benchmark, universe and cash yield. Confirm which tickers are holdings. List the tools actually available (quotes, history, filings, news, options, code) and which stage each one serves. Large universes: screen on stages 1, 5 and 6 first, then run every stage on the finalists; disclose the screen and what it dropped. Gather independent items together, but finish the research areas before drawing conclusions.

| Research area | Feeds stages | Collect |
|---|---|---|
| Data | 1, 5, 7 | Prices, daily and weekly bars with volume, filings, corporate actions |
| News | 2, 3 | Dated event ledger, catalysts, sentiment evidence |
| Macro | 3, 4 | Growth, inflation, policy rates, yields, liquidity |
| Institutional | 7 | Options, off-exchange volume, fund flows, insider filings, 13F with its lag |
| Business | 5, 6 | Earnings, guidance, moat, competitors, customer concentration |
| Sector | 2, 4, 6 | Rotation, cycle position, supply chain |

## Stage outputs and gates
Status is RUN, PARTIAL or NOT RUN. RUN needs everything in the minimum column. An unavailable source is a gap, never neutral evidence.

| # | Minimum for RUN | If the gate fails |
|---|---|---|
| 1 | Same-session quote per ticker, separating the close from after-hours; at least 250 daily bars or stated equivalent; benchmark over the same dates | No Buy-ready |
| 2 | 24-hour, 7-day and 30-day scans for each finalist, one competitor scan per industry, sector and macro scan | No Buy-ready |
| 3 | Next earnings date or "unconfirmed", economic releases and options expirations for 10 trading days, one catalyst traced to second order | No Buy-ready |
| 4 | At least one dated indicator each for liquidity, breadth, credit and cross-asset; named regime, competing regime, confidence; three past cycles compared (`verification.md`) | Status capped by engine if NOT RUN |
| 5 | Latest 10-K or 10-Q read for every finalist, plus the latest release (`verification.md`): earnings quality, cash conversion, guidance change, debt, dilution, concentration, main structural risk | Quality unranked |
| 6 | Bear, base, bull with drivers at 1, 3 and 5 years; reverse check of what the price implies | Return unranked |
| 7 | Daily and weekly trend, volume, support, invalidation, any trigger with its test result; institutional evidence or an explicit "unavailable" (which makes the stage PARTIAL) | No Buy-ready without invalidation |
| 8 | Weights, concentration, correlation, stress loss, opportunity cost. Without weights: PARTIAL | State that sizing was not assessed |
| 9 | Seven critic questions, disconfirming search, recomputed key figures, before-and-after ranks | No Buy-ready |
| 10 | Engine output, three separate ranks, blockers listed | Do not publish a ranking |

Three- and five-year figures are scenarios with wide error. For turnarounds and uneven earnings use section 5 of `verification.md`. Abstain only when no range is defensible, and say why.

## Critic and data verification
Recompute every figure that affects a rank. Check splits, units, currency, earnings basis and stale quotes. Then challenge the top three and bottom three ideas. If a separate reviewer is available and the user has agreed, give it the evidence without the ranks; otherwise call it self-review. Follow section 4 of `verification.md`. If the critic changes an input, rerun stages 6 to 10 as needed and show what moved.

## Decision engine
Write one JSON file, then run `python3 scripts/decision_engine.py run.json` (add `--brief` for anything short of a full study). Quality is a 1–5 judgment with a written reason. Leave unknown values out; never fill them to clear a gate.
```
{"asof": "2030-01-02 16:00 ET", "benchmark": "INDEX", "cash_yield": 0.04, "rank_years": 1, "review": "independent",
 "stages": {"1": {"status": "RUN", "note": "source and time"}, "4": {"status": "PARTIAL", "note": "no credit data"}},
 "candidates": [{"ticker": "EXAMPLE-A", "held": false, "price": 100, "quality": 4, "quality_reason": "...",
   "evidence": "high", "critic": "pass", "event_risk": "", "filing": "10-Q for period, filed date, sections read",
   "scenarios": {"1": [80, 118, 140], "3": [85, 145, 190], "5": [90, 175, 250]},
   "entry": [96, 102], "trigger": "close above 98", "trigger_met": true, "trigger_basis": "untested", "invalidation": 91, "target": 125}]}
```
`critic` is pass, conditional or fail. `event_risk` names a binary event within 10 trading days, or is blank.

Rules, in order:
1. **Invalidated:** price is at or below the invalidation level.
2. **Avoid:** critic failed, or the base case does not beat cash for a stock not held. **Hold (review):** the same finding for a stock already held.
3. **Buy-ready (draft):** stages 1, 2, 3 and 9 are RUN; 4 to 8 are at least PARTIAL; evidence is medium or high; the latest 10-K or 10-Q was read; the review was independent; critic passed; quality is 3 or more; no binary event; price inside an entry range that ends below the target; invalidation at least 3% away; any trigger whose signal test was supported is met; reward to risk is at least 2 at both the current price and the top of the range.
4. **Hold** for a stock already held, otherwise **Wait**, with every blocker listed.

Set the entry range from valuation and risk, not from a moving average: the engine prints the highest price that still gives 2:1. An unsupported chart trigger is shown as context and never blocks or grants a status. Write a specific `quality_reason` that another person could audit. A self-review marks stage 9 PARTIAL.

The 2:1 minimum is a screening convention, not proof of an edge. Buy-ready is a research status, not an instruction to trade; it ignores the user's finances unless they supplied them. Do not relax a rule to produce a buy. Zero Buy-ready names is a valid result. All statuses are drafts until signed off as described in `SKILL.md`.

Ranks are independent: quality uses the 1–5 score; return uses (annualized base return minus cash) divided by bear-case loss, at `rank_years`; readiness is the status. Missing inputs mean unranked.

## Tracking
After publishing, offer to log forecasts and score any earlier ones. Attribute each miss to valuation, timing, macro, catalyst, data or other. Change a method only on repeated evidence, not one outcome.
