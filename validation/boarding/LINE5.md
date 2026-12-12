# Line 5 in Karlskrona — identifying Dalby

The evidence supports reading **Dalby** as **Nättraby Dalby** for boarding Blekingetrafiken line 5 towards Karlskrona centrum in these two editions. No departure or arrival times were used to identify the stop.

| Travel date | Blekingetrafiken timetable | Samtrafiken GTFS Sverige 2 edition | Route ID for the regular service |
| --- | --- | --- | --- |
| Friday 31 July 2026 | [Skärgårdsfesten, 29 July–1 August](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/stadsbuss_01karlskrona_5_260729_260801_tillganglig.pdf) | [24 July 2026](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260724.zip) | `1258700500001` |
| Friday 14 August 2026 | [Regular timetable, 10 August 2026–13 June 2027](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_5_260810_270613_Tillganglig.pdf) | [7 August 2026](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/08/sweden-20260807.zip) | `1258000500001` |

## How the stop was identified

Page 1 of both PDFs places Dalby directly before **Nättraby kyrka → Nättraby centrum → Roslundavägen → Benabacken → Nättraby skola → Nättraby hörnet**. The reverse stop lists on page 19 in July and page 25 in August also place Bokskogsvägen immediately before Dalby.

We checked all trips with `agency_id=258` and `route_short_name=5` across each complete edition. We ordered the stops within each trip by `stop_sequence` and looked up the stop immediately preceding those six consecutive stops. **All 469 occurrences** with a predecessor gave the same ID, `740011165` (260 in July and 209 in August). Requiring Bokskogsvägen (`740032096`) immediately before that ID left 32 and 7 occurrences respectively, again with a single identity. These counts describe repeated timetable records. They cannot establish actual operations.

Both editions name this stop Nättraby Dalby at 56.204226° N, 15.537652° E. It was the only stop containing “Dalby” in either Blekingetrafiken extract. Other stops in Sweden share the name. [Trafiklab’s operator ID table](https://api.trafiklab.se/v2/samtrafiken/gtfs/extra/agency_stops_258.txt), checked on 12 December 2026, links national ID `740011165` to local ID `1414`. This [current mapping](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/#extra-files) corroborates the IDs. The historical evidence comes from the two dated editions. [GTFS Sverige 2 identifies stop areas](https://www.trafiklab.se/docs/using-trafiklab-data/frequently-asked-questions/), so this evidence cannot identify a boarding platform.

**Operational limit.** The alias applies only to the origin Dalby on Blekingetrafiken line 5 towards Karlskrona centrum. Each edition must show `740011165` followed immediately by Nättraby kyrka (`740025541`) and later by Karlskrona centrum (`740023372`) on the same journey. Do not generalize this rule to other stops, operators or directions.

## Why some journeys remain unresolved

The operator prints a single journey from Karlskrona centrum via Dalby and Roslundavägen to Nättraby hörnet (`740000564`) on July pages 19, 21, 24, 27, 31 and 39 and August pages 25, 26, 27, 29 and 35. The note on July page 21 concerns a connection to line 154 at Nättraby centrum. The express examples on July page 35 and August pages 31 and 33 bypass Dalby.

On the two travel dates, 40 July and 47 August trips from Karlskrona centrum end at Dalby in GTFS. In the original national ZIPs the only Dalby entry in `transfers.txt` is `740011165,740011165,2,0,,`. It sets a zero minimum transfer time and names neither trip. The files have no `block_id` in `trips.txt`. [The GTFS reference](https://gtfs.org/documentation/schedule/reference/#transferstxt) uses transfer type 4 to specify an in-seat connection.

The printed journey supports the advertised destination. It does not identify which two GTFS trips, if any, share a vehicle. **Keep split records separate.** A journey ending at Dalby cannot establish a through ride or a cancellation beyond Dalby.
