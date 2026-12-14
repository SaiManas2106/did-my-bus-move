# Which scheduled minutes can we compare after review?

**421 of 430 questions answered (97.91%) in a retest.** The checker identified 238 changed minutes and 183 retained minutes. All agreed with the original printed key. Nine conflicts stayed open. Reusing these questions after examining their answers means that this result cannot measure performance on new routes.

| Corridor | First answers | Retest answers | Changed | Retained | Disputed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ronneby 1 | 93 / 140 | 133 / 140 | 53 | 80 | 7 |
| Karlshamn 1 | 118 / 141 | 141 / 141 | 42 | 99 | 0 |
| Skånetrafiken 561 | 0 / 149 | 147 / 149 | 143 | 4 | 2 |
| All | 211 / 430 | 421 / 430 | 238 | 183 | 9 |

The retest answers one question. Does the archived timetable still list a journey between the two selected stops at the original boarding minute? It does not identify a replacement vehicle, confirm boarding at a particular platform or enable alerts for saved journeys.

The [subsequent checks](../remaining/README.md) add planner evidence on seven arrival bays and explain a misleading line 561 departure in the opposite direction. All nine remain held.

## How to inspect it

Open **Historical accuracy → Christmas service**. Search for a case and select **Replay this question**. The first result stays visible. The follow-up appears separately after the browser verifies the comparison file, reruns the original question and checks the new evidence. The two download buttons give the [first results](result.json) and the [timetable retest](timetable.json). In the [guided demo](../../PROPOSAL.md) select **Review the evidence → Line 561** to browse the regional observations.

- **X282** has a long gap. The comparison scans the full service day. It does not suggest the next bus to catch.
- **X344 and X395** both depart from Axeltorp at 14:13. Direction and stop order identify two different trips.
- **X356 and X380** keep their boarding minute while arriving three and four minutes later respectively.
- **X372 and X397** concern one short service to Näsum. The planner did not corroborate the earlier journey despite the printed and archived records. A missing search result cannot prove cancellation.
- **X126** still appears in the dated planner, with a different arrival bay. The printed cell is blank. The retest cannot confirm the boarding minute against both sources.
- **X262** is advertised as a direct journey split into two records. Both directions stop at Asarum. The first pass through Svängsta is essential.

## What the software checks

1. [The browser reader](../../src/reviewedSchedule.ts) checks the entire response against [reviewed digests](../readiness/public.sha256.json) before examining a single call. An uploaded report, modified file or wrong corridor cannot supply a result. The original 211 decisions are replayed unchanged.
2. On [line 561](REGIONAL.md) the two source codes describe scheduled service with different stopping instructions. [Trafiklab’s FAQ](https://www.trafiklab.se/docs/using-trafiklab-data/frequently-asked-questions/) explains signalling on a bus. The regional data contain no applicable booking rules for the reviewed calls. The checker uses the exact operator, dates, directed pairs and stop IDs. It separates simultaneous opposite directions and holds short turns at Näsum.
3. For [Ronneby](AIRPORT.md) the regional times remain approximate. Seven exact-minute matches to an airport branch conflict with the printed reading. Those remain disputed even when the planner lists the call.
4. For [Karlshamn](SPLIT.md) the [unlabelled zero-transfer times](directCalls.json) are checked against all 46 dated searches. There are 39 distinct services. A middle stop and matching clock alone cannot establish continuity. The reader needs each complete ordered outward section, one incoming and one outgoing trip, the exact junction and arrival times and the return to Asarum after the destination.
5. [The scoring program](timetable.mjs) records the predictions before checking them against the printed reference. The [automated tests](../../tests/reviewedSchedule.test.mjs) check every newly examined question and challenge archive integrity, stop identity, times, direction and authority. The follow-up cannot change the user-facing decision from the original boarding engine.

Run `npm run holiday26` and `node --experimental-strip-types --test tests/reviewedSchedule.test.mjs` after [setup](../../README.md#try-it-locally). The first score, the later [city review](REVIEW.md) and this retest overlap. Keep their denominators separate.
