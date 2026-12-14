# Seven Ronneby airport journeys on 26 December 2026

**The dated planner offers alighting at Fanjunkarevägen C on all seven journeys.** It also shows this stop between Kallinge torg and the airport and offers onward boarding at C. The boarding minute at Kallinge torg B is the same as on 12 December. The earlier journey ended at Fanjunkarevägen A.

The [operator's holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on 26 December and directs passengers to the planner for current times. It gives no explicit ruling on these seven printed cells. All seven remain disputed in the [original timetable retest](../holiday26/TIMETABLE.md). These observations explain the scheduled call and platform change. They add no automatic decision, notification or claim of actual operation.

## What changes for a rider

The [operator's stop directory](https://www.blekingetrafiken.se/reseinformation/tillganglighet/) lists a shelter, bench and real-time information at A. It lists none of the three at C. Both bays belong to the same parent station in the [9 December regional release](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip). The coordinates put them about **78 metres apart in a straight line**. That distance says nothing about a walking route or its accessibility.

| Case | Both dates from Kallinge torg B | 12 Dec at A | 26 Dec at C, estimated | 26 Dec at airport A |
| --- | --- | --- | --- | --- |
| X126 | 12:44 | 12:46 | 12:45 | 12:47 |
| X128 | 13:44 | 13:46 | 13:45 | 13:47 |
| X130 | 14:44 | 14:46 | 14:45 | 14:47 |
| X132 | 15:44 | 15:46 | 15:45 | 15:47 |
| X135 | 17:44 | 17:46 | 17:45 | 17:47 |
| X137 | 19:44 | 19:46 | 19:45 | 19:47 |
| X139 | 21:44 | 21:46 | 21:45 | 21:47 |

The planner marks the time at C in italics. Its result legend explains that such times can vary by roughly one to five minutes at the stop. A one-minute difference in displayed arrival times cannot establish that the bus will arrive earlier. The regional data give seconds but mark all these calls as estimates under the [GTFS timepoint definition](https://gtfs.org/documentation/schedule/reference/#stop_timestxt).

## How to verify

1. The [first review](../holiday26/AIRPORT.md) checked journeys ending at Fanjunkarevägen on both dates. The [Saturday grid on page 7](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613.pdf#page=7) lists the earlier arrival. [Sunday on page 8](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613.pdf#page=8) shows a dash in the airport columns. The [accessible text](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613_Tillganglig.pdf#page=37) omits this intermediate stop.
2. On 14 December we ran six additional searches in the [operator's planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx). Select Stadsbuss, 26 December, destination Ronneby Airport. Search from Kallinge torg and from Fanjunkarevägen Kallinge, each at 13:43, 15:43 and 19:43. Expand line 1. From Kallinge, the linked stop sequence includes Fanjunkarevägen. From Fanjunkarevägen, the planner assigns C. Check the date, destination, platforms, zero transfers and every time within a single journey. Some results to the airport include a walk even with zero transfers. The checker excludes those. These are three views in one planner, which can share a source with the archives.
3. In the regional ZIP, line 1 calls at Kallinge torg B at position 22 and Fanjunkarevägen at 23. On 12 December the terminal A allows drop-off only. On 26 December C allows both pickup and drop-off with no booking rule. The bus then serves airport A at 24. The exact trip IDs come from the 10 December national edition. [The record](airport.json) gives platform IDs, group IDs, coordinates and all seven calls. The eight Sunday airport columns include 22:53, which differs from the original 22:44 boarding and falls outside this review.

### Offline and optional source checks

```sh
python -X utf8 -m validation.remaining.airport --check
python -X utf8 -m unittest validation.remaining.airport_test
```

The offline check replays the locked national data, printed readings, first planner observations and recorded regional and onward patterns. To repeat the raw source checks use the regional ZIP above, the two [original PDFs and filenames](../holiday26/AIRPORT.md#reproduce-the-review) and pypdf. Only `--online` contacts the two operator pages and the planner. Changed pages or expired travel dates will fail that check without rewriting saved results.

```sh
python -X utf8 -m validation.remaining.airport --check --regional BLEKINGE.zip --pdf-dir DIRECTORY --online
python -X utf8 -m validation.holiday26.airport --check --planner
```
