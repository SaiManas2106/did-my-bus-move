# Could you change buses if you had to get off?

**A later bus met the ordinary transfer minimum in all 28 December examples.** These are 28 historical options for 17 held cases, covering Friday 11 December 2026. The operator timetable presents a continuous journey. The matching national records meet with zero seconds to change and do not establish whether the rider can stay on board. Here we keep the first leg and look for another bus.

In **Historical accuracy → New tests → Karlshamn · Retest**, search for **S16**. Expand **What if you changed buses at City Gross?** The 15:04 on line 2 from Mörrum Stationsvägen reaches City Gross at 15:27. The 15:27 on line 1 gives no time to change. A different line 1 bus at 15:32 reaches Karlshamns resecentrum at 15:42. Five minutes exactly meets the minimum. A small delay could cost the rider this connection.

[All 28 records](connections.json) · [Earlier review](README.md) · [Six cross-line cases](OTHER.md) · [Replay](connections.py) · [Tests](test_connections.py)

![A later line 1 bus gives the five minutes required to change at City Gross](../../examples/Connections-en.png)

[Phone example in Swedish](../../examples/Connections-sv.png)

| Transfer point | Lines | Cases | Split listings | Generic minimum | Scheduled waits found |
| --- | --- | ---: | ---: | ---: | --- |
| Stora vägen | 1 to 1 | 5 | 11 | 5 min | 11 at 30 min |
| Mörrums kyrka | 2 to 2 | 6 | 11 | 3 min | 1 at 13 min, 9 at 30 min, 1 at 60 min |
| City Gross | 2 to 1 | 6 | 6 | 5 min | 1 at 5 min, 3 at 15 min, 2 at 30 min |

The [11 same-line cases](review.json) contain 25 nearby December listings. Three go directly to the destination in one record. The 22 others plus six [City Gross examples](other.json) produce the 28 checks. S25 concerns a pickup restriction and has no ordinary transfer result. These are previously inspected examples. They leave the original score and all 18 holds unchanged.

## How to read the evidence

For each split we verify regular pickup on the incoming trip, regular drop-off at the junction and the original pair of records meeting there. Then we search that same service day and outgoing line for a later eligible pickup at the same stop. The search requires the general transfer minimum from the two unfiltered national files and uses a two-hour limit. We choose the earliest qualifying departure without consulting its arrival time to rank candidates. We reject a tie, an inaccessible stop, an unreliable national clock, a second visit to the junction before the destination or an ambiguous destination. A loop after the destination is immaterial.

Both [national editions](README.md#reproduce-the-result), dated 9 and 10 December, must agree on every selected trip ID, time and transfer point. The separate [regional copy](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) must agree on all four relevant calls, boarding and alighting permissions and the platform on both sides of each transfer. That source marks these clocks approximate. The national and regional data share an upstream supplier. The [GTFS transfer rules](https://gtfs.org/documentation/schedule/reference/#transferstxt) distinguish ordinary minimum times from explicit permission to stay aboard. A matching platform cannot establish that permission.

The JSON field `sameSecond` is the original onward record at the arrival instant. `outgoing` identifies the different, later option. `waitSeconds` is the full scheduled interval between arrival and pickup. The pilot never adds these possibilities to a saved journey, a through link or an alert. The evidence cannot establish whether a bus waited, whether anyone made the connection or whether a faster route existed.

## Reproduce

Run `npm run continuity` to recheck the published records against both pairs of offline samples and frozen transfer evidence. Use `python -m unittest validation.continuity.test_connections` for the negative controls. The optional source check also needs the [original files](README.md#reproduce-the-result) under the private local directories.

```powershell
python -X utf8 -m validation.continuity.connections --history local-notes/history --region local-notes/extension/region-20261209.zip
```

The source check verifies the file hashes, full transfer rules, service calendars and regional platforms. An optional `--output` accepts a new file only. The report keeps the source digests and each selected pair of trip IDs.
