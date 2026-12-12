# First weekday departures in Karlskrona

Eight of twelve printed departure and arrival pairs matched the earliest qualifying GTFS journey exactly. All four differences involve line 5. This exercise compares two ways to describe a timetable. It cannot establish that a specific bus was retimed, cancelled or replaced.

From the repository root, run the offline check with Python 3.11 or newer.

```sh
python -X utf8 -m validation.first_departures --check
```

[The published examples](expected.json) were recorded before checking these GTFS records. [The observed results](observed.json) capture the subsequent comparison, including the disagreements. A change to any recorded time, support count, agreement result or pairing decision fails the check. Investigate changed results before updating the baseline.

## What was compared

For each line, we transcribed the first entry under the Monday to Friday heading in each direction in two Blekingetrafiken timetables. We selected Friday 31 July 2026 for the 29 July–1 August Skärgårdsfesten timetable and Friday 14 August 2026 for the regular timetable beginning 10 August. These are separate timetable periods, with intervening days. The three lines are a small sample.

| Operator PDFs | Festival timetable | Regular timetable |
| --- | --- | --- |
| Line 1 | [Updated 2026-04-24](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/stadsbuss_01karlskrona_1_260729_260801_tillganglig.pdf) | [Updated 2026-06-17](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_1_260810_270613_Tillganglig.pdf) |
| Line 5 | [Updated 2026-04-28](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/stadsbuss_01karlskrona_5_260729_260801_tillganglig.pdf) | [Updated 2026-06-17](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_5_260810_270613_Tillganglig.pdf) |
| Line 6 | [Updated 2026-04-28](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/stadsbuss_01karlskrona_6_260729_260801_tillganglig.pdf) | [Updated 2026-06-17](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_6_260810_270613_Tillganglig.pdf) |

We loaded the dated service calendars before selecting the earliest scheduled boarding that meets all the following conditions.

- The public line number and both stop names match, allowing differences in Unicode normalization, case and whitespace. No stop aliases are used.
- One GTFS trip serves the boarding stop and then the destination, allowing ordinary boarding and alighting. For repeated destinations we use the first eligible call after boarding.
- Both times are exact. We retain GTFS service-day hours, including 24:00 and later. We apply no morning cutoff and do not infer a connection between trips.
- The printed times do not guide which candidate we select. If multiple records share the earliest departure we keep them all, report their count and count agreement only if all give the same printed time pair. An ambiguous set cannot establish a unique pairing.

We then use the comparison engine separately on the complete journeys. A trip ID identifies a record within one snapshot only. The engine classifies the entire journey, so its decision may reflect changes at other stops.

| Boarding stop → destination | PDF on 31 July | PDF on 14 August | First-service check and engine result |
| --- | --- | --- | --- |
| 1 · Lyckeby Slottsbacken → Saltö | 05:00–05:34 | 05:00–05:36 | Both agree. Paired with a different stop pattern. |
| 1 · Saltö → Lyckeby Slottsbacken | 05:13–05:47 | 05:19–05:55 | Both agree. Paired with a later departure. |
| 5 · Dalby → Karlskrona centrum | 05:18–05:47 | 05:10–05:38 | Neither date has the literal boarding name. No pair assessed. |
| 5 · Karlskrona centrum → Nättraby hörnet | 05:22–05:54 | 05:53–06:25 | Neither agrees. The earliest qualifying records belong to separate rows, one marked removed and the other held for review. |
| 6 · Verkö färjeterminalen → Karlskrona centrum | 05:18–05:47 | 05:14–05:43 | Both agree. Paired with an earlier departure. |
| 6 · Karlskrona centrum → Verkö färjeterminalen | 05:15–05:42 | 05:12–05:39 | Both agree. Paired with an earlier departure. |

### Why line 5 needs review

A follow-up inspection found the printed time pairs at **Nättraby Dalby**, a longer name than **Dalby**. We kept both misses. Inferring an alias from the times would let the answer influence the comparison.

In the opposite direction the GTFS trips leaving Karlskrona centrum at the printed 05:22 and 05:53 each end at Nättraby Dalby. The PDFs list times onward to Nättraby hörnet. The earliest qualifying journeys that contain both exact names on a single record are 00:05–00:28 and 15:00–15:16. These observations cannot establish a travel disruption or a change from midnight to afternoon. A printed journey can span several records, and early clock times may appear near the end of a timetable.

## Rebuilding the fixtures

The source is [Samtrafiken’s GTFS Sverige 2 historical archive under CC0 1.0](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/). [July](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/) and [August](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/08/) list modification dates of 25 July and 8 August for the selected versions. Feed versions alone cannot establish warning lead time.

| National ZIP | SHA-256 |
| --- | --- |
| [sweden-20260724.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260724.zip) | `34f8f6e0b086ead4adfeef757bd2ccdae423b75b365ab06ac07e9d13a0410e72` |
| [sweden-20260807.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/08/sweden-20260807.zip) | `0d124d86d451fe922c9e5690025b1185f4cbd6f48009347083a002e216b9edd1` |

Save the originals under `local-notes/history`, verify those digests, then run the following commands. The first selects Blekingetrafiken, and the second retains all records on lines 1, 5 and 6 for the entire snapshot. It uses [the archive filter](../archive/freeze.py) with the three line labels from the PDF key. No departure time or match result affects this filtering.

```sh
python validation/archive/extract.py local-notes/history/sweden-20260724.zip local-notes/history/sweden-20260807.zip
python -m validation.first_departures.prepare --out local-notes/rebuilt
python -X utf8 -m validation.first_departures --check --root local-notes/rebuilt
```

Only the two small fixtures are included here. Each retained row was compared against the corresponding full agency slice. ZIP compression can differ across platforms.

| Fixture | Route IDs | Trips | Stop times | SHA-256 |
| --- | ---: | ---: | ---: | --- |
| [24 July](fixtures/blekinge-20260724.zip) | 14 | 2,711 | 68,277 | `c02a9f0915d5e2d0f1cb22954d80c0a3c2e3fbb175412d10c6ec8116a997ae18` |
| [7 August](fixtures/blekinge-20260807.zip) | 8 | 2,671 | 68,745 | `bf0c8501fc5c7c9995c72054f7b50f1a7acf74738128def33a3f0a8222cd62d8` |
