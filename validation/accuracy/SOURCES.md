# Rebuilding the timetable accuracy fixtures

The offline checks use small subsets of planned services from [Samtrafiken’s historical archive](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/). [Trafiklab’s GTFS Sverige 2 documentation](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) identifies the archive and the [CC0 1.0 terms](https://creativecommons.org/publicdomain/zero/1.0/) for the GTFS data. The operator’s timetable PDFs are separate evidence. Their URLs and file hashes are recorded with the expected departures. The builder never reads the PDFs, expected times or comparison results.

## National inputs

The date in each filename is the feed version. Each ZIP can describe many travel dates. The linked SHA-256 records identify the exact national files used for this project.

| National ZIP | Recorded SHA-256 |
| --- | --- |
| [sweden-20260724.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260724.zip) | [July and August originals](../first_departures/README.md#rebuilding-the-fixtures) |
| [sweden-20260807.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/08/sweden-20260807.zip) | [July and August originals](../first_departures/README.md#rebuilding-the-fixtures) |
| [sweden-20261210.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip) | [December originals](../archive/SOURCES.md#download-and-extract) |

Use Python 3.11 or newer. Run the PowerShell commands below from the repository root. The download step skips existing files. Compare the hashes with the records above before extracting. Stop on a mismatch.

```powershell
New-Item -ItemType Directory -Force -Path local-notes/history
$archive = 'https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026'
$files = foreach ($stamp in '20260724', '20260807', '20261210') {
    $month = $stamp.Substring(4, 2)
    $file = "local-notes/history/sweden-$stamp.zip"
    if (-not (Test-Path -LiteralPath $file)) {
        Invoke-WebRequest -Uri "$archive/$month/sweden-$stamp.zip" -OutFile $file
    }
    $file
}
Get-FileHash -Algorithm SHA256 -LiteralPath $files | Format-List
```

## Full agency slices

[The extractor](../archive/extract.py) selects Blekingetrafiken, agency 258. It writes one `blekinge-YYYYMMDD.zip` per input into `local-notes/history`. Keep the national files and these full agency slices out of Git.

```powershell
python validation/archive/extract.py local-notes/history/sweden-20260724.zip local-notes/history/sweden-20260807.zip local-notes/history/sweden-20261210.zip
```

## Route subsets

All three builders use [the same filter](../archive/freeze.py). It keeps every route ID with a selected `route_short_name`, the full journeys, stop times, referenced stops, calendars and exceptions across the whole snapshot, plus agency and feed metadata. Keep the output directories separate because different selections share filenames.

| Distributed directory | Feed versions | Public lines |
| --- | --- | --- |
| [Accuracy](fixtures/) | 24 July, 7 August and 10 December 2026 | 2, 3, 4 |
| [First departures](../first_departures/fixtures/) | 24 July and 7 August 2026 | 1, 5, 6 |

These commands produce local comparison copies.

```powershell
python -m validation.accuracy.prepare --out local-notes/rebuilt/accuracy
python -m validation.first_departures.prepare --out local-notes/rebuilt/first_departures
Get-ChildItem -Path local-notes/rebuilt -Recurse -Filter "blekinge-*.zip" | Get-FileHash -Algorithm SHA256 | Format-List
```

[The accuracy builder](prepare.py) accepts `--local` for the input directory, defaulting to `local-notes/history`. It checks every available national original against its recorded SHA-256 before building. If an original is absent the builder reports that verification was skipped and uses the existing agency slice. To establish provenance from scratch, extract the full slices again from verified originals. Omitting `--out` rewrites the three accuracy fixtures in this directory.

Compare the rebuilt hashes with [the distributed fixture hashes](../integrity.py) for the corresponding suite and date. Run `python -m validation.integrity` to verify the checked-in copies. ZIP compression libraries can differ across machines. If a rebuilt digest differs, compare the uncompressed CSV files before drawing conclusions.
