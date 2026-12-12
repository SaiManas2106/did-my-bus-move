# Line 123 on Sturkö — identifying Kvarnen

**Post-replay investigation.** We investigated this name after the first blind replay. Keep the original result separate from any rerun using the mapping. The identification uses printed stop order and archived stop IDs. It uses no departure times, arrival times or scoring decisions.

| Travel date | Blekingetrafiken line 123 stop lists | Samtrafiken GTFS Sverige 2 |
| --- | --- | --- |
| Friday 31 July 2026 | [Skärgårdsfesten, 29 July–1 August](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_123_260729_260801_tillganglig.pdf), pages 1 and 9 | [30 July edition](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260730.zip) |
| Friday 14 August 2026 | [Regular timetable, 10 August 2026–13 June 2027](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_123_260810_270613_Tillganglig.pdf), pages 1 and 13 | [13 August edition](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/08/sweden-20260813.zip) |

Both PDFs show **Sanda → Tockatorp → Sturköhallen → Hålan** before a loop via Sturkö skola. The list continues **Sturkö skola → Kvarnen → Bredavik brygga → Bredavik**. The return lists reverse this order. Read the line 123 section on each page. Some pages also cover line 2.

## Checking the unnamed position

We selected agency `258` and public line `123`, then ordered the stops within each trip by `stop_sequence`. We searched for a single intervening stop in either direction between Sturkö skola and Bredavik brygga. **All 37 occurrences** identified Sturkö Kvarnen, national stop area `740000469`. Some trips omit the school loop, the pier or both. Allowing Hålan on the school side and Bredavik on the pier side gave **203 occurrences**, all with that same ID.

| Complete edition | School and pier | Either branch | Also serves Sanda in order, Sanda → Kvarnen | Also serves Sanda in order, Kvarnen → Sanda |
| --- | ---: | ---: | ---: | ---: |
| 30 July | 20 | 112 | 44 | 60 |
| 13 August | 17 | 91 | 41 | 46 |

These are nested counts of scheduled records across the full editions. On the two travel dates alone the ordered Sanda sequences occur 10 times from Sanda and 12 towards it on 31 July, then 10 and 11 respectively on 14 August.

| Exact name in both editions | National ID | Blekingetrafiken local ID |
| --- | --- | --- |
| Sanda | `740031984` | `1253` |
| Tockatorp | `740031983` | `1252` |
| Sturköhallen | `740031982` | `1251` |
| Hålan | `740031977` | `1243` |
| Sturkö skola | `740031978` | `1244` |
| Sturkö Kvarnen | `740000469` | `1242` |
| Bredavik brygga | `740072446` | `1941` |
| Bredavik | `740031976` | `1241` |

[Trafiklab’s operator ID table](https://api.trafiklab.se/v2/samtrafiken/gtfs/extra/agency_stops_258.txt), checked on 12 December 2026, corroborates the [local-to-national ID relationship](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/#extra-files). The two dated archives locate Sturkö Kvarnen at 56.112956° N, 15.681575° E. Each national edition also contains seven stops named literally Kvarnen. The distinct Sanda (Sturkö), `740021795`, never appears on line 123 in these files.

## Operational limit

Use the shorthand only on Blekingetrafiken line 123 between Sanda and Kvarnen. Require a single ordered journey in the requested direction in **each** edition, with the exact names and IDs above. The Sanda side must include Sanda, Tockatorp, Sturköhallen and Hålan in order. Kvarnen must sit immediately between Hålan or Sturkö skola on one side and Bredavik or Bredavik brygga on the other. Reverse the sequence for the return. Reject a competing literal Kvarnen or ambiguous endpoint identity. Never join separate trips or apply a general suffix rule. This identifies a scheduled stop area only.
