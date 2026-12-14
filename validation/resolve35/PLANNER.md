# What the public planner showed for the 35 line 2 questions

On 14 December 2026 we checked the [public journey planner linked by Blekingetrafiken](https://www.blekingetrafiken.se/reseinformation/sok-resa/) for the actual service dates. **The planner lists the 21:07 Hanöhus departure on both December Mondays.** This conflicts with the earlier archive search. It also shows a single bus leg through Mörrums kyrka for all 48 advertised weekday and holiday journeys we reviewed.

These are dated timetable observations. They cannot establish that a vehicle ran or identify a physical vehicle shared by two national trip records. The review does not change the original test, permit transfers in the matching engine or authorize any passenger warnings.

## What changed for the three Monday questions

The [earlier review](monday.md) found the printed times in September and no matching departures in the two national editions or the regional edition it checked. Its September-only explanation is unsafe for H031 in light of the planner results.

| Case and printed trip | 7 December 2026 | 14 December 2026 |
| --- | --- | --- |
| H031, Hanöhus 21:07 → Mjällby centrum 21:18 | One leg, zero changes | One leg, zero changes |
| H032, Hanöhus 21:17 → Mjällby centrum 21:28 | Absent from returned options | Absent from returned options |
| H045, Mjällby centrum 17:43 → Hanöhus 17:52 | Absent from returned options | Absent from returned options |

For both Mondays, searches at 21:06 and 21:17 each show H031 from Hanöhus Hällevik A via Hannetorp Sölvesborg at 21:14 to Mjällby centrum A. The 21:17 call in that ride belongs to Mjällby Österbo. The next displayed ride leaves at 21:29 and requires one change. A control search at 21:06 on Tuesday 15 December returned 18:41 and 21:29 on that date, then two services the following morning. In the reverse direction, 17:42 searches on both Mondays bracketed H045 with 17:20 and 18:20.

The planner accepted 7 December as a past date. Each result had its own full date and dated station links. This is a retrospective reading obtained on 14 December. It cannot establish what was displayed on 7 December. A limited set of returned options cannot prove that a departure was absent or cancelled. An operator could clarify which December Mondays the three printed trips serve and why the December sources differ.

## What the planner shows at Mörrums kyrka

For H306–H337 the [published journeys](church.md) run from Asarum kyrka B via Mörrums kyrka to Mörrum Stationsvägen A. The [operator holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on 6 January.

| Date | Planner evidence |
| --- | --- |
| Wednesday 16 December 2026 | All 32 reviewed departures matched the printed boarding, church and arrival times on a single line 2 leg with zero changes. H331 arrives at 19:04. |
| Wednesday 6 January 2027 | All 16 distinct holiday journeys matched on a single leg with zero changes. They supply the printed comparison time for 31 of the 32 weekday questions. |
| H337 at 22:50 on 6 January | The results show 22:21 on 6 January followed by 06:17 on 7 January. The following morning cannot supply a holiday comparison. |

The planner gives passenger-facing evidence for these specific journeys. The exact relationship between the two [national trip records](church.json) still requires a source that identifies them. Repeated holiday options, overlapping searches and archived editions add no new independent accuracy cases.

## Reproduce the checks

The [reviewed observations](planner.json) retain 20 searches of four results each. Each search key contains its origin, requested date and departure clock in Stockholm. Each case refers to a query and a zero-based option. A null option means the requested trip was not returned or there was no printed comparison target. The departure and arrival fields in a `notReturned` case are printed targets. The `via` time is Mörrums kyrka for Asarum journeys and Hannetorp Sölvesborg for direct Hanöhus journeys. Platform letters follow boarding and alighting order for each leg.

To repeat a search manually, select city buses in the [planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx), enter the public stops and use the exact date and minute in the query key. Open each itinerary and check the full service date, number of changes, stop order and times. The live timetable and available dates can change.

The [offline checker](planner.py) pins the public facts and rebuilds all case links against the earlier reviews. The [tests](planner_test.py) cover wrong dates, incorrect links, changed stops or platforms, transfers, repeated searches, missed holiday rollover and altered evidence.

```sh
python -X utf8 -m validation.resolve35.planner
python -X utf8 -m unittest validation.resolve35.planner_test
```

For a private recheck, supply the original Windows-1252 response pages named after each query key with an `.html` extension. This also verifies exact search inputs, all four dated headings, route, leg count, every linked stop and time, duration and platform. The command makes no network requests. Keep raw pages outside the public repository. The public data contains no cookies, session URLs, hidden form values or personal searches.

```sh
python -X utf8 -m validation.resolve35.planner --responses local-notes/holdout26/resolve35-dated
```
