# Reading a repeated terminal on line 9

**The current checker can verify all 22 previously unanswered line 9 departures.** The [first run](README.md) still records 22 holds. We developed this rule after seeing those results, so the new checks measure regression coverage on known examples. They provide no independent estimate of accuracy on a new line or date.

## Why Bergåsa appears twice

The [operator’s line 9 grid, page 1](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_9_260810_270613.pdf#page=1) shows one circuit per column. The [19 November](fixtures/blekinge-20261119.zip) and [3 December](fixtures/blekinge-20261203.zip) archives give the same five calls on Friday 20 November and Friday 4 December 2026. These are the first column’s scheduled calls.

| Call | Stop | Source ID | Time | Regular boarding | Regular alighting |
| --- | --- | --- | --- | --- | --- |
| 1 | Bergåsa station | 740001537 | 06:20 | Yes | No |
| 2 | Kyrkogården | 740031831 | 06:20 | Yes | Yes |
| 3 | Sjukhuset huvudentrén | 740024365 | 06:23 | Yes | Yes |
| 4 | Hälsovägen | 740031832 | 06:23 | Yes | Yes |
| 5 | Bergåsa station | 740001537 | 06:25 | No | Yes |

For L207, board at call 1 and leave at call 3. For L218, board at call 3 and leave at call 5. At 06:25 a separate record starts the next circuit at Bergåsa. Only its first call permits regular boarding. This happens at 127 boundaries between the 128 circuits on each date. Each answer uses a single record on each date. The checker makes no assumption that a passenger can stay on board across the boundary.

## When the checker can confirm a departure

1. The [boarding checker](../../src/boarding.ts) verifies the operator, line, date pair and stop identities in both complete timetables. Only the current policy can reconsider a repeated stop on both dates.
2. The [call check](../../src/loopBoarding.ts) requires one simple circuit. The first and last calls share a stop ID and normalized name. Every other ID and normalized name is unique. Exactly one requested endpoint is the terminal.
3. The first call permits only regular boarding, the last permits only regular alighting and intermediate calls permit both. All calls need exact, ordered arrival and departure times on whole minutes. There is no terminal dwell. The requested arrival must be later than the boarding time, even where adjacent stops share a displayed minute.
4. The [pair check](../../src/pairedLoop.ts) requires the same direction, headsign, ordered stop IDs and names on every circuit. Each trip must have one unchanged counterpart with the same calls, clocks and access. Trip IDs may change between editions. A competing departure, a short turn, a review case, an explicit through link or an unmatched row prevents this confirmation.
5. The checker requires exactly one eligible ride at the requested time in each file. A successful answer includes the two trip IDs, the boarding and alighting positions, call count and arrival time. Positions in the exported evidence start at zero. This rule can only confirm a retained boarding. It never issues a warning, suggests nearby times or establishes that a bus actually ran.

## Reproduce the result offline

From the repository root, run `node --experimental-strip-types --test tests/loopBoarding.test.mjs`. The [test](../../tests/loopBoarding.test.mjs) uses Python to regenerate the line 9 comparison in memory, checks both archive digests and reads the [printed times](printed.json). It verifies both legs for all 128 columns, including the 11 columns in the [original sample](READINGS.md). Those 256 checks share the same two dates and route. The original 22 questions are a subset. Separate synthetic tests exercise ambiguous trips and missing or contradictory evidence.
