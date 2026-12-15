# A dated review of the 93 Karlskrona line 8 questions

On 15 December 2026 the [follow-up](recovery.json) confirmed **56 original boarding minutes still listed and 37 absent from the later schedule**. All 93 answers agreed with the separately recorded [print readings](URBAN_READINGS.md). These are scheduled minutes in one selected comparison. Several questions share a bus.

The [14 December national release](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261214.zip) still has **zero daytime starts on 17–20 December**. We checked the full 89-route agency extract against the [previous investigation](EIGHT.md). No cause is established. The new review uses the operator's dated journey planner to establish the original boarding. The [first score and retest](README.md) remain frozen. **The archive gap still blocks passenger advice.**

| Directed pair | 19 December | Also on 26 December | Missing on 26 December |
| --- | ---: | ---: | ---: |
| Hästö → Sjukhuset huvudentrén | 24 | 14 | 10 |
| Karlskrona centrum → Kyrkogården | 23 | 14 | 9 |
| Kyrkogården → Sjukhuset huvudentrén | 23 | 14 | 9 |
| Sjukhuset huvudentrén → Hästö | 23 | 14 | 9 |
| Total | 93 | 56 | 37 |

## How the evidence fits together

1. **Earlier day.** The [original dated observations](DAYTIME.md) gave 47 direct journeys. They included all 24 Hästö → hospital legs. The 23 centre → Hästö journeys each include three selected legs. We now checked each of those 69 legs with its own exact endpoints in the [Blekinge travel planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx). This establishes positive access at both intermediate stops. A through journey alone could not do that.
2. **Later day.** For 26 December all four national releases agree on the complete line, including ordered stops and regular boarding and alighting. All 28 journeys are present in dated planner results. All 56 selected legs also have direct planner results between their exact endpoints. The [checker](recovery.py) requires this agreement across the full target schedule before comparing any minute. A missing search result can only withhold answers. A changed answer means the earlier boarding minute is absent from that full schedule. It cannot establish a cancellation.
3. **Order and access.** On the 08:08 from Karlskrona centrum the first visit to Kyrkogården is 08:15, before the hospital at 08:16. The estimated 08:17 visit follows the hospital. Only the first visit supplies a boarding to the hospital. Both endpoints must have unitalicized planner clocks. Where an estimated intermediate call and a timed call share a minute, the checker verifies the exact position of the estimate.
4. **Scoring.** The checker uses only the original case IDs, planner evidence and archive data to derive the answers. It then opens the first recorded reference, matches each ID to the directed pair and minute and counts errors in both directions. The review was designed after examining the previous holds. Its agreement measures reconciliation of known cases. A new sample is necessary to assess generalization.

The [stored search evidence](recovery_planner.json) contains 68 new result windows, 37 for the earlier day and 31 for the later day. Each row gives the selected date, endpoints, search minute and returned line 8 starts on that date. Each pattern records the two bays, destination sign and ordered planner station IDs with minute offsets and estimate flags. The [online reader](recovery_planner.py) verifies the date, city bus mode, route number, travel time, zero transfers, exact stop links, displayed times and markings before accepting a result. It excludes next-morning suggestions.

## What the sources cannot establish

The [regional copy dated 9 December](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) matches the stations, coordinates of the parent groups, platform letters, trip IDs and access at 84 selected calls on 26 December. The bays are A at Karlskrona centrum, Sjukhuset huvudentrén and Hästö, and B at Kyrkogården. The regional data mark all 84 calls with [GTFS timepoint 0](https://gtfs.org/documentation/schedule/reference/#stop_timestxt). These are estimates. That file supports station identity and access only. The operator planner and print can share data. The four national editions and the regional file can also share errors. This comparison cannot predict actual operation or establish punctuality.

## Reproduce the review

From the repository root, the default check runs offline. It recomputes the 6, 9 and 14 December projections from the [first two extracts](PLAN.md) and [supplemental extract](residual/blekinge-20261214.zip). It compares them with the locked digest of the 12 December projection and verifies the stored planner observations. The [output](recovery.json) lists the source checksums and every decision.

```sh
python -X utf8 -m validation.scale.recovery --check
python -X utf8 -m unittest validation.scale.recovery_test
```

For source verification, download the [12 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261212.zip) and [14 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261214.zip) national files and the regional ZIP above. Keep the original national filenames. These optional checks run independently.

```sh
python -X utf8 -m validation.scale.recovery --check --archives sweden-20261212.zip sweden-20261214.zip
python -X utf8 -m validation.scale.recovery --check --regional mdb-3245-202612100118.zip
python -X utf8 -m validation.scale.recovery --check --online
python -X utf8 -m validation.scale.daytime --check --online
```

The two online checks replay the 68 new and 12 earlier search windows separately while both service dates remain available. A changed result or expired date requires review. The checker never updates a stored observation during replay.
