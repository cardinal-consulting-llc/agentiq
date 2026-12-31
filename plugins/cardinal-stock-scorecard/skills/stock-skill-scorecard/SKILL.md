---
name: stock-skill-scorecard
description: Grade AI stock-picking skills against each other and the index. Locks each skill's calls before the outcome, then scores them all by the same fixed rules at 1, 3, 6 and 12 months. Use when the user wants to test, compare, benchmark, audit or keep a track record of stock skills, stock plugins, AI stock picks or a stock analysis framework, asks whether a skill's picks beat the market, or says scorecard, season, round, lock the calls, or grade the calls. It does not pick stocks.
---

# Stock Skill Scorecard

Answers one question: did a stock skill's calls beat the index, and beat simply buying every stock on the list? It is a referee, so it never makes, improves or softens a call.

All records and scores come from `scripts/scorecard.py`. Do not work out a score by hand, because a referee whose sums cannot be rerun is not worth trusting. File formats are in `references/formats.md`; the reasons behind the scoring are in `references/method.md`.

Run `python3 scripts/selftest.py` once after installing or changing a script. If it fails, stop and say so.

## Which step is it?

- **Starting:** "set up a scorecard", "compare these skills" → Open a season.
- **Collecting calls:** "run this month's round" → Lock a round.
- **Checking results:** "how are they doing", "grade the calls" → Grade.
- **Not sure:** ask for the log file, then run `due`.

The log does not survive between chats. Ask for the latest `card.jsonl` at the start, and send the updated file back after every change. Never rebuild a lost log from memory.

## 1. Open a season

Settle these before any calls exist, because each one could otherwise be bent to favor a result:

- **Stocks:** 15 to 30 names chosen by a rule anyone could repeat, such as the five largest companies in each of four industries. A list of one person's favorites tests the list. Do not publish a private watchlist.
- **What they compete on:** beating the index (`"compete": "index"`) or picking the better stocks within the list (`"compete": "group"`). Use group for a short list of similar companies, where a good or bad year for the whole list would drown out the choosing. A short list also takes longer to judge: seven stocks need at least five separate rounds to reach 30 calls, more if a skill often says hold. In simulations with seven stocks, a skill that was right 70% of the time was confirmed only about one time in five after 12 rounds and two in three after 24. Say this before opening one.
- **Benchmark:** a fund that tracks the whole market, such as SPY.
- **Checkpoints:** 1, 3, 6 and 12 months. One month mostly tests the process.
- **Contestants:** each skill's name, version, and a table that turns its own words into LONG, AVOID, NEUTRAL or NONE. Read the skill's instructions to build the table, show it to the user, and get a yes. It is locked after that.
- **Conflicts:** who made or sells each skill. If the user made one, say so plainly. This is printed on every report.

`assets/season-example.json` is a template for a contest on the Magnificent Seven: replace the date and every contestant before using it.

Then run `open`. Add skills later with `enter`. A new version is a new contestant with its own id, so an update cannot inherit or bury an old record.

## 2. Lock a round

Run each round on the day the last one's first checkpoint falls due, or the next session. `due` prints the date. Choosing dates by feel lets market mood in, and starting even a few days early makes two rounds overlap, so one stops counting toward a verdict.

1. Get one closing price per stock and for the benchmark, for the same date, and note the source. Every skill starts from these prices.
2. Run each skill in its own fresh chat, with the same model, the same request and the same date. Skills that see each other's answers are no longer separate contestants. Suggested request: "Using this skill, give your call on each of these stocks as of DATE: LIST. Give a call for every stock."
3. Copy each skill's words exactly into the calls file. If a skill gives no call, record that with the word its table maps to NONE. Do not ask again until it says something clearer, and do not interpret a vague answer in its favor.
4. Run `call` for each skill. If a skill keeps a chained verdict log in the format shown in `references/formats.md`, `import` reads it directly.
5. Send the log back and give the user the seal. Suggest posting the seal somewhere public with a date, such as a GitHub commit. The chain shows careless edits, but only a public, dated seal shows that the owner did not rebuild the whole file.

The script refuses calls more than four days old, missing stocks, words not in the table, and prices that differ between skills. Fix the cause. Never change a date to get past it.

If a skill comes from someone else, read its files before running it, and do not run one that sends data out or places trades. Quote its calls, not its full report.

## 3. Grade

1. Run `due` to see which checkpoints are ready.
2. Look up the close on the due date, or the next session, for every stock and the benchmark, with dividends paid since the round. Adjust for splits. Check anything that moved more than 40% against a second source.
3. Run `prices`, then `score --md report.md`.
4. Give the result in this order: the verdict, the edge against buying everything, what the skill got wrong, then how much longer until the result means something.

Report every contestant and every finished checkpoint, including bad ones and overdue ones. Leaving out a loser turns a scorecard into an advert.

Say **TOO EARLY** in plain words when the script does: "the order in this table means nothing yet." Do not call the top row the winner, best or leading. It takes 30 finished calls and three rounds that do not overlap. With 10 or more stocks, that is at least nine months for a 3-month verdict and three years for a 12-month one. Shorter lists take longer.

When the script says **AHEAD**, say it can still be luck, especially if the buys were mostly in one industry. The more often results are checked, the more chances luck gets.

## Judging your own skill

If the user owns a contestant, it gets no special handling: same prices, same request, same deadline. If its result is poor, lead with that. Do not suggest changing the stocks, the table or the checkpoints of a season already open. Offer to enter an improved version instead.

## Limits to state

- This grades past calls. It is not investment advice, and the user should get legal advice before publishing calls or selling on the strength of them, since adviser and advertising rules may apply.
- Trading costs and taxes are not counted.
- AVOID is graded as "did worse than the index", which is not the same as a short sale.
- Stocks in one industry move together, so 30 calls are not 30 separate pieces of evidence.
- The same skill can answer differently on another day or model. Each round records one answer.
