# Line 562 belongs to a separate timetable check

In the [New Year study](README.md), **all 69 line 562 controls remain outside the checker**. Two national releases corroborate 65 published boarding minutes across 17 journeys in a separate Skånetrafiken record. The other four questions concern one journey with a one-minute discrepancy. These retrospective matches give no credit to Blekingetrafiken's coverage and authorize no passenger advice.

## Why the number alone is insufficient

The two [GTFS Sverige 2](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) releases from Samtrafiken each contain five routes labelled 562. The extracts retain all of them, including the records for Storstockholms Lokaltrafik, Länstrafiken Jämtland, Sörmlandstrafiken and SJ. Only **Skånetrafiken** (agency 276, route `121120000293907117-562`) serves any of the five selected stop identifiers. Neither release lists a 562 for Blekingetrafiken. The matching record has route type `1501` in both editions. The [bus checker](../../engine/gtfs.py) accepts types 3 and 700–799. We preserved the original type and checked the raw scheduled times separately. These files alone cannot confirm vehicle type, booking requirements or actual operation.

The [archive check](external.py) uses the original Wednesday questions for 16 December 2026 and 13 January 2027. It resolves base calendars and exceptions independently for each date and release. In all four combinations, the complete Skånetrafiken record contains the same 21 trips and 768 calls, including three short journeys outside the selected questions. Trip identifiers, stop order, times and access flags agree. Each supported question needs one unique ordered trip with boarding allowed, alighting allowed and a later arrival at the destination. A near match cannot confirm a minute.

| Printed station | National station | Stop ID | Coordinates |
| --- | --- | --- | --- |
| Älmhult station | Älmhult station | 740000045 | 56.551427, 14.136985 |
| Loshult Kyrkan | Loshult Kyrkan | 740014744 | 56.501361, 14.115814 |
| Hökön Ljungbacken | Hökön Ljungbacken | 740022979 | 56.467747, 14.228882 |
| Lönsboda busstationen | Lönsboda busstation | 740000029 | 56.396506, 14.320809 |
| Vilshult | Vilshult | 740001377 | 56.358201, 14.481862 |

All nine through journeys towards Olofström and all eight in the reverse direction contain these five identifiers in order. The four short trips cover Älmhult–Lönsboda and Lönsboda–Olofström in both directions. The 05:14 start in Lönsboda is in the study. A different stop called Medborgarvägen Vilshult is sometimes timed at the same minute as Vilshult. It cannot replace the selected stop.

## One unresolved difference

The [printed line 562 table on page 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_562_260810_270613.pdf#page=1) and the [accessible timetable](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_562_260810_270613_Tillganglig.pdf) provide the [recorded readings](READINGS.md). Trip `121120000397143060` appears one minute later in both national releases on both days.

| Question | Boarding towards Olofström | Printed | National |
| --- | --- | --- | --- |
| D1950 | Älmhult station | 17:24 | 17:25 |
| D1967 | Loshult Kyrkan | 17:33 | 17:34 |
| D1984 | Hökön Ljungbacken | 17:42 | 17:43 |
| D2002 | Lönsboda busstationen | 17:53 | 17:54 |

The difference is between sources. Neither source shows a change between the selected Wednesdays. The original boarding minute lacks independent support in the archive, so each comparison stays open.

## Reproduce the evidence

Run these commands from the repository root with the distributed extracts. The [tests](external_test.py) cover operator collisions, changes to access rights, timestamps and station identities, reversed order, duplicate trips, incomplete files and differences between releases.

```powershell
python -X utf8 -m validation.departures.external --check
python -X utf8 -m unittest validation.departures.external_test
```

The [rebuild script](external_rebuild.py) checks the [full-file hashes](PLAN.md) before filtering all routes with the public number 562. To reproduce the extracts from the original national releases, pass both paths in date order. The script compares existing files byte for byte.

```powershell
python -X utf8 -m validation.departures.external_rebuild PATH_TO_DEC_12_ZIP PATH_TO_DEC_14_ZIP
```

| National source | Extract | Extract SHA-256 |
| --- | --- | --- |
| [12 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261212.zip) | [line562-20261212.zip](external/line562-20261212.zip) | 84054bed9e4ee46b184b7b1bcba97f9c9dde91f2b9f4b76c47be49c64d48ee72 |
| [14 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261214.zip) | [line562-20261214.zip](external/line562-20261214.zip) | abf599956ec6ad5e8b639dcc10842d5e749318da8e80520bfbd91830673bb974 |
