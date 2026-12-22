# Required capabilities and coverage matrix
Every full analysis attempts all ten and ends with a matrix: capability, status, evidence used, gap. Status is one of: RUN (minimum met), PARTIAL (state what is missing), NOT RUN (state why). Never mark RUN from intent, from an earlier conversation, or because a reference file describes the method. Show the matrix only for a full study. For anything smaller, leave it out and mention just the gaps that affect the answer.

| # | Capability | Method | Minimum for RUN |
|---|---|---|---|
| 1 | Standard technical analysis | market-structure.md | Dated price data plus trend versus 20/50/200-day averages, RSI, 52-week range, relative strength against a benchmark, confirmation and invalidation levels |
| 2 | News summarization | data-news.md | 24-hour, 7-day and 30-day scan; deduplicated dated event ledger; price reaction versus benchmark |
| 3 | Fundamental valuation | research.md | Forward and historical multiple on one earnings basis, cash-flow check, bear/base/bull with stated drivers |
| 4 | Multi-source evidence verification | data-news.md | Each decision-critical claim has a primary source or two independent ones. Syndicated copies count once. Conflicts shown, not averaged |
| 5 | Cross-sector catalyst propagation | Section A below | At least one material catalyst traced to second order, with mechanism and an observable check |
| 6 | Historical regime and cycle intelligence | regimes-cycles.md | Current regime with evidence and a competing regime; three past episodes including one severe case and one quick recovery (`verification.md`) |
| 7 | Adversarial thesis validation | Section B below | Bear case for each leading idea, a pre-stated disproof, and a recorded change or reason for no change |
| 8 | Portfolio opportunity-cost analysis | portfolio-evaluation.md | Each reviewed holding compared with cash, benchmark and one alternative over the same horizon |
| 9 | Historical forecast accuracy database | forecasting.md | User's log read and scored in this session. Without a log: NOT RUN, and offer to start one |
| 10 | Empirically validated signal effectiveness | forecasting.md | scripts/signal_test.py run in this session on actual history, with its verdict quoted. RUN means tested; only a SUPPORTED verdict means validated |

## A. Catalyst propagation
For each material catalyst build a table: event and date; first order (named in or directly bound by the event); second order (suppliers, customers, competitors, substitutes); third order (financing, power, labor, currency, rates); mechanism (volume, price, margin, multiple, cost of capital); direction; lag; confidence; observable check. Test at least one sector outside the origin and at least one possible beneficiary. Mark a link verified only with a filing, issuer statement or dated relationship; otherwise label it hypothesis. Confidence falls with each order. State what is already in the price using the move since the event versus the benchmark.

## B. Adversarial validation
Write the thesis in one falsifiable sentence before looking for counterevidence. Then: (1) state the strongest bear case as its holders would; (2) search specifically for disconfirming evidence; (3) reverse the valuation to find what growth and margin the price implies; (4) name the assumption that breaks the thesis if wrong, and flex it; (5) pre-commit the observation and date that would disprove it; (6) record rank or status before and after. Run the seven-question critic in decision.md last. If a separate reviewer tool is available and authorized, give it the evidence without the conclusion. Otherwise label the result self-review, never independent validation.
