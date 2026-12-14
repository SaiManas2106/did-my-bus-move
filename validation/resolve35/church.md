# What the operator advertises for the Mörrum journeys

**14 December update.** The [dated planner review](PLANNER.md) shows zero changes for the 32 weekday and 16 distinct holiday journeys. The data link between trip records remains unconfirmed.

**All 32 weekday questions have an advertised journey from Asarum kyrka to Mörrum Stationsvägen.** In each entry the operator gives a departure from Mörrums kyrka followed by an arrival at Stationsvägen. Both national archives match these times on two consecutive trip records. The sources checked do not explicitly say whether passengers can stay aboard across that boundary.

This review covers H306–H337 from the [stop pair retest](../holdout26/RETEST.md). The checker continues to withhold all 32 answers. The information here can help an operator locate the journeys and confirm the passenger instructions. It cannot change a boarding decision, create an alternative or trigger a warning.

## Six published times for each journey

The [accessible line 2 timetable](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613_Tillganglig.pdf#page=25) groups each of the six events under one departure from Karlshamn Resecentrum. The operator’s [grid](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613.pdf#page=5) also shows the stops on one line. The publication covers 10 August 2026 through 13 June 2027.

| Passenger call | 16 Dec 2026, H306 | 6 Jan 2027, first advertised option at or after 06:17 |
| --- | ---: | ---: |
| Karlshamn Resecentrum | 05:55 | 07:01 |
| City Gross | 06:04 | 07:09 |
| Sjukhuset Länsmansvägen | 06:10 | 07:14 |
| Asarum kyrka | 06:17 | 07:21 |
| Mörrums kyrka | 06:28 | 07:30 |
| Mörrum Stationsvägen | 06:33 | 07:35 |

- **16 December** uses the [weekday timetable, pages 25–36](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613_Tillganglig.pdf#page=25). Only journeys serving both passenger stops with a boarding between 05:00 and 22:59 count. H337 qualifies at 22:50 despite its 23:04 arrival.
- **6 January** uses [Sunday service, pages 42–45](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613_Tillganglig.pdf#page=42) under the [holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/). Sixteen distinct holiday journeys provide the first eligible published time for 31 of the weekday questions. H337 has no later departure in scope.

The [review](church.json) contains the page, date and trip IDs for each question. The earlier journey uses the 25 November edition and the holiday journey the 9 December edition. The [builder](church.py) also checks the other edition for each date. All 48 sets of six calls match in both files. These 96 comparisons describe the same 48 services and add no independent test cases. The agreement flag refers to the published times and corresponding archive calls only.

## One minute corrected in the review

For H331, the [original transcription](../holdout26/printed.json) records arrival at 19:03. The [operator grid, page 6](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613.pdf#page=6), [accessible timetable, page 34](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613_Tillganglig.pdf#page=34) and both archives agree on **19:04**. The Asarum boarding remains 18:50. Both values are recorded in the review. The [test](church_test.py) substitutes 19:04 in a copy and reconstructs all 388 original questions and labels. None changes. The first reading and both score files remain intact.

## What would settle the passenger question?

The [regional platform check](../holdout26/THROUGH.md) identified a common platform and a change of direction. The [GTFS specification](https://gtfs.org/documentation/schedule/reference/#linked-trips) distinguishes a stay-aboard link from a required transfer. The [engine](../../engine/THROUGH.md) accepts explicit, verified in-seat links only. It never uses this review to create one.

[Trafiklab’s regional NeTEx service](https://www.trafiklab.se/api/netex-datasets/netex-regional/) includes Blekinge and requires an API key. No NeTEx file was used here. The [Samtrafiken export example](https://samtrafiken.atlassian.net/wiki/spaces/SamtrafikenOpenData/pages/989233182/Samtrafiken%2BNeTEx%2Bexport) describes an allowed or prohibited interchange. A generic interchange does not establish a right to stay aboard. A dated instruction from the operator for the affected trips, or explicit in-seat links in dated source files, would warrant a new review.

## Reproduce the review

Run these commands after project setup. The standard checks use [the six published times and page per journey](church_times.txt) plus the pinned files in [the study](../holdout26/README.md).

```sh
python -X utf8 -m validation.resolve35.church --check
python -X utf8 -m unittest validation.resolve35.church_test
```

For direct re-extraction, save the original accessible PDF as `03Karlshamn-2-text.pdf` and the grid as `03Karlshamn-2-grid.pdf` under `local-notes/holdout26`. Use a Python environment with `pypdf` installed. This optional command verifies both PDF digests before extracting the 48 journey descriptions and the H331 grid column. It stops if the publications have changed.

```sh
python -X utf8 -m validation.resolve35.church --check --pdfs local-notes/holdout26
```
