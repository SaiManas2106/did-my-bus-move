# Why all 93 Karlskrona line 8 questions remain open

The [operator readings](URBAN_READINGS.md) show 47 daytime journeys on Saturday 19 December 2026. **Both December archive editions used in this study list zero daytime journeys for line 8 on that date.** They include two journeys from Karlskrona centrum at 23:55 and 25:55 on that service day. Both are outside the 05:00–22:59 study window. Neither calls at Sjukhuset huvudentrén. The two archive slices dated 3 and 10 December in `validation/archive` omit both line numbers entirely, so they cannot confirm or contradict this finding.

The [operator's traffic information](https://www.blekingetrafiken.se/reseinformation/trafikinformation/) on 14 December described a diversion during the Ekorrvägen closure from 9 November, including a skipped Kyrkogården stop. It anticipated reopening on 17 December. This provides context for the timing of the gap. It cannot confirm when the road reopened or explain the missing records.

The [dated travel planner check](HASTO.md) returned a direct journey from Hästö at 12:30 to Sjukhuset huvudentrén at 12:35 on 19 December. This is positive evidence against treating the archive gap as a cancellation. A few dated examples cannot verify an entire day's service.

A [full follow-up](DAYTIME.md) then checked both directions on 19 December. Twelve grouped planner queries returned all 47 direct journeys and accounted for every original minute on the 93 questions. On 26 December the two archive slices and printed schedule agree on 56 retained and 37 absent minutes. The 19 December input still fails the archive requirement, so none of these observations changes either automatic score.

## Where the records diverge

The table counts trips starting in the study window on each service date. Each entry is common to every edition in the indicated group. These are scheduled journeys in the files. A zero does not establish that service was cancelled.

| December service date | Line 7, all six editions | Line 8, November editions | Line 8, December editions |
| --- | ---: | ---: | ---: |
| 16 | 54 | 55 | 55 |
| 17 | 54 | 55 | 0 |
| 18 | 54 | 55 | 0 |
| 19 | 47 | 47 | 0 |
| 20 | 28 | 28 | 0 |
| 21 | 54 | 55 | 55 |
| 26 | 28 | 28 | 28 |

The gap is specific to the line 8 daytime records in this comparison. The line 7 timetable continues to show service. Its trips on the two study dates cover Långö and Karlskrona centrum. None reaches Hästö, Sjukhuset huvudentrén or Kyrkogården. A printed onward connection to line 8 supplies no missing dated stops.

The four November editions include daytime line 8 trips on 19 December via **Skogsvägen Karlskrona**. Their paths skip **Kyrkogården**. These are different stops. The older data support only 47 of the 93 original boarding questions, and newer records disagree on that service day. Nothing here resolves why the published feeds differ. The investigation cannot safely replace the missing timetable with an older edition or another Saturday.

## Separate check of the 12 December release

The [12 December national archive](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261212.zip) also shows **zero daytime line 8 starts on each of 17–20 December**, with 55 on 16 December and 55 on 21 December. The comparison used a fresh extraction of all 89 Blekingetrafiken routes. Both lines match the December editions in the table for each sampled day's start counts and for every journey path and time on 19 and 26 December. The 19 December file still lists only the two night starts on line 8. This later check adds no decisions.

To reproduce it, pass the full national ZIP with SHA-256 `a57e94feb7da7c9b0a42ecbe1afb692b844492448a4e16f74171ba9d34803d74`. The command verifies the digest before extracting the agency in a temporary directory. It leaves the original study files untouched.

```sh
python -X utf8 -m validation.scale.eight --check --latest local-notes/sweden-20261212.zip
```

## What can be checked on 26 December

All six editions have the same 28 line 8 trips that day, including the same intermediate calls, times and access. Their direct boarding minutes agree with the operator's two PDF formats. The table counts the original printed questions and their appearance in the later schedule. These counts give no accuracy credit or permission for passenger alerts.

| Directed pair | Original questions | 19 Dec in November files | 19 Dec in December files | 26 Dec listed | 26 Dec unlisted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hästö → Sjukhuset huvudentrén | 24 | 24 | 0 | 14 | 10 |
| Sjukhuset huvudentrén → Hästö | 23 | 23 | 0 | 14 | 9 |
| Kyrkogården → Sjukhuset huvudentrén | 23 | 0 | 0 | 14 | 9 |
| Karlskrona centrum → Kyrkogården | 23 | 0 | 0 | 14 | 9 |
| **Total** | **93** | **47** | **0** | **56** | **37** |

On the 08:08 from Karlskrona centrum the file shows Kyrkogården at 08:15, Sjukhuset huvudentrén at 08:16, and Kyrkogården again at 08:17. Only the first Kyrkogården visit precedes the hospital. For the trip from the centre to Kyrkogården both visits establish a destination, with just one boarding at 08:08. The diagnostic preserves each physical call and never counts a boarding minute twice.

## Reproduction

Run these commands from the repository root.

```sh
python -X utf8 -m validation.scale.eight --check
python -X utf8 -m unittest validation.scale.test_eight
```

The [diagnostic](eight.py) checks the authenticated December slices and [operator readings](urban.json), and replays the hash-locked November projection in [eight.json](eight.json). Each path stores the line number, ordered stop IDs, names, minute offsets and all start times in service-day minutes. The extractor accepts only exact ordered times and regular access on the study dates. It requires the complete projections within each edition group to match, independent of trip IDs and input order. The operator timetable and multiple feed editions may share underlying data.

To verify the earlier projection from source, obtain the four [GTFS Sverige 2 archives](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/) and verify the SHA-256 values below. The full national downloads stay outside the repository. The December sources are documented in the [larger study](README.md).

| National archive | SHA-256 |
| --- | --- |
| [9 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261109.zip) | `056a126ebbb51a1423b3cd9c967483fd3c7a141ae8fa92cfc2ad1e1135f339bf` |
| [10 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261110.zip) | `85622d1e58f81b366e6c4efb3924b84dec1b2d9d4fd681022d63e16ed580c7b1` |
| [17 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261117.zip) | `910fe7366a7d300b73606466c1c087d966b02840520fb30071844751e5ce58e0` |
| [18 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261118.zip) | `414255eac2bf8760272276ff07268a132938e4dd4e488625317da8f4a411979a` |

```sh
python -X utf8 -m validation.archive.extract sweden-20261109.zip sweden-20261110.zip sweden-20261117.zip sweden-20261118.zip --out local-notes/eight
python -X utf8 -m validation.scale.eight --check --november local-notes/eight
```

The second command checks the four agency files by their SHA-256 values and regenerates the November projection before comparing every field. The first score and retest are unchanged. The advice policy withholds otherwise decisive line 8 results for the daytime gap, including alternatives.
