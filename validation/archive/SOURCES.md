# Reproducing the Blekinge archive slices

These snapshots contain **planned services**. They let us compare two travel dates within one snapshot, or check how two snapshots describe the same travel date. A difference between snapshots can be a correction or a gap in coverage. It does not by itself establish a change to the service riders received.

[Trafiklab’s GTFS Sverige 2 documentation](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) identifies Samtrafiken’s historical archive and the CC0 1.0 terms. The [December directory](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/) offered these historical ZIPs without a key on 12 December 2026. They are nationwide GTFS Sverige 2 files. The offline replay uses the included slices. The optional [monitor](../../MONITOR.md) retrieves the newest available archive and filters it locally.

## Offline replay inputs

The five small [fixtures](fixtures/) contain selected Blekingetrafiken lines from these CC0 1.0 snapshots. They are ready for offline tests. Only regeneration requires the national data and full agency slices described below. Those larger files stay outside version control under `local-notes/history`.

[The fixture builder](freeze.py) filters by the exact value of `route_short_name`. For October 2024 it selects 2, 6, 7, 8, 154, 172, 250, 256 and 320. For December 2026 it selects 1, 5, 150, 600, 630 and 682. It keeps every route ID sharing those labels, all corresponding journeys and calls, referenced stops, full service calendars and exceptions, agency details and feed metadata. No trip is selected by departure time, comparison result or service day.

After extracting both pairs of full agency slices and the additional 21 October snapshot, run this from the repository root to reproduce the fixtures.

```powershell
python validation/archive/freeze.py
```

By default this rewrites the five files under `validation/archive/fixtures`. Supply `--out local-notes/rebuilt` to compare a fresh build with the stored files. The SHA-256 values below identify the distributed ZIPs. A different compression library can produce a different ZIP digest even with identical CSV contents.

| Fixture | Route IDs | Trips | Stop times | Stops | SHA-256 |
| --- | ---: | ---: | ---: | ---: | --- |
| [blekinge-20241009.zip](fixtures/blekinge-20241009.zip) | 13 | 1,126 | 23,000 | 374 | `42e3a6ffeaf3ad1f11e84595a28ec5b5230f89b25dd0e790737a01538eb8f71a` |
| [blekinge-20241017.zip](fixtures/blekinge-20241017.zip) | 13 | 1,126 | 23,000 | 374 | `1d60d6a4e392fad08bff3c9488a5f72972a806e362d23aaed0bc0332f07c7ad5` |
| [blekinge-20241021.zip](fixtures/blekinge-20241021.zip) (secondary check) | 13 | 1,126 | 23,000 | 374 | `3bdb434be0dd6f21309bf683971c742361d69cb2f5736ec46ead6463cf79e383` |
| [blekinge-20261203.zip](fixtures/blekinge-20261203.zip) | 21 | 3,228 | 86,621 | 242 | `9574b61e7d2af48317cf9e7abf838dfcff99d51780e8f9804c2eb396c35f95ce` |
| [blekinge-20261210.zip](fixtures/blekinge-20261210.zip) | 21 | 3,230 | 86,433 | 242 | `7b9b7d1365d183da6b66b9c8ea7c0138a78b061e6a6fa50a515fee1ef75513c6` |

All eight tables in each fixture were checked against the corresponding full agency slice. These counts describe the selected lines across the whole snapshot. They are distinct from the totals for all Blekingetrafiken routes below.

## Download and extract

Use Python 3.11 or newer. From the repository root in PowerShell, download the two original files into the ignored `local-notes/history` directory. The combined download is about 142 MB. The largest CSV in each archive expands to more than 500 MB and is processed sequentially.

```powershell
New-Item -ItemType Directory -Force -Path local-notes/history
$archive = 'https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12'
Invoke-WebRequest -Uri "$archive/sweden-20261203.zip" -OutFile local-notes/history/sweden-20261203.zip
Invoke-WebRequest -Uri "$archive/sweden-20261210.zip" -OutFile local-notes/history/sweden-20261210.zip
Get-FileHash -Algorithm SHA256 -Path local-notes/history/sweden-20261203.zip,local-notes/history/sweden-20261210.zip | Format-List
```

Check the original ZIPs against the observed SHA-256 digests before reproducing results.

| Snapshot from `feed_info.txt` | Original ZIP | SHA-256 |
| --- | --- | --- |
| 3 December 2026 | [sweden-20261203.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip) | `522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7` |
| 10 December 2026 | [sweden-20261210.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip) | `ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d` |

```powershell
python validation/archive/extract.py local-notes/history/sweden-20261203.zip local-notes/history/sweden-20261210.zip
```

[The extractor](extract.py) uses the Python standard library. It selects Blekingetrafiken (`agency_id=258`), its routes and trips, every associated stop time, the referenced stops and service calendars, and the original feed metadata. It preserves identifiers, times and field values, including leading zeroes. It omits transfer rules. Use the slices for comparing departures only. It rewrites derived ZIPs of the same name under `local-notes/history` unless an alternate directory is supplied through `--out`.

| Slice | Route IDs | Trip IDs | Stops | First and last dates with any agency service |
| --- | ---: | ---: | ---: | --- |
| `blekinge-20261203.zip` | 89 | 9,387 | 957 | 29 November 2026 – 23 February 2027 |
| `blekinge-20261210.zip` | 89 | 9,364 | 957 | 7 December 2026 – 1 March 2027 |

The counts include all 84 bus route IDs (type 700) and five water transport route IDs (type 1000). Multiple route IDs can share a public line number. Neither snapshot supplies `direction_id`. Use the ordered stops to identify the journey. Both extracts list zeroes for all weekday flags in `calendar.txt`, with service dates explicitly added in `calendar_dates.txt`.

## Independent checks on the raw rows

The observations below come from joining trip, stop and service records directly in the extracted CSVs. They test consistency with the documented December pilot. They do not measure performance on a previously unseen release.

| Comparison in December 2026 | Observation |
| --- | --- |
| Saturday 12 vs Saturday 19, in each snapshot | Bus 150 from Kallinge torg to Bergåsa station changes from 06:08–06:51 to 06:00–06:43. The earlier 05:25 departure appears on both dates. |
| Saturday 12 vs Saturday 19, in each snapshot | On line 1 from Lyckeby Slottsbacken to Saltö, 05:16–05:48 appears on the 19th. The 05:51 journey remains on both Saturdays. |
| Monday 7 vs Monday 14, **10 December snapshot** | Bus 600 from Ronneby Resecentrum to Karlskrona Kungsplan changes from 05:30–06:01 to 05:28–05:59. The planner uses the name Kungsplan Karlskrona centrum. |
| Monday 7, **3 vs 10 December snapshots** | The earlier file has zero active 600 trips on that date across both directions. The later one has 44. Both files show 44 on Monday 14. Treat the earlier gap as a reason to check coverage before inferring an added service. |

Keep the feed version, archive modification time, service date and observation time distinct. The directory showed modification dates of 4 and 12 December for the two files. These observations cannot establish the date when a specific change first became available to passengers.

## Separate October 2024 archive pair

The [October directory](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2024/10/) provided two additional snapshots for a separate historical evaluation. The archive showed modification dates of 10 and 18 October, respectively. Both use the same national format and agency identifier as the December snapshots. Run the same extractor without changing its filters. Route and trip counts below describe the inputs only.

```powershell
New-Item -ItemType Directory -Force -Path local-notes/history
$archive = 'https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2024/10'
Invoke-WebRequest -Uri "$archive/sweden-20241009.zip" -OutFile local-notes/history/sweden-20241009.zip
Invoke-WebRequest -Uri "$archive/sweden-20241017.zip" -OutFile local-notes/history/sweden-20241017.zip
Get-FileHash -Algorithm SHA256 -Path local-notes/history/sweden-20241009.zip,local-notes/history/sweden-20241017.zip | Format-List
```

| Original ZIP | SHA-256 |
| --- | --- |
| [sweden-20241009.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2024/10/sweden-20241009.zip) | `9133f0ec91a9d93635ea173763edc232991cfa6c5187a2e87af59b9c96561e79` |
| [sweden-20241017.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2024/10/sweden-20241017.zip) | `a5cd5fc4d8834c79f98be96040e3ce930d361f81d291096ec36efeb2ae184a7b` |

```powershell
python validation/archive/extract.py local-notes/history/sweden-20241009.zip local-notes/history/sweden-20241017.zip
```

| Slice | Route IDs | Trip IDs | Stops |
| --- | ---: | ---: | ---: |
| `blekinge-20241009.zip` | 65 | 3,281 | 992 |
| `blekinge-20241017.zip` | 65 | 3,281 | 992 |

## Secondary check from the October 2024 launch date

The original 9 and 17 October snapshots both predate [the 21 October timetable change](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/bussnyheter-21-oktober/). After reviewing that comparison, we added a third snapshot to check whether the results depend on the chosen feed version. Its `feed_version` is 21 October, the launch date itself, and the archive shows a modification date of 22 October. This is a separate retrospective check. Keep its results separate from the original prelaunch comparison and any claims about advance notice.

Download [sweden-20241021.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2024/10/sweden-20241021.zip) and check its SHA-256 digest against `0acd6d31fa95bac8d68e14417fecbc7bc52b24e20f68729db07f2a13d573fcb7` before extracting it.

```powershell
Invoke-WebRequest -Uri 'https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2024/10/sweden-20241021.zip' -OutFile local-notes/history/sweden-20241021.zip
Get-FileHash -Algorithm SHA256 -Path local-notes/history/sweden-20241021.zip | Format-List
python validation/archive/extract.py local-notes/history/sweden-20241021.zip
```

The full agency slice contains 65 route IDs, 3,281 trips and 992 stops. The smaller fixture uses exactly the same nine line labels as the 9 and 17 October files.
