# What the dated journeys show

On 14 December 2026 we checked all 70 unanswered Blekingetrafiken city questions against the [operator’s journey planner](https://www.blekingetrafiken.se/reseinformation/sok-resa/) and the archives. **45 boarding minutes remain listed and 25 change.** The seven airport discrepancies are part of the 47 Ronneby questions. Each original question counts once.

| Comparison on line 1 | Same boarding minute | Changed minute | Total |
| --- | ---: | ---: | ---: |
| [Airport branch with blank print cells](AIRPORT.md) | 7 | 0 | 7 |
| Other Ronneby questions | 22 | 18 | 40 |
| [Karlshamn, through Stora vägen](SPLIT.md) | 16 | 7 | 23 |
| Total | 45 | 25 | 70 |

## Two cases worth checking by hand

**X126 · Kallinge torg → Fanjunkarevägen.** On 12 and 26 December the planner lists the same 12:44 departure from B. It shows arrival at A at 12:46 on the first date and C at 12:45 on the second. The airport-bound bus still serves the stop according to those results. A blank cell in the holiday grid would have suggested a missing departure. The arrival time is approximate. Other cases in this group include platform differences and changes in the number of boarding positions.

**X262 · Asarum Storgatan → Svängsta centrum.** On 19 December the 09:49 runs through Stora vägen at 09:59 and reaches the destination at 10:03. On 26 December, the 09:19 and 10:19 surround the missing 09:49. The later bus passes Stora vägen at 10:29 and arrives at 10:33. The planner displays zero changes. All 39 distinct services across the two dates have a single advertised leg even though the archive divides the journey. This does not establish a general rule for joining trips at a shared stop.

[Read all 70 comparisons](decisions.json) or start the [guided demo](../../PROPOSAL.md) and open **Review the evidence**. A later departure is shown for comparison only. The audit checks both dates and permitted travel between the stops. A short list of search results alone cannot prove a departure is missing. These sources may share upstream data. None measures punctuality or establishes whether a vehicle ran.

## How this affects the checker

- The [first test](README.md) remains **211 answers out of 430**. The [archive-name experiment](ASSISTED.md) and this follow-up use questions already examined. Neither counts as a new independent test. The seven disagreements with print remain visible in the original files.
- [Boarding restrictions](../../src/holidayConstraints.ts) apply even when a user supplies an archive name directly. The relevant dates, operator, line and stops restrict their scope. The 47 approximate-stop and 149 regional questions stay out of automatic advice. See the [subsequent line 561 clarification](REGIONAL.md) and [scheduled-minute retest](TIMETABLE.md) for what can be checked separately.
- [Dated planner evidence](../../src/plannerVeto.ts) can block a contradictory warning on the exact directed stop pair, date and minute. It cannot confirm a trip. This also covers the [earlier line 2 review](../resolve35/PLANNER.md), including the 21:07 Hanöhus discrepancy. The source checks distinguish 89 unique listings from repeated search results.
- The 23 split questions remain held in automatic use. A reliable rule requires an explicit connection between the records and a separate test on unseen journeys. No additional rider alerts were enabled.

## Reproduce the checks offline

Run from the repository root after installing the dependencies in the [setup guide](../../README.md#try-it-locally).

```sh
npm run holiday26
node --experimental-strip-types validation/holiday26/audit.mjs
python -X utf8 -m unittest validation.holiday26.airport_test validation.holiday26.split_test validation.holiday26.decisions_test validation.resolve35.planner_test
node --experimental-strip-types --test tests/holidayConstraints.test.mjs tests/plannerVeto.test.mjs
```

[Checksums](frozen/sha256.json) lock the original checker. The [review builder](decisions.py) joins the recorded evidence to the exact original questions. See [Ronneby](AIRPORT.md), [Karlshamn](SPLIT.md) and [line 2](../resolve35/PLANNER.md) for separate source checks, optional online searches and the limits of each result. A dated result can change or expire. Preserve the original before recording a new observation.
