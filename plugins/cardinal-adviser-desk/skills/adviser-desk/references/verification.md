# Proof, filings, cycles and independent review
These rules turn five common gaps into required work. If one cannot be done, say so in the stage table; do not reword it as done.

## 1. Proof before confidence
- Start or update the user's forecast log after every comprehensive run they have asked to track (`forecasting.md`). Record a probability, end date, entry price and bear/base/bull for each modeled holding. Log forecasts as they stand after review, never after seeing outcomes.
- Run `scripts/signal_test.py` on real adjusted daily closes before relying on a chart rule. Verify the data first: date order, count, duplicates, large jumps against known events, and a match with a second source on sampled dates.
- Describe results in plain words: "supported", "not supported" or "too little data". A chart trigger that is not supported may still be used to control risk, labeled as an untested convention.
- Until at least 30 forecasts have resolved, call rankings organized judgment.

### Dated test result
December 21, 2026: 15 price rules at 5, 20 and 60 trading days (45 tests) on 18 large US stocks and one gold fund, January 2022 to December 2026. **None was supported:** 31 not supported, 14 with too few events. The closest pattern was RSI below 30 held for 60 days: +7.5% excess in the first period (48 events) and +8.3% in the held-out period (30 events), adjusted p 0.82, so it could easily be chance. An earlier run of 5 rules on 11 of these stocks also supported none.
Limits: the stocks were chosen in hindsight, many move together, and the held-out period is about 15 months. Retest on the user's own holdings when data allow.

### Script checks
`python3 scripts/selftest.py` compares the calculations with separately written formulas and hand-worked answers, checks that random prices rarely produce a false SUPPORTED, and checks that a planted effect is found. `python3 scripts/selftest.py 40` runs a longer false-alarm check. It proves the arithmetic, not that any signal or forecast works.

## 2. Full filings
- For every finalist read the latest 10-K and any later 10-Q (or 20-F and 6-K) from the regulator's site. Page through long filings to the end of the notes, MD&A, risk factors and legal sections; a first page is not the filing. Record form, period, filing date and which sections were read.
- Extract: customer concentration (revenue and receivables), purchase and capital commitments, guarantees and other off-balance-sheet exposure, investments in customers, inventory and write-downs, receivables versus sales, debt and convertibles, stock compensation versus operating cash flow, share issuance, segment losses, legal and regulatory matters, risk-factor changes.
- Compare commitments and guarantees with annual operating cash flow. Flag growth funded by the company's own investments, credit support or commitments to customers.
- Put the reference in the engine's `filing` field. Without it a stock cannot be Buy-ready. If the user has many holdings, read the riskiest and highest-ranked first and list which filings remain.

## 3. Market cycle comparison
Compare the current episode with at least one severe case, one quick recovery and one middle case. Use the same index and closing prices for each. Report depth, months down, months to recover, trigger, rate direction, and what is different now. Never average a handful of cases into a forecast.

| Semiconductor index episode | Drawdown | Months down | Months to recover | Main triggers |
|---|---|---|---|---|
| March 2000 to October 2002 | about -84% | 31 | about 181 | Internet and telecom spending collapse |
| March to December 2018 | about -26% | 9 | 3 | Tariffs, memory downturn |
| December 2021 to October 2022 | about -46% | 10 | 14 | Rate increases, inventory glut |
| July 2024 to April 2025 | about -40% | 9 | 5 | Carry-trade unwind, tariffs |

Approximate values from a secondary source (simianx.ai, read December 21, 2026); recheck before quoting. Useful questions: Is spending funded by cash flow or by debt, share sales and vendor support? Are orders firm? Are rates rising or falling? Is inventory building? Were prior profits real?

## 4. Independent review
- Offer an independent review on every comprehensive run, and run it when the user agrees or has a standing request. Use a separate agent or person. Give a neutral evidence pack without ranks, scenarios or opinions; have it score quality and scenarios blind; only then show it the analysis to check arithmetic, consistency and severity.
- Resolve each material disagreement in writing: accept, reject with a reason, or widen the range. Publish what changed. Never average views just to look balanced.
- Set the engine's `review` to `independent` only if this happened. A second model of the same kind shares blind spots, so do not call it external validation. Without it, use `self`; no stock can be Buy-ready.

## 5. Companies without steady earnings
Do not leave a holding unmodeled if a defensible range exists. For turnarounds, heavy-investment or loss-making companies use a year-by-year earnings path and exit multiples: `python3 scripts/analytics.py path --price 50 --eps1=0.8,1.5,2.0 --eps3=1.0,2.4,3.8 --eps5=1.2,3.2,5.5 --multiple1=20,30,35 --multiple3=15,24,28 --multiple5=14,20,24 --floor 22`. The floor is a tangible value such as net cash or a stated fraction of book value; it applies to the bear case only and must be justified. Check the path against guidance, consensus, segment losses, dilution and commitments. Label evidence medium or low. Abstain only when even the range would be arbitrary, and say what evidence would change that.

## Consistency checks before review
- Bear earnings for a cyclical company should test at or below trailing earnings, not only slower growth. Compare the bear case with the worst fall of the past year and the last cycle.
- Similar companies need similar multiples, or a written reason for the gap.
- The entry range must sit below the base target.
- Commitments, guarantees, investigations and negative free cash flow must be reflected in the quality score or explained.
- State whether trailing and forward earnings use the same accounting basis.
