# Cardinal Stock Scorecard
Do AI stock skills pick good stocks? This plugin helps you find out. It locks each skill's calls before anyone knows the outcome, then grades every skill by the same fixed rules.

It is a referee. It picks no stocks and gives no investment advice.

## Install
In Claude Code:
```
/plugin install cardinal-stock-scorecard --marketplace cardinal-consulting-llc/agentiq
```

## Try it
1. "Set up a scorecard to compare these two stock skills on the Magnificent Seven."
2. "Lock this month's calls. Here is my log."
3. "The 1-month check is due. Grade the calls."

## How it works
1. **Open a season.** Choose the stocks, the benchmark, the checkpoints and how each skill's words are graded. These lock once the season opens.
2. **Lock a round.** Every skill gives a call on every stock from the same starting prices. Late calls, skipped stocks and unknown words are refused.
3. **Grade.** Each stock's return, dividends included, is compared with the index or with the group. Every skill is also compared with buying the whole list and with picking at random.

A skill gets a verdict only after 30 finished calls over at least three separate periods. Until then the report says TOO EARLY. The full method is in `skills/stock-skill-scorecard/references/method.md`.

## What it runs, reads and sends
- Runs the Python scripts in the skill's `scripts` folder. They use no other packages and make no network calls.
- Reads only the files you give it. It includes no market data and no stock skills.
- Claude may use the search and data tools in your session to look up closing prices. Ticker symbols appear in those searches.
- Sends nothing to Cardinal Consulting. There is no server, account or usage tracking.
- Keeps results in a log file that you hold. Save it after every round, because it does not carry over between chats.

Use a price source you have the right to use.

## Limits
- This is an early version. Its scripts are tested on made-up data; no real season has finished yet.
- The log shows careless edits, but its owner could rebuild the whole file. Post each round's seal somewhere public and dated.
- An AHEAD verdict can still be luck. In simulations, skills with no ability earned it about 1% to 4% of the time over six rounds.
- Short lists take a long time to judge. With seven stocks, a skill that was right 70% of the time was confirmed about one time in five after 12 rounds.
- Trading costs and taxes are not counted. Past results do not predict future ones.

## Conflict of interest
Cardinal Consulting LLC also makes stock research plugins, which may be graded with this tool. The rules are the same for every skill, and every report prints each contestant's conflicts.

## Test it
From the `skills/stock-skill-scorecard` folder:
```
python3 scripts/selftest.py
```

## Support, privacy and license
Support: cardinalcapitaladmin@gmail.com. Privacy: see `PRIVACY.md`. License: Apache 2.0, see `LICENSE`.
