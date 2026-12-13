# Independent boarding test across seven lines

**The checker answered 167 of 274 printed questions. It fell short of the 95% coverage target by 94 decisions.** All 167 decisions agreed with the operator grids. Of 90 changed departures, the checker warned about 60 and left 30 unresolved. Of 184 retained departures, it stayed quiet on 107 and left 77 unresolved. There were zero false warnings and zero incorrect quiet decisions.

**Follow-up.** The [separate retest](RETEST.md) answers 266 of the same 274 questions, with zero observed false warnings and eight unresolved. We developed its rules after seeing the results below. The first test remains unchanged.

The main coverage gap in the first test was stop identification. Seventy unanswered questions involve three printed names. Even resolving all 70 correctly would bring coverage only to 237 of 274. The remaining gaps involve repeated stops, gaps in nearby service and one disagreement about the original minute.

## First run

| Travel dates in 2026 | Line | Changes found | Correctly quiet | Held | Missing | Decisions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 11 → 18 Dec | 630 | 0 / 3 | 0 / 36 | 0 | 39 | 0 / 39 |
| 11 → 18 Dec | 682 | 2 / 2 | 17 / 18 | 0 | 1 | 19 / 20 |
| 12 → 26 Dec | 1 in Ronneby | 36 / 36 | 58 / 58 | 0 | 0 | 94 / 94 |
| 18 → 25 Dec | 500 | 22 / 36 | 4 / 4 | 14 | 0 | 26 / 40 |
| 18 → 25 Dec | 630 | 0 / 13 | — | 0 | 13 | 0 / 13 |
| 20 Nov → 4 Dec | 9 | — | 0 / 22 | 22 | 0 | 0 / 22 |
| 20 Nov → 4 Dec | 320 | — | 17 / 35 | 0 | 18 | 17 / 35 |
| 20 Nov → 4 Dec | 635 | — | 11 / 11 | 0 | 0 | 11 / 11 |

A dash means no relevant printed departures. The totals cover 274 distinct line, stop pair and minute combinations even when dates are ignored. They come from 141 dated old timetable columns. Some buses contribute questions at several stops. Results are correlated. Line 1 alone supplies 94 of the 167 decisions.

The [operator’s holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on Saturday 26 December and Sunday service with additional night buses on Friday 25 December. The notice gives no separate night-bus qualification for 26 December, so its `nightBuses` field is `null`. The comparison uses those exact dates, with printed boarding times from 05:00 through 22:59. Both holiday groups measure service-pattern differences. Only the 11 → 18 December group spans the [announced change](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/) between two ordinary Fridays. The November control checks two regular Fridays.

The [full results](result.json) preserve every question and decision. The sample, decision accuracy, false-warning and reproduction targets passed. The combined test failed because coverage was below target. An additional diagnostic matched 404 of 545 printed first options at or after the original minute. Three later grids have no eligible option in the window. Those three questions still count toward all applicable boarding measures.

## Inspect the evidence

- **L001 and L194.** The [630 grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf) prints Jämshög and Kylinge. Both archive editions have Jämshög Bygatan (`740000488`), Kylinge väg 121 (`740010864`) and S Kylinge (`740032687`). A partial name could point to a different stop. All 52 cases on this line were unresolved in the first run.
- **L238.** The [320 grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_320_260810_270613.pdf) gives Åryds kyrka. Both control archives contain Åryd kyrka (`740011894`). Eighteen questions use the printed name. These candidates were examined after scoring. No names have been substituted.
- **L043 and L045.** The [682 grid, page 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_682_260810_270613.pdf#page=1) changes the 17:00 Ryd departure to 17:05, which triggers a warning. A separate regular 07:32 Kyrkhult departure is printed but absent in both files. The nearby 07:28 belongs to the separate 07:10 trip from Ryd with school-day conditions. The checker leaves 07:32 unanswered.
- **L060, L061 and L107.** Saturday's 06:51 boarding at Kallinge torg disappears on Boxing Day, and 07:51 remains. The line 1 archive includes other towns with the same public line number. Only the Ronneby grid supplied questions. At Almvägen the later archive offers 23:26 after the old 22:54, outside the printed study window.
- **L154 and L207.** Christmas Day has no nearby alternative to the 06:37 from Bergkvara in this comparison. Fourteen such line 500 cases were held. The line 9 loop visits Bergåsa twice. Its repeated stop kept all 22 loop questions unresolved even though their printed minutes remained.

## Reproduce the test

1. The [plan](PLAN.md) was fixed at `e8086ba` before examining the new archive journeys. The [readings](printed.json) and [exclusions](READINGS.md) were committed at `0ff40f4`. They give all seven grid URLs, accessible editions, checksums and page references. The [amendment](AMENDMENT.md) at `2b3fe5c` replaced the unsupported 20 December comparison with 26 December before any boarding predictions. It kept the same printed Sunday service.
2. The [published checker](https://github.com/SaiManas2106/did-my-bus-move/commit/4e1fb8ff6601a55576c5e487259685e7dab86329) received only the agency, line, ordered stop pair, original minute and travel dates. The [raw answers](first.json) were committed at `5d31a2e` before scoring. Each printed departure must have an eligible direct option at exactly the old minute to count as retained.
3. Run the following from the project root with Python 3.11+ and the project Node runtime. The first command verifies the three samples, replays all 274 answers and compares the entire result before writing the four app reports. Omit `--reports public/comparisons` for a read-only replay. A successful replay confirms that the results, including the failed coverage target, are reproducible.

```sh
python -X utf8 -m validation.independent --check --reports public/comparisons
python -X utf8 -m unittest validation.independent.test_study
node --experimental-strip-types validation/independent/audit.mjs
```

The [Node audit](audit.mjs) needs the generated app reports. It verifies the [frozen source copies](frozen/src) and [runner](frozen/validation/boarding/run.mjs) against the published checker and repeats each prediction with both the original and reversed report order.

For an optional rebuild from the [CC0 national archive](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/), save the original ZIPs under `local-notes/history` and run `python -X utf8 -m validation.independent.rebuild local-notes/history`. The [builder](rebuild.py) checks national file hashes, reconstructs the samples in a temporary directory and compares them with the [recorded digests](../integrity.py).

| National source | Local sample by line |
| --- | --- |
| [19 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261119.zip) | [9, 320, 635](fixtures/blekinge-20261119.zip) |
| [3 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip) | [1, 9, 320, 500, 630, 635, 682](fixtures/blekinge-20261203.zip) |
| [10 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip) | [1, 500, 630, 682](fixtures/blekinge-20261210.zip) |

This test measures selected published schedules, including dates ahead of the archive releases. The operator grids and national feed can share upstream information. There was no independent second reader, passenger survey or observation of what actually ran. Earlier work covered other boarding pairs and some of these announcements. The results cannot support a network-wide accuracy or live-service claim.

## Distributed archive files

Each filtered file contains the selected routes from the corresponding [Trafiklab Sverige 2 archive](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/). The [rebuild script](rebuild.py) checks the nationwide download before extracting the local sample.

| File | Sample SHA-256 | National SHA-256 |
| --- | --- | --- |
| [`blekinge-20261119.zip`](fixtures/blekinge-20261119.zip) | `a610d61a9ad5865f6bf01ec7f3c967fa8303682bf1624ad28d49c2a5b5ed8cda` | `40dab870f25ede0dc77831de6b5b25d9525edfd50d17fcfc8850c87b2dbb01d2` |
| [`blekinge-20261203.zip`](fixtures/blekinge-20261203.zip) | `dd05362cdccdca12aac281ba9dd4fa26b68a194114e916f5e985df64e4abfadf` | `522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7` |
| [`blekinge-20261210.zip`](fixtures/blekinge-20261210.zip) | `e4e7e2e36b14d30040808ef6113786d0c064335c1e478922b3eaa695cb8dc9f3` | `ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d` |
