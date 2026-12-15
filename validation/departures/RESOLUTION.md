# What the 16 disputed journeys show

On 15 December 2026 I rechecked the [16 open questions](followup.json) against the [dated planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx), two regional feeds and the other operator’s timetable. The [case file](resolve.json) keeps all 16 passenger decisions on hold. Several questions describe a single trip. These are scheduled journeys and the sources can share upstream data.

| Questions | What the additional evidence establishes | Why advice stays on hold |
| --- | --- | --- |
| 3 on line 2 | The dated planner matches all three printed express minutes. | Both national releases and the regional file show a minute earlier. |
| 5 on line 4 | Five direct planner journeys explicitly continue as line 172. | The archive separates the journeys, the arrival is estimated and the 16:53 branches disagree. |
| 4 on line 5 | The selected journey appears on Christmas Day with note S. None of the four New Year searches shows it. | The accessible Sunday table includes the departure. The holiday note still needs interpretation. |
| 4 on line 562 | Skånetrafiken’s own timetable confirms all four later minutes. | Another operator, a print conflict and driver coordination requirements put this service outside the pilot. |

The [observations](resolve_sources.json) cover 27 searches and 103 direct results, including overlapping windows and services on other days. Two additional results required a change and could not establish direct travel. The reader checks the date, selected station IDs, line, bus mode, direction, displayed and linked clocks, transfer count, estimate markers and relevant footnotes. Negative evidence is limited to the inspected search results. The [remaining holds](README.md#follow-up-on-all-156-holds) still count in the denominator of the original evaluation.

## Line 2 at Sturkövägen

For Sturkövägen B → Parkvägen Jämjö A on 17 December, the planner shows the [three printed departures](EARLY.md) as express journeys. The 16:03 carries note s about continuing as 122 beyond Jämjö Parkvägen. In the 9 December regional release the selected origin and destination have approximate times under [Trafiklab’s timepoint definitions](https://www.trafiklab.se/api/gtfs-datasets/overview/static-data/). The one-minute difference exists at both ends. The regional stop records give whole minutes. Discarding seconds cannot explain this particular discrepancy.

| ID | Printed and planner | Regional and national | Planner arrival | Nearby direct departures on 31 December |
| --- | --- | --- | --- | --- |
| D0962 | 15:22 | 15:21 | 15:32 | 15:02 and 15:32 |
| D0966 | 16:03 | 16:02 | 16:14 | 16:02 and 16:32 |
| D0968 | 16:23 | 16:22 | 16:34 | 16:02 and 16:32 |

For D0966 the choice of baseline changes the conclusion. The later timetable includes 16:02. Selecting the archive clock as the original would give a confirmation even though the printed boarding minute differs.

## Line 4 from Uranvägen Torskors to Rödebyholm

The planner shows zero transfers from bay B to bay B on 18 December and explicitly identifies a continuation as line 172 after Rödeby centrum in note f. Five separate journeys to Rödebyholm have the same first nine calls as the corresponding results to Spjutsbygd. The linked calls at Rödebyholm are marked as estimates. The January 1 searches for the same pair surround each earlier minute with different departures.

| ID | Departure | Line 4 ends at Rödeby centrum in regional file | Line 172 starts there | Rödebyholm in planner | Rödebyholm on 172 |
| --- | --- | --- | --- | --- | --- |
| D1426 | 08:13 | 08:23 | 08:23 | 08:25 | 08:26 |
| D1429 | 09:13 | 09:23 | 09:23 | 09:25 | 09:26 |
| D1438 | 12:13 | 12:23 | 12:23 | 12:25 | 12:26 |
| D1452 | 16:53 | 17:03 | 17:10 | 17:12 | 17:13 |
| D1456 | 18:13 | 18:23 | 18:23 | 18:24 | 18:26 |

The four matching boundaries use platform `9022010001304002`. For D1452 two line 4 records share the departure. One ends at 17:03. Another continues to Rödebyholm at 17:06 on a different bay. Two line 172 records start at 17:10, only one of which reaches the selected destination. The planner’s direct itinerary establishes its advertised through service. A shared stop and minute alone cannot identify the physical vehicle.

## Line 5 and the S note

The [operator’s holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service with night buses on 25 December and Sunday service on 1 January. The [printed and accessible tables](READINGS.md#the-2225-on-1-january-requires-operator-clarification) differ in how they group the 22:25. The planner’s S note covers Christmas Day and does not list New Year’s Day. Each search starts one minute before the earlier boarding. All four Christmas controls show the same trip with S. On New Year’s Day each result jumps from the earlier evening service to the next morning.

| ID | Origin | Christmas control | Prior result on 1 January | Next result on 2 January |
| --- | --- | --- | --- | --- |
| D1921 | Karlskrona centrum | 22:25 | 21:44 | 07:36 |
| D1829 | Bergåsa station | 22:32 | 21:51 | 07:43 |
| D1721 | NKT Arena | 22:41 | 22:00 | 07:52 |
| D1629 | Dalby | 22:48 | 22:07 | 07:35 |

No source here establishes actual vehicle movements. The first false warning against the original reference remains recorded.

## Line 562 and the operator’s own timetable

The [Skånetrafiken weekday table on page 2](https://www.skanetrafiken.se/gw-timetables/Regionbuss/261213_270612/Regionbuss_562_261213_270612.pdf#page=2) covers 13 December 2026 to 12 June 2027. Its column from Älmhult station reads **17:25, 17:34, 17:43, 17:54, 18:07** at the [five selected stops](EXTERNAL.md). The four departure times are one minute later than the Blekingetrafiken print reading. The 16 December and 13 January planner searches agree with Skånetrafiken. The regional release lists the same trip ID and clocks, with timepoint 1, route type 700, and boarding and alighting codes 3 on the selected segments. [Trafiklab](https://www.trafiklab.se/api/gtfs-datasets/overview/static-data/) defines those access codes as coordination with the driver. The national extracts use type 1501. This corroborates the external operator’s scheduled minutes without treating the trip as a regular Blekingetrafiken bus or suggesting a change between Wednesdays.

## Reproduce the review

Run the offline checks from the repository root. No network access or optional packages are needed.

```powershell
python -X utf8 -m validation.departures.resolve --check
python -X utf8 -m unittest validation.departures.resolve_test
```

The [source reader](resolve_sources.py) pins the two source ZIPs and the operator PDF by SHA-256. The [cross-check](resolve.py) pins the normalized results and the prior holds. To re-read public data, pass the [Blekinge 9 December archive](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) and [Skåne 12 December archive](https://files.mobilitydatabase.org/mdb-3246/mdb-3246-202612130153/mdb-3246-202612130153.zip) in that order. The optional PDF check uses pdfplumber and requires the six ordered times to occupy the same weekday column. A live planner replay depends on continued availability of the selected dates and unchanged results.

```powershell
python -X utf8 -m validation.departures.resolve --check --regional BLEKINGE_ZIP SKANE_ZIP
python -X utf8 -m validation.departures.resolve --check --operator-pdf SKANE_562_PDF
python -X utf8 -m validation.departures.resolve --check --online
```
