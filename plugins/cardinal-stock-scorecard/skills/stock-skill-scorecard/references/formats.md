# File formats

Dates are YYYY-MM-DD. The examples use made-up companies and numbers. Unknown fields are refused, so a typing slip cannot pass unnoticed.

## season.json, for `open`
```json
{
  "name": "Season 1",
  "opened": "2030-01-02",
  "benchmark": "SPY",
  "checkpoints": [1, 3, 6, 12],
  "tickers": ["AAA", "BBB", "CCC", "DDD", "EEE"],
  "chosen_by": "the largest company in each of five industries on the opening date",
  "skills": [
    {
      "id": "my-skill",
      "version": "1.0",
      "conflict": "made and sold by the owner of this scorecard",
      "scale": {"BUY": "LONG", "STARTER": "LONG", "WAIT": "NEUTRAL", "NO DATA": "NONE", "AVOID": "AVOID", "EXIT": "AVOID"}
    },
    {
      "id": "other-skill",
      "version": "commit 1a2b3c4",
      "source": "where it was installed from",
      "conflict": "none",
      "scale": {"STRONG BUY": "LONG", "BUY": "LONG", "HOLD": "NEUTRAL", "SELL": "AVOID", "NO CALL": "NONE"},
      "target_rule": {"long_at": 0.15, "avoid_at": 0.0}
    }
  ]
}
```
- `compete` is optional. `"index"`, the default, ranks skills on beating the market. `"group"` ranks them on picking the better stocks from the list, and suits a short list from one industry, such as the seven largest technology names.
- `opened` must be today. `target_rule` is optional and is for skills that give price targets.
- `skill.json`, for `enter`, is one entry from the `skills` list.

## calls.json, for `call`
```json
{
  "skill": "other-skill",
  "date": "2030-01-02",
  "bench": 700.0,
  "prices": {"AAA": 50.0, "BBB": 20.0, "CCC": 110.0, "DDD": 8.5, "EEE": 300.0},
  "calls": [
    {"ticker": "AAA", "raw": "Buy", "prob": 0.6},
    {"ticker": "BBB", "raw": "Hold"},
    {"ticker": "CCC", "target": 130.0},
    {"ticker": "DDD", "raw": "Sell"},
    {"ticker": "EEE", "raw": "No call"}
  ]
}
```
- Give `raw`, the skill's exact word, or `target`, its price target.
- `prob` is the chance that the stock beats the index. Use it only if the skill stated it.

## `import`
```
scorecard.py import decision-log.jsonl --log card.jsonl --skill my-skill --bench 700.0
```
Reads a log with one JSON object per line: `n`, `previous`, `asof`, `verdicts` (a list of `[ticker, word, close, stop]`, with the close as text) and `sha`. `sha` is the SHA-256 of the rest of the line as compact JSON with sorted keys and ASCII escapes, `previous` is the `sha` of the line before, and the first `previous` is 64 zeros. It takes its latest entry (or `--asof DATE`), and checks that no line was changed. The skill must have judged every stock in the season. Its prices become the round's prices, so import it first, then use the same prices for the others.

## prices.json, for `prices`
```json
{
  "round": "2030-01-02",
  "months": 3,
  "date": "2030-04-02",
  "source": "exchange closes from NAME, checked against NAME",
  "bench": {"close": 714.0, "paid": 1.9},
  "stocks": {
    "AAA": {"close": 55.0, "paid": 0.2},
    "BBB": {"close": 19.0},
    "CCC": {"close": 121.0},
    "DDD": {"close": 0, "why": "bankrupt, shares cancelled"},
    "EEE": {"close": 310.0}
  }
}
```
- `date` is the due date or the next session, at most five days later.
- `paid` is dividends per share since the round date.
- After a split, convert both figures back to the round's shares: after 2-for-1, double them.
- For a takeover, use the payout per share. A recorded checkpoint cannot be replaced, so check it first.
