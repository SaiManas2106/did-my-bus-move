# Ronneby line 1 · the seven airport calls

**Checked 14 December 2026. All seven scheduled connections are listed in the dated operator planner.** On 26 December it shows the same boarding minute at Kallinge torg B as on 12 December. The stop where passengers get off changes from Fanjunkarevägen A to C. Its displayed arrival is about a minute earlier. The bus continues to Ronneby Airport. An omitted time in the printed table is insufficient evidence of a lost connection here.

This resolves the question of what the operator **lists** for those dates. The [regional file](ASSISTED.md#reproduce) marks the stop times as approximate. A passenger asking about the original minute could also miss the platform change. **All 47 original Ronneby holds remain held.** No new warning, confirmation or recommended departure follows from this analysis. The [first score](README.md) and [separate archive-name experiment](ASSISTED.md) are unchanged.

## What the sources say

[Blekingetrafiken's Christmas notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on 26 December and directs passengers to the planner. The [Saturday grid on page 7](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613.pdf#page=7) shows the arrival at Fanjunkarevägen. On [Sunday, page 8](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613.pdf#page=8), the airport columns show a dash there. The [accessible text, pages 37–39](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613_Tillganglig.pdf#page=37) lists the airport immediately after Kallinge torg in those columns. We preserved both printed readings.

The [operator search page](https://www.blekingetrafiken.se/reseinformation/sok-resa/) links to its [dated journey planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx). We searched for a journey **to Fanjunkarevägen Kallinge**, so the result must offer an actual alighting there. Each detailed result showed city bus 1 with zero changes, the two named stops, their platforms and the correct date. The airport-bound arrival is marked approximate. The airport times in the last column are the printed and archived terminal times.

| Case | Both dates from Kallinge torg B | 12 Dec at A | 26 Dec at C, approx. | 26 Dec at airport |
| --- | --- | --- | --- | --- |
| X126 | 12:44 | 12:46 | 12:45 | 12:47 |
| X128 | 13:44 | 13:46 | 13:45 | 13:47 |
| X130 | 14:44 | 14:46 | 14:45 | 14:47 |
| X132 | 15:44 | 15:46 | 15:45 | 15:47 |
| X135 | 17:44 | 17:46 | 17:45 | 17:47 |
| X137 | 19:44 | 19:46 | 19:45 | 19:47 |
| X139 | 21:44 | 21:46 | 21:45 | 21:47 |

The 22:53 airport trip has the same pattern with an approximate 22:54 arrival at C. The old boarding in X140 was 22:44, so it remains a changed minute. We did not add an eighth question.

## Both directions across all 47 holds

The [results](airport.json) record 47 comparisons. The [dated planner observations](airport.py) include 47 original journeys and 32 later journeys. The last of these includes a 23:22 service after X024's 22:50 initial query. It is a boundary check outside the original departure window. Several questions share the same later journey.

| 26 December compared with 12 December | Cases |
| --- | ---: |
| No matching boarding minute in the dated archive or the retrieved planner results | 18 |
| Same minute, arrival changes from A to C on the airport branch | 7 |
| Same minute, arrival changes from A to B towards Kallinge F17 at 20:44, X138 | 1 |
| Same minute, regional boarding at A drops out while D remains available | 6 |
| Same minute and same regional platform sequence | 15 |

For X011, X013, X015, X017, X019 and X021 the planner selects D on both dates towards Kallinge torg. The regional data additionally allow boarding at A at the same minute on 12 December. Only D appears on those six later trips. A stop-level match would conceal that difference.

The original printed spelling was held as an unknown stop. Entering **Ronneby Fanjunkarevägen** directly in the frozen archive-name experiment produced 29 quiet answers and 18 warnings. The 29 quiet answers include eight platform changes at the destination and six changes to the available boarding positions. The seven disagreements with print remain recorded. In the 18 other cases, the first later departure at or after the queried time is shown only for comparison. A search result page alone cannot establish the absence of service. The full filtered archive on each date supplies that check. Shared upstream data could affect both the planner and the archives. None of these sources establishes actual operation or a guaranteed time.

## Stop, branch and access checks

- The planner codes are Kallinge torg `10002007` and Fanjunkarevägen Kallinge `10002014`. Both [national releases](PLAN.md) have stop IDs `740000104` and `740032204` respectively. The [two-date audit](assisted.py) checks their coordinates, neighbourhood, permitted boarding and alighting, active calendars and line identity. It checks every trip on the Ronneby route in both releases.
- The [9 December regional release](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) gives the approach to the airport as Kallinge kyrka → Kallinge torg B (`9022010002007002`) → Fanjunkarevägen C (`9022010002014003`) → Ronneby Airport. It permits ordinary pickup and drop-off on the selected pair. The airport-branch arrival is eleven seconds past the displayed minute and the selected times have [GTFS timepoint 0](https://gtfs.org/documentation/schedule/reference/#stop_timestxt). Seconds in the file do not imply precision.
- The 10 December national trip IDs match the checked regional records. We store the 3 December IDs independently. X130's later trip is `100021000162000001` in the earlier release and `100021000162000002` in the later release. The date, direction, branch, access and selected minutes agree.
- In the results, `cases` contains the seven print discrepancies. `review` has all 47 rows. `oldRegionalPlatforms` and `regionalPlatforms` preserve the platform sequence on the selected segment. For example, `ADA` means A then D at Fanjunkarevägen and A at Kallinge torg. The planner platform fields record the individual positions displayed to passengers.

## Reproduce the review

The default run uses the locked first predictions, archive-name diagnostic, two national extracts and 79 normalized planner observations. It uses the recorded regional platform patterns. No internet connection or private data is needed.

```sh
python -X utf8 -m validation.holiday26.airport --check
python -X utf8 -m unittest validation.holiday26.airport_test
```

Optional source checks can run separately. For the [two PDF files](READINGS.md), use the original names `02Ronneby-1-grid.pdf` and `02Ronneby-1-text.pdf` with pypdf. The regional check uses the exact ZIP and checksum in [the source table](ASSISTED.md#reproduce). Both optional file checks passed in this review.

```sh
python -X utf8 -m validation.holiday26.airport --check --pdf-dir DIRECTORY
python -X utf8 -m validation.holiday26.airport --check --regional BLEKINGE.zip
python -X utf8 -m validation.holiday26.airport --check --planner
```

Only `--planner` makes network requests. It uses the two public stop selections, the two service dates and the city bus filter. It groups up to four departures per search, spaces requests two seconds apart and checks 20 result pages. Each search starts one minute before the second scheduled service in a group because the planner includes a preceding result. No cookies or raw pages are stored. The parser checks the journey date, both linked stop IDs and timestamps, route, direction, platforms and number of changes within the same result. Changed or expired planner results fail the recheck and leave the recorded data intact.

For a manual check, select **Kallinge torg** and **Fanjunkarevägen Kallinge** as stops. Select only **Stadsbuss**. Search at 12:43 on each service date and expand line 1 at 12:44. Compare the platforms and the destination shown in the detailed journey. Repeat for the other six minutes while the dates remain available.
