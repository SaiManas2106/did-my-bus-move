# New stop pairs · Retest

**14 December update.** See the [subsequent planner review of the 35 holds](../resolve35/PLANNER.md). Its results leave the scores below unchanged.

**The revised checker answered 353 of 388 questions (90.98%).** All 353 decisions agreed with the printed timetables. The [first test](README.md) answered 299. The improvements used cases from that first test, so this retest measures progress on the same questions. The [Christmas evaluation](../holiday26/README.md) uses different journeys selected before scoring.

[English desktop](../../examples/Stop-pair-retest-en.png) · [Swedish phone](../../examples/Stop-pair-retest-sv.png) · [Open the local retest](http://127.0.0.1:5187/?view=accuracy&lang=en&study=holdout26&run=retest) · [Review the 35 open cases](http://127.0.0.1:5187/?view=accuracy&lang=en&study=holdout26&run=retest&review=1) · [All results](retest.json)

## Follow-up on all 35 cases

The [published journeys](../resolve35/church.md) match six calls across two records in each archive, including the holiday service. This supports the printed journey but leaves permission to stay aboard unconfirmed. H331's printed arrival is 19:04. The review documents the one-minute transcription error in the original key without rewriting the predictions or scores.

The [Monday investigation](../resolve35/monday.md) identified exact service additions on 3 and 7 September for the other three questions. No evidence established that they ran on the two December Mondays. All 35 remain unanswered. The local review offers a downloadable set of questions for the operator in either language.

## What changed

| Comparison | Line | Decisions / questions | Changes found / changed | Quiet / retained | Open |
| --- | --- | ---: | ---: | ---: | ---: |
| Mon 7 → 14 Dec · Sölvesborg | 2 | 62 / 65 | 2 / 2 | 60 / 63 | 3 |
| Thu 17 → 24 Dec · Sölvesborg | 1 | 17 / 17 | 17 / 17 | — | 0 |
| Same | 3 | 20 / 20 | 20 / 20 | — | 0 |
| Wed 16 Dec 2026 → 6 Jan 2027 · Karlshamn | 2 | 203 / 235 | 203 / 235 | — | 32 |
| Wed 2 → 9 Dec · control | 2 | 14 / 14 | — | 14 / 14 | 0 |
| Same | 433 | 12 / 12 | — | 12 / 12 | 0 |
| Same | 434 | 9 / 9 | — | 9 / 9 | 0 |
| Same | 681 | 16 / 16 | — | 16 / 16 | 0 |
| **Total** | | **353 / 388** | **242 / 274** | **111 / 114** | **35** |

The 95% coverage target requires 369 decisions. The checker is **16 short**. Of 274 changed minutes, 242 received warnings (88.32%) and 32 remained open. No changed minute received an incorrect quiet decision. Among 114 retained minutes, 111 received a quiet decision, three lacked evidence and **none triggered a false warning**. Both holiday groups contain only changed times. Neither group tests a holiday minute that stayed the same.

All 299 earlier decisions survived. Three checks explain the 54 new decisions, counting each case at its first obstacle.

- **47 stop names.** [The stop sequences](STOPS.md) identify three pairs on lines 2, 3 and 433 in both directions. Eleven warnings and 36 quiet decisions became possible. Four of the warnings also required the Christmas Eve check.
- **Six more holiday departures.** [The full Christmas Eve schedules](GAPS.md) establish the absence of ten original times, including the four above. The evidence shows all direct departures in the requested direction. A distant departure is never presented as a replacement.
- **One direction conflict.** At 07:35 two buses leave City Gross. The [ordered calls in H226](THROUGH.md) separate the hospital stops and show which bus serves Sjukhuset Länsmansvägen.

## What still needs evidence

**H306–H337** concern Asarum kyrka → Mörrum Stationsvägen. Two trip records meet at Mörrums kyrka. The regional data also show the same platform. The files do not establish that a passenger can stay aboard. The checker displays both trip IDs and the order of the calls, including the second visit to the church. A verified [stay-aboard link](../../engine/THROUGH.md) could establish the connection. A dated operator clarification would merit review.

**H031, H032 and H045** concern three [Monday departures](GAPS.md) printed at 21:07 and 21:17 from Hanöhus and 17:43 from Mjällby centrum. Neither archive contains those departures at the relevant stops. The comparison shows nearby scheduled trips for inspection. It cannot verify the original trip.

The separate first-departure diagnostic agrees with 695 of 764 printed times, up from 605. It counts both dates and excludes 12 later grids with no remaining printed option in scope. It cannot change a boarding decision.

## Safeguards and limits

The [replay](retest.py) verifies the [original checker](frozen), original predictions and first score before giving the same four reports and questions to the current checker. Both the printed readings and raw first predictions remain fixed. The [audit](regression.mjs) repeats every question after reversing the rows and compares evidence as well as decisions.

These additional tests are separate from the 388 questions.

- Restoring the original departure to a copy of each of the 242 warned schedules yields 242 quiet decisions. Adding one second instead yields 242 holds. When an exact time disappears but another second in the same displayed minute is present, the checker withholds the warning.
- [Other service dates](STOPS.md) give 140 matching decisions. Competing stop IDs in 280 altered comparisons block identification.
- [Simulated links](../../tests/holdoutThrough.test.mjs) on copies of all 48 relevant trip pairs allow the 32 through journeys to be checked. All 32 remain on hold if either date lacks the links. These simulated links never appear in the real reports.

Several questions can refer to one bus. The 388 questions come from 205 dated columns across eight corridors. The printed and digital sources can share errors. Some printed pages postdate the archive editions. The results describe scheduled service. They do not measure actual operations, passenger experience or future error rates.

## Reproduce

After [setup](../../README.md#try-it-locally), run from the project root.

```sh
npm run holdout26
python -X utf8 -m unittest validation.holdout26.test_study validation.holdout26.test_archives validation.holdout26.test_retest validation.holdout26.test_extended
node --experimental-strip-types --test tests/holdoutStops.test.mjs tests/holdoutThrough.test.mjs tests/holdoutGaps.test.mjs tests/savedJourneys.test.mjs
node --experimental-strip-types validation/holdout26/audit.mjs
node --experimental-strip-types validation/holdout26/regression.mjs
```

The [regional cross-check](THROUGH.md#sources-and-reproduction) uses an optional separately downloaded archive. The standard checks work offline with the public extracts and installed dependencies.
