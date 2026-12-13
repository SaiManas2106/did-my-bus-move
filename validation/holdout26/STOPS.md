# Three stop pairs in Sölvesborg

The [first run](result.json) left 47 questions open at the name check. The [current checker](../../src/stopIdentity.ts) now identifies all 47 on these three pairs, in both directions. This is a review of known questions. It leaves the original reading, predictions and scores intact. Identifying a stop does not establish a boarding time, a replacement journey or whether a bus ran.

| Line | Printed label | Archive label and ID | Verified counterpart | First-run questions |
| --- | --- | --- | --- | --- |
| 2 | Nogersunds hamn | Nogersund hamn `740001257` | Hanöhus `740032616` | H001–015, H050–065 |
| 3 | Norra Kämpaslätten | Norra Kämpaslätten Sölvesborg `740078425` | Furulundsgymnasiet `740032695` | H088–097 |
| 433 | Ljungaviken | Sölvesborg Ljungaviken `740059489` | Istaby `740010708` | H355–360 |

## What identifies each stop

- **2, 7 and 14 December 2026.** The [outward list, page 1](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613_Tillganglig.pdf#page=1) and [return list, page 14](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613_Tillganglig.pdf#page=14) place Rökerivägen, Bygdegården, Strandvallen, Skogshagen and Havsbadet between the harbour and Hanöhus. Each date has 306 line 2 trips across towns. Fifteen start at this harbour and 14 terminate there. Two more return trips continue to Hörvik. On both dates, trips `100432000060000001` and `100432000062000001` visit the harbour once, then revisit Rökerivägen, Bygdegården and Strandvallen in that order before Listershuvud, Markasträtet, Hörviks skola and Hörvik hamn. The [return grid, page 5](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf#page=5) shows the continuation. Its stop list omits the repeated calls, which come from the dated archives.
- **3, 17 and 24 December.** In the [outward list, page 1](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_3_260810_270613_Tillganglig.pdf#page=1), the gymnasium precedes Nicolaigatan, the travel centre, Cirkusplatsen, Skånevägen, Södra Kämpaslätten and the northern terminus. The [return list, page 5](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_3_260810_270613_Tillganglig.pdf#page=5) adds Bokelundskolan between Skånevägen and Cirkusplatsen and visits Hästtorget on each side of the travel centre. Five trips each way on the 17th and four each way on the 24th match these two distinct sequences. The [grid](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_3_260810_270613.pdf) was issued 10 December, after both extracts. Hjortakroken is listed beyond the reviewed segment in the PDF and absent from those archive trips.
- **433, 2 and 9 December.** The [outward list, page 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_433_260810_270613_Tillganglig.pdf#page=1) and [return list, page 4](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_433_260810_270613_Tillganglig.pdf#page=4) agree on Istaby, Hjärthalla, Mörby, Mörby Backe, Siretorp, Ljungaviken and Sölve, reversed for the return. Sölve is required even though it falls beyond the two timed stops. Both dates have three regular trips each way. The [grid, pages 1–2](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_433_260810_270613.pdf) marks reservation-only columns with C. Those columns are excluded.

The [operator readings](printed.json) pin the six PDF hashes. The [two extracts](fixtures/) preserve all Blekingetrafiken trips on each public line number, including other towns. The [source digests and rebuild procedure](README.md#reproduce-locally) identify the corresponding national archives.

## Geographic cross-check

I checked `stops.txt` in the complete [25 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261125.zip) and [9 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261209.zip) files. The six endpoint names each occur once in each file, with identical IDs and coordinates. None of the three abbreviated printed labels occurs literally. The rows below use straight-line haversine distances rounded to metres with a 6,371 km Earth radius. Coordinates are latitude then longitude.

| Candidate | Coordinates | Nearby or confusable record |
| --- | --- | --- |
| Nogersund hamn | 56.005380, 14.738158 | Nogersund Brygga `740080021` is only 91 m away. This pier is outside the six-line extracts. |
| Norra Kämpaslätten Sölvesborg | 56.061654, 14.563875 | Södra Kämpaslätten `740078426` is 512 m away and has its own adjacent call. |
| Sölvesborg Ljungaviken | 56.050015, 14.610360 | Siretorp and Sölve are 1,094 m and 1,175 m away. Mjällby Ljunga vsk `740026078` is 4,508 m away on another part of line 433. |

Distances serve only as a cross-check. The checker uses no proximity, spelling similarity, timetable minutes or row order to choose a stop. It normalizes user spelling for case, Unicode composition and whitespace. Each source must retain the exact approved names, IDs, travel direction, visits and stop order. A competing name or ID anywhere on the same operator and line, a duplicate trip ID, an unreviewed branch or a trip serving only one of these two endpoints blocks the reading. Each date needs a journey in the requested direction with exact calls and permitted boarding and alighting. Explicit archive names undergo the same checks for these pairs.

## Additional service dates

The [regression test](test_extended.py) excludes every date from the 388-question study. The archives have 68 other dates in common, from 5 December 2026 through 17 February 2027. On those dates each edition has 23,609 trip occurrences on the three public line numbers. All 2,604 occurrences serving either endpoint of a reviewed pair have the other endpoint, the expected ordered calls and permitted boarding and alighting. Line 433 has no trips on 25 of the dates. No direction is inferred from absence.

Four comparisons also exercise the production checker against the printed times.

| Dates | Service | Questions | Warnings | Unchanged |
| --- | --- | ---: | ---: | ---: |
| 8 → 15 December 2026 | Tuesday | 47 | 1 | 46 |
| 12 → 19 December 2026 | Saturday | 24 | 0 | 24 |
| 13 → 20 December 2026 | Sunday | 22 | 0 | 22 |
| 12 → 19 January 2027 | Tuesday | 47 | 0 | 47 |

Use the [line 2 grid](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf) pages 1–2 and 5 for weekdays, 3 and 6–7 for Saturday and 4 and 8 for Sunday. The first weekday departure changes on 14 December. The 23:28 Saturday boarding is outside the 05:00–22:59 window. For [line 3](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_3_260810_270613.pdf), use pages 1 and 3, including the separate Saturday and Sunday sections. For [433](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_433_260810_270613.pdf), use regular weekday columns only.

The 140 decisions agree with the grids. Ignoring dates leaves 73 distinct line, stop order and minute combinations, of which 26 were absent from the first study. The same corridors, editions and many trips recur. This is post-test regression evidence and contributes no new independent score. The PDFs may postdate travel dates. Future records describe planned service only.

Two negative controls substitute a competing ID in a single trip per date pair and line. One changes the earlier edition and one the later edition. All 280 queries in these altered reports stop at the identity check without a journey or alternative minute.

## Repeat the checks

```sh
node --experimental-strip-types --test tests/holdoutStops.test.mjs tests/sevenStops.test.mjs
python -X utf8 -m unittest validation.holdout26.test_archives validation.holdout26.test_extended
```

The [stop tests](../../tests/holdoutStops.test.mjs) strip every clock before resolution, check the six printed and canonical directions, then change one archive at a time. They cover nearby substitutes, competing labels, duplicate visits, branch changes, missing evidence, closed access and direction errors. The aliases stay limited to the named counterparts. Longer pairs to Mjällby centrum and Hjortakrokskolan are outside this review.
