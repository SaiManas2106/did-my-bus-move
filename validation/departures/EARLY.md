# Lines 2 and 4 after the New Year review

The [retest](retest.json) left 44 questions open across these two lines. A separate [schedule check](early.py) supports **35 changed minutes and one retained minute**. Eight questions still lack agreement. All 36 supported answers match the [original printed reference](READINGS.md). These observations reuse the same journeys after scoring. They add no automatic answers or passenger advice.

| Line and comparison | Questions | Changed | Same | Held |
| --- | ---: | ---: | ---: | ---: |
| 2, 17 to 31 December 2026 | 5 | 2 | 0 | 3 |
| 4, 18 December 2026 to 1 January 2027 | 39 | 33 | 1 | 5 |

## Evidence behind the 36 answers

**Amiralen.** Line 4 serves Karlskrona Amiralen on 15 journeys on 18 December. All 33 line 4 journeys on New Year's Day bypass it. This accounts for 24 changed minutes to or from the stop. One journey can contribute several questions. Other lines may still serve Amiralen.

**Direction and duplicates.** On line 2 at 06:13 on 17 December, two buses call at Sturkövägen. One has already left Jämjö Parkvägen. The other reaches it at 06:23. Only the latter establishes the original journey in D0934. For D1281 the bus at 06:23 at Amiralen on 31 December has already left Karlskrona centrum. The check rejects a reverse trip as evidence of a change if an onward record could continue at its terminal at the same time.

On line 4, D1484 has two earlier records with the same 07:30 boarding at Uranvägen and the same sequence through Bergåsa station. On 1 January the 07:30 goes the other way. For D1555 the two 16:44 journeys from Bergåsa station have different termini but identical calls through Uranvägen. The 16:44 still serves both stops on 1 January. This confirms the boarding minute only. The arrival changes from 16:53 to 16:52.

## Eight questions remain open

* **D0962, D0966 and D0968.** The line 2 [printed grid, page 3](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_2_260810_270613.pdf#page=3) gives 15:22, 16:03 and 16:23 from Sturkövägen to Jämjö Parkvägen on 17 December. Both national releases list 15:21, 16:02 and 16:22 instead. A one-minute difference does not prove which departure the passenger can catch.
* **D1426, D1429, D1438, D1452 and D1456.** On 18 December line 4 records from Uranvägen at 08:13, 09:13, 12:13, 16:53 and 18:13 end at Rödeby centrum. The [planner observations](READINGS.md#dated-review-of-line-changes) show a direct journey to Rödebyholm. At 16:53 there is also a longer record with the same starting minute. The discrepancy remains open even where one record reaches the selected destination.

## How to verify

The check authenticates [both national extracts](README.md#how-to-reproduce-the-evidence) before reading the complete line for each service date. It compares all calls, stop identities, direction, headsign, times, permissions and duplicate counts across the two releases. It requires the complete target timetable to match the controls in each edition.

| Line | Earlier journeys and calls | Target journeys and calls | Same-pattern controls |
| --- | --- | --- | --- |
| 2 | 306 journeys, 6,337 calls | 145 journeys, 3,417 calls | 19 December and 2 January |
| 4 | 116 journeys, 2,589 calls | 33 journeys, 809 calls | 20 and 27 December and 3 January |

The check uses the [verified station identities](LOCATIONS.md), requires exact regular access and timing on journeys touching the selected stops, and compares the entire ordered segment of duplicate journeys. It builds each question from earlier columns only. The [tests](early_test.py) compare the answers to the printed reference afterwards. Run `python -X utf8 -m unittest validation.departures.early_test` from the repository root.
