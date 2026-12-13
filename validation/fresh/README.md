# First boarding test on lines 173, 255 and 256

**The checker found 12 of 26 changed departures and correctly stayed quiet on 21 of 33 unchanged departures.** Twenty-six questions went unanswered. Twenty-five involve the same stop name, and the remaining one concerns a one-minute discrepancy. The test exposed a coverage gap on line 173.

Open **Historical accuracy** and select the study for lines 173, 255 and 256. Try **P08** for a detected change from Fridlevstad, **P01** for an unresolved name, **P19** for a one-minute discrepancy and **Q25** for an unchanged minute. The [full results](result.json) preserve every question.

**Separate [Tving retest](STOPS.md).** Checking the nine ordered calls on line 173 raised coverage from 12 to 24 of 26 changed departures and from 21 to 33 of 33 controls. P19 and P25 remain open. The table below preserves the first test. The [retest](retest.json) uses the same departures after the first results were known.

| Travel dates in 2026 | Line | Changes found | Correctly quiet | No answer | False warning | Wrongly quiet |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 31 July → 20 November | 173 | 12 / 26 | — | 14 | — | 0 |
| 20 November → 4 December | 173 | — | 12 / 24 | 12 | 0 | — |
| 20 November → 4 December | 255 | — | 4 / 4 | 0 | 0 | — |
| 20 November → 4 December | 256 | — | 5 / 5 | 0 | 0 | — |

A dash means no relevant printed departures in that category. The first comparison tests changed minutes only. The control checks the same regular timetable against two archives. One bus can contribute two questions. The two comparisons share the November timetable. These results cannot establish network-wide accuracy or what actually ran.

## What the archive shows

- **P01 and 24 further questions.** The [July grid, page 1](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_173_260729_260801.pdf#page=1) and [regular grid, page 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_173_260810_270613.pdf#page=1) use Bygatan Tving. All three archive samples have a candidate named Tving Bygatan (`740024914`) and a different stop called Tving (`740011676`). On some journeys the two stops have the same scheduled minute. A name resemblance or matching time alone is insufficient to combine records.
- **P19.** The [Friday grid, page 4](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_173_260729_260801.pdf#page=4) shows 17:38 from Rödeby centrum towards Fridlevstad. Archived trip `22587173010013` leaves at 17:37. The same record reaches Fridlevstad at 17:44 while the printed column gives 17:45. No time tolerance has been introduced.
- **P08.** The 06:02 minute from Fridlevstad towards Rödeby disappears. The regular grid lists 05:56 and 06:58. The first-departure diagnostic starts at the old minute, so it reports 06:58. Neither alternative establishes continuity of a vehicle.

These are post-scoring observations. The review shows candidate names and direct trips within ten minutes of an unmatched time. It does not substitute either. The first-departure diagnostic excludes four later timetable entries without an eligible departure from its denominator. All four still count in the boarding test.

## How to reproduce it

1. The [plan](PLAN.md) was fixed at `869e81a`. The [operator readings](printed.json) and [exclusions](READINGS.md) were committed at `e406bc4`. All eight PDF links and checksums are in the readings. Neither the operator nor the festival was new to the project. Each of these three lines was new to the scored boarding study.
2. The checker received only the operator, line, ordered stop pair, original minute and travel dates. The [59 raw answers](first.json) were frozen at `b99aed0` before scoring. The replay uses the `pre-north` policy to preserve the published [3a10ba4 baseline](https://github.com/SaiManas2106/did-my-bus-move/commit/3a10ba4a907300fda7f86225efa08ade07091041). The subsequent rules for 120 and 172 produced the same answers here.
3. From the project root run `python -X utf8 -m validation.fresh --check` and `python -X utf8 -m unittest validation.fresh.test_study` offline. The replay verifies the inputs, recomputes predictions, scores the printed minutes and checks the full saved result. Add `--reports public/comparisons` to the first command to generate the two comparison files used by the app.
4. To reproduce the samples from the [CC0 national archive](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/), place the three original ZIPs under `local-notes/history`. Run `python -X utf8 -m validation.fresh.rebuild local-notes/history`. The [original digests](../north/rebuild.py) are shared with the 120 and 172 study. The builder checks the original files and rebuilds all samples in a temporary directory. July contains line 173 only. Both other samples contain all three lines.

| National source | Local sample | Sample SHA-256 |
| --- | --- | --- |
| [30 July](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260730.zip) | [173](fixtures/blekinge-20260730.zip) | `eaf5e4f801009b8323a0a493e6c721d59f858c6880f673b0dc3a56bb044808c1` |
| [19 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261119.zip) | [173, 255, 256](fixtures/blekinge-20261119.zip) | `ed8c5aaa95fb728780a974b994e7e8229f49bfb8462200f5e3de8029e82b84f2` |
| [3 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip) | [173, 255, 256](fixtures/blekinge-20261203.zip) | `f38bb5697f1ed9a53a3497209d8343d8d34f12ea4ca6956238ffe3b3ce89d6d2` |
