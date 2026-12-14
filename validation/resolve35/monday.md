# Which Mondays do the Hanöhus trips serve?

**14 December update.** A [dated planner check](PLANNER.md) lists the 21:07 on both December Mondays. The archive dates below cannot establish when that journey ran. The other two departures remain uncertain.

**All three printed journeys match trips scheduled on Thursday 3 and Monday 7 September 2026. Neither December Monday has evidence for those departures.** The checker must withhold both a warning and an unchanged result for 7 → 14 December. This finding explains a likely date restriction after the [original test](../holdout26/README.md) and [retest](../holdout26/RETEST.md). It contributes zero new December decisions.

## What the sources establish

The [printed grid, page 2](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf#page=2) groups the two Hanöhus columns under Monday and Thursday. [Page 5](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf#page=5) uses the abbreviated weekday heading for the 17:30 column from Sölvesborg. The [accessible text](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613_Tillganglig.pdf) repeats the calls on pages 6, 7 and 17. These pages give no explicit December dates for the three journeys. The period grid covers 10 August 2026 through 13 June 2027 and was updated on 3 November.

We checked two earlier Samtrafiken national editions. Each has exactly one trip at each of the three original stop and minute combinations across all lines. Each trip contains 24 ordered calls and permits boarding and alighting at the requested stops. The [dated evidence](monday.json) preserves the trip IDs, observed times and endpoint IDs from the 7 September edition.

| Case | Trip in both editions | First stop | Requested journey | Last stop |
| --- | --- | --- | --- | --- |
| H031 | `22580432000457` | Strandvallen 21:05 | Hanöhus 21:07 → Mjällby centrum 21:18 | Sölvesborg station 21:30 |
| H032 | `22580432000459` | Strandvallen 21:15 | Hanöhus 21:17 → Mjällby centrum 21:28 | Sölvesborg station 21:40 |
| H045 | `22580432000448` | Sölvesborg station 17:30 | Mjällby centrum 17:43 → Hanöhus 17:52 | Strandvallen 17:54 |

The first two trips also call at Hannetorp at 21:14 and 21:24. The 17:52 Hanöhus arrival is an intermediate call on the September trip. The regular printed grid and accessible version show only the portion up to Hanöhus or starting there. The additional section to or from Strandvallen is present in the September files.

Both editions use route `1258043200001`, public line 2. Service IDs differ by edition. The base calendar spans 1 September 2026 through 31 August 2027, but **all seven recurring weekday flags are zero**. Each file adds just two service dates for those trips, 3 and 7 September 2026. A calendar range containing December is insufficient.

[Blekingetrafiken describes extra line 2 buses for home games](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/smidigare-resa-till-strandvallen/). Mjällby AIF announced games at Strandvallen on [3 September](https://maif.se/2026/09/03/mjallby-aif-valkomnar-djurgardens-if-till-strandvallen/) and [7 September](https://maif.se/2026/09/07/matchdag-53/). The dates and endpoints support an event-service explanation. The club announcements do not establish which bus ran. The operator has not confirmed the reason these columns appear in the period grid. Other editions can have their own dates or reuse the same minutes.

## December checks

We searched every call at Hanöhus and Mjällby centrum before filtering by operator, line or service date. Each of the two complete national study files contains 219 calls in total at those stops. The regional edition also contains 219 calls across the four physical platforms. None lists any of the three departures, including at another second of the same minute. Counts describe source records across all services in an edition. They are not daily passenger counts or observations of bus movements. The three files share a publisher.

The [previous comparison](../holdout26/GAPS.md) lists the available nearby December services. Substituting a nearby service, reusing a September trip ID as an original December trip, or interpreting two missing times as a confirmed retention would give riders unsupported advice. The [frozen readings](../holdout26/READINGS.md), labels and denominators stay unchanged. For a fresh evaluation, resolve exception dates before labelling a weekday column.

## Reproduce the checks

These commands verify the published evidence, original labels and two committed extracts offline.

```sh
python -X utf8 -m unittest validation.resolve35.monday_test
python -X utf8 -m validation.resolve35.monday
```

To repeat the PDF check, place the [two operator files](../holdout26/printed.json) under `local-notes/holdout26` as `04Solvesborg-2-grid.pdf` and `04Solvesborg-2-text.pdf`. With a version of pypdf supporting layout extraction, run `python -X utf8 -m validation.resolve35.monday --pdf-dir local-notes/holdout26`. This checks both hashes, the weekday headings, each pair of cells in one column and the continuous journey text. A new operator edition requires a separate review.

For the full all-lines audit, download the five public files below to a private directory. Use the filenames shown in the example, or pass their paths directly. The [audit](monday.py) identifies each file by its SHA-256 digest, verifies the edition, checks stop identities and inspects every departure. It reads service exceptions, access rules, complete trip order and times from each September edition separately. No network request is made by the script.

| National or regional edition | Scope | SHA-256 |
| --- | --- | --- |
| [4 September](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/09/sweden-20260904.zip) | 275 calls, three matches on service `000317` | `ae629019adcca3bb24376e41bfffd4d881ab68882990597ad6d1b4f29e7d6738` |
| [7 September](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/09/sweden-20260907.zip) | 275 calls, three matches on service `000135` | `b34dfbeec27433cb46f96674a55c69e4d8a18f7aa4d9f4136b76ee9a0b27b3ab` |
| [25 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261125.zip) | 219 calls, zero matches | `1f77e660cbf1ca30f8b17efe5d9cdce5771e0b9d199ae6bd883bceb7089615c6` |
| [9 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261209.zip) | 219 calls, zero matches | `0cab5142567f86b00976c8fc9bcb3e0abba9e82a1a73447b1a093b71a26b8821` |
| [Regional 9 December](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) | 219 calls, zero matches | `a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341` |

```sh
python -X utf8 -m validation.resolve35.monday local-notes/sweden-20260904.zip local-notes/sweden-20260907.zip local-notes/sweden-20261125.zip local-notes/sweden-20261209.zip local-notes/mdb-3245-202612100118.zip
```

Timetable data from Samtrafiken via Trafiklab. See the [original archive method](../holdout26/README.md).
