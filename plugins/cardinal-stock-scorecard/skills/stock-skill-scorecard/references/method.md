# Why the scoring works this way

**The gap to the index, not the raw return.** In a rising market nearly every buy looks smart. Each stock's return, with dividends, has the benchmark's return for the same dates taken off.

**Four classes.** Skills use different words, so each word is mapped before the season opens.

| Class | Meaning | Counts as |
|---|---|---|
| LONG | expects it to beat the index | plus the gap |
| AVOID | expects it to do worse, or says sell | minus the gap |
| NEUTRAL | wait, hold, fairly valued | zero |
| NONE | no data, no call | zero |

**Edge per stock** averages over every stock, including the ones a skill passed on. Passing is allowed and costs nothing directly, but it earns nothing either, so a skill with one lucky buy out of 30 does not come top on that buy alone. The "Passed on" column shows what it missed.

**Buying everything** is the plain choice every skill has to beat. If the whole list did well, a skill that says buy to everything matches it and has shown no skill.

**Edge in group** takes off the list's own average return instead of the index's. Buying everything scores exactly zero, so only choosing between the stocks earns anything. When a season has `"compete": "group"`, skills are ranked and judged on this. It says nothing about whether the list itself was worth owning; the index columns do.

**The random test.** Keep the skill's own mix of buys and avoids, deal them to that round's stocks at random at least 5,000 times, and count how often chance does as well. The result is multiplied by the number of skills and checkpoints, since with many tries one will look good by luck.

The bar is 1%, not the usual 5%. In a simulation of 400 seasons with 20 stocks, six rounds and four contestants, where every skill was guessing, a 5% bar let 4% of random callers through when results were checked every round, and 9% of callers that simply liked certain industries. At 1% those fell to about 1% and 4%. So AHEAD is a reason to keep testing, not proof.

**Rounds that do not overlap.** Monthly rounds graded at 12 months share 11 months of the same market. They all appear in the table, but only rounds with separate periods count toward a verdict.

**What AHEAD does not mean.** The random test treats stocks in a round as separate. Industry groups are not, so a skill that liked one hot industry can look better than it is. Say which industries drove the result.

**Odds.** If a skill gives a chance of beating the index, record it as `prob`. The Brier score is the average squared miss: 0 is perfect, 0.25 is what always saying 50% scores. Never invent odds for a skill that gave none.

**Price targets.** A skill that gives only targets is graded by a rule set at the start, for example LONG at 15% or more above the price and AVOID at or below it.
