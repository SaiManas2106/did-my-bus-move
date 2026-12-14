# Line 8 at Hästö

On 14 December 2026 the [public Blekinge planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) offered direct daytime line 8 journeys **on both 19 and 26 December**. The first-run archive gap on 19 December cannot establish a lack of service. All 93 original questions remain held.

These examples appeared in separate city bus searches on each date. Times are local to Karlskrona.

| From | To | Departure | Arrival | Bays |
| --- | --- | --- | --- | --- |
| Hästö | Sjukhuset huvudentrén | 12:30 | 12:35 | A → A |
| Karlskrona centrum Parkgatan | Kyrkogården | 12:08 | 12:15 | A → B |
| Kyrkogården | Sjukhuset huvudentrén | 12:15 | 12:16 | B → A |
| Sjukhuset huvudentrén | Hästö | 12:16 | 12:21 | A → A |

The full 12:08–12:21 journey from the centre visits **Kyrkogården twice**. The first call at 12:15 precedes the hospital. The second call at approximately 12:17 follows the hospital via Hälsovägen and Bergåsa station. Both use planner station 10001073. A 12:17 option from Kyrkogården to the hospital requires a change, so it cannot stand in for the direct 12:15 boarding.

[Saved observations](hasto.json) cover ten searches and 32 direct itinerary results, including overlapping segments of the same journeys. Twelve 19 December results match distinct earlier questions. These are positive timetable examples only. Neither completeness nor actual operation can be inferred. No score or alert changes.

```powershell
python -X utf8 -m validation.scale.hasto --check
python -X utf8 -m validation.scale.hasto --check --online
```

The offline check compares saved observations with the [printed reference](urban.json) and original holds. The optional live check verifies dates, mode, station links in travel order, times and emphasis, direction, bays and lack of changes. In `outboundAtNoon` each triple gives the station code, minute and whether the planner marked the time as approximate. The live search depends on the planner still serving these dates and itineraries.
