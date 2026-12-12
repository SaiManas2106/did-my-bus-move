# Reading two regional timetables before the first prediction

The [July to November key](change.json) and [November control key](control.json) come from Blekingetrafiken's published schedules. The readings were collected without consulting national trip records, comparison reports or matcher output. The [plan](PLAN.md) sets the dates, stops, times and scoring rule.

| Friday service dates in 2026 | Candidate thresholds | Repeated selections | Empty searches | Questions | Distinct printed journeys | Changed | Retained |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 July to 13 November | 56 | 14 | 7 | 35 | 17 | 28 | 7 |
| 13 to 20 November | 56 | 15 | 11 | 30 | 16 | 0 | 30 |

The journey count uses distinct departure columns in the earlier timetable for each group. One line 350 journey can contribute a question about boarding at Karlshamn and two about boarding at Pukavik. This counts different rider questions on the same journey. It cannot measure the number of vehicles.

## Which pages to check

Each pair of page numbers in a key points to the earlier and later **grid PDF**. Each page contains the entire weekday direction. The [source list](sources.json) records the exact grid URLs and SHA-256 digests, in festival and regular order. Both November dates use the regular PDF.

| Line and edition | Grid for each direction | Accessible version and SHA-256 |
| --- | --- | --- |
| 350, 14–19 July 2026 | [Towards Sölvesborg, p. 1](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/regionbuss_350_260714_260719.pdf#page=1) · [Towards Karlshamn, p. 2](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/regionbuss_350_260714_260719.pdf#page=2) | [Accessible PDF](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/regionbuss_350_260714_260719_tillganglig.pdf) · `6d0614ab833a059f86ab52a8b77d4ab9f7e05773e0bb57e35ae3b898b55c4ce5` |
| 350, 10 August 2026 to 13 June 2027 | [Towards Sölvesborg, p. 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_350_260810_270613.pdf#page=1) · [Towards Karlshamn, p. 2](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_350_260810_270613.pdf#page=2) | [Accessible PDF](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_350_260810_270613_Tillganglig.pdf) · `67f0c9b61b669345d4305005d0970e1061a2e89418ea09d5f60d7ce720f03323` |
| 370, 14–19 July 2026 | [Towards Karlshamn, p. 1](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/kustbussen_3370_260714_260719.pdf#page=1) · [Towards Tingsryd, p. 3](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/kustbussen_3370_260714_260719.pdf#page=3) | [Accessible PDF](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/kustbussen_3370_260714_260719_tillganglig.pdf) · `8b7fb111a8af7013100f37dc442f17f7f789ddd52bb2b5b737ce0fd8d8f85e51` |
| 370, 10 August 2026 to 13 June 2027 | [Towards Karlshamn, p. 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_370_260810_270613.pdf#page=1) · [Towards Tingsryd, p. 2](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_370_260810_270613.pdf#page=2) | [Accessible PDF](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_370_260810_270613_Tillganglig.pdf) · `c1e0d4ce0fc572fe6184d399c2a6fbd10de1b6521ba6943442cc41827234f118` |

The operator supplies both formats. After applying the grid's weekday restrictions, the times at the studied stops matched the accessible readings for 47 weekday columns, including unselected journeys. Line 350 contributed 19 festival and 18 regular columns. Line 370 contributed six festival and four regular columns. The cross-check included early services from 05:00 and omitted columns whose first studied call was at or after 23:00 or after midnight. These two formats have a common source.

## Eligibility decisions

- **350 in July.** Page 1 separates Tuesday departures from Wednesday to Friday departures. The accessible document groups both under one weekday heading. The grid excludes the Tuesday-only 22:30 and 00:30 from Karlshamn. The Friday 22:30 from Hinseberget skips Karlshamns resecentrum and reaches Pukaviks rondell at 22:48. It qualifies from Pukavik to Ysane and Sölvesborg even though the arrival at Sölvesborg is after 23:00.
- **350 in November.** The 15:05 from Karlshamn terminates at Pukavik at 15:37. The 15:38 start at Pukavik is a separate column. Only the latter qualifies from Pukavik towards Sölvesborg. The 16:05 from Karlshamn runs through to Sölvesborg in one column. The note about serving Gustavstorps skola describes the route and imposes no school-day restriction. Ignore shaded connecting journeys on line 600 and connection notes for lines 2 and 600.
- **370.** The festival PDF filename and one heading include 3370. The individual trip columns and accessible journeys identify line 370. Ignore line 240 columns and connecting lines 240 and 840 in the regular timetable. The Thursday and Friday 12:05 from Tingsryd counts. Both endpoints are named stops under the limited-stop rule. The late Friday journeys from Hinseberget omit Karlshamns resecentrum.
- No selected departure carries a school-only condition or an unresolved access restriction in the printed columns. A published time does not establish that the bus actually ran.

## Every search threshold

For each pair read the first direct departure at or after the column heading and before 23:00. The destination must occur later in that same timetable column. An equals sign repeats the previous selection and a dash means there was no qualifying departure. Read times in Stockholm local time.

### Festival Friday, 17 July

| Line and stop pair | 06:00 | 07:00 | 09:00 | 12:00 | 15:00 | 17:00 | 20:00 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 350 · Pukaviks rondell → Sölvesborgs resecentrum | 06:30 | 07:09 | 10:51 | 12:51 | 16:31 | 17:31 | 22:48 |
| 350 · Sölvesborgs resecentrum → Pukaviks rondell | 07:02 | = | 10:20 | 12:20 | 16:04 | 17:04 | – |
| 350 · Pukaviks rondell → Ysane kyrka | 06:30 | 07:09 | 10:51 | 12:51 | 16:31 | 17:31 | 22:48 |
| 350 · Ysane kyrka → Pukaviks rondell | 07:14 | = | 10:30 | 12:30 | 16:15 | 17:15 | – |
| 350 · Karlshamns resecentrum → Sölvesborgs resecentrum | 06:42 | 16:04 | = | = | = | 17:04 | – |
| 350 · Sölvesborgs resecentrum → Karlshamns resecentrum | 07:02 | = | 16:04 | = | = | 17:04 | – |
| 370 · Tingsryd terminal → Karlshamns resecentrum | 07:05 | = | 12:05 | = | 16:15 | 17:10 | – |
| 370 · Karlshamns resecentrum → Tingsryd terminal | 15:10 | = | = | = | = | – | – |

### Regular Fridays, 13 and 20 November

| Line and stop pair | 06:00 | 07:00 | 09:00 | 12:00 | 15:00 | 17:00 | 20:00 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 350 · Pukaviks rondell → Sölvesborgs resecentrum | 06:30 | 07:00 | 10:48 | 12:48 | 15:38 | 17:48 | – |
| 350 · Sölvesborgs resecentrum → Pukaviks rondell | 07:05 | = | 10:20 | 12:20 | 16:05 | 17:20 | – |
| 350 · Pukaviks rondell → Ysane kyrka | 06:30 | 07:00 | 10:48 | 12:48 | 15:38 | 17:48 | – |
| 350 · Ysane kyrka → Pukaviks rondell | 07:17 | = | 10:30 | 12:30 | 16:16 | 17:30 | – |
| 350 · Karlshamns resecentrum → Sölvesborgs resecentrum | 06:30 | 16:05 | = | = | = | – | – |
| 350 · Sölvesborgs resecentrum → Karlshamns resecentrum | 07:05 | = | 16:05 | = | = | – | – |
| 370 · Tingsryd terminal → Karlshamns resecentrum | 07:02 | = | 17:10 | = | = | = | – |
| 370 · Karlshamns resecentrum → Tingsryd terminal | 06:00 | 16:02 | = | = | = | – | – |

For each selected minute, `retained` checks the **entire later weekday** for the same direct stop pair. Independently, `firstAfter` records the first qualifying later-edition departure at the original threshold. Four July requests have no qualifying November choice at that threshold. Two are the 22:48 from Pukavik and two are the 17:04 in opposite directions between Karlshamn and Sölvesborg. A departure found at the threshold can belong to a different journey.
