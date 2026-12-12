# How well does the check travel to another town?

**The boarding check still needs human review.** On lines 122 and 154 it identified 15 of 16 changed minutes after resolving two printed names. In the new Karlshamn sample, all 25 queries were initially unresolved. Verifying station names made seven decisions possible. The other 18 remain under review.

Select **Historical accuracy → New tests**. Inspect the first test followed by the same departure in the retest. Download the three groups together, with dates, archive editions, original PDF links, page references and case outcomes. The first run remains intact. These are scheduled journeys, with no passenger tracking, live bus data or notifications.

![A journey ending in two separate timetable records at Stora vägen](../../examples/Stations-en.png)

[Swedish phone example](../../examples/Stations-sv.png) · [Frozen sampling plan](PLAN.md) · [Source readings](NOTES.md) · [Station evidence](STOPS.md) · [First results](result.json) · [Station retest](reconciled.json)

## Interpreting the counts

| Sample | Changed times found | Retained, correctly quiet | Held | Unavailable | Decisions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lines 122 and 154, [first test](../boarding/confirmation/README.md) | 5 / 16 | — | 1 | 10 | 5 / 16 |
| Same cases, verified names | 15 / 16 | — | 1 | 0 | 15 / 16 |
| Karlshamn, first test | 0 / 12 | 0 / 13 | 0 | 25 | 0 / 25 |
| Same Karlshamn cases, station retest | 1 / 12 | 6 / 13 | 18 | 0 | 7 / 25 |

The regional test has no retained times, so it cannot estimate false warnings. Only six of the 13 retained examples in the new town received a quiet decision. The others received no decision. Neither retest produced a false warning or wrongly labelled a change as quiet. These small, selected samples do not establish reliability on other lines. The two rows for each group are repeated measurements on the same labels. Do not count them as separate observations.

### What the checker cannot resolve

- Eleven journeys end where another record starts at the same second. Five are at Stora vägen and six at Mörrum Bygatan. No [explicit in-seat evidence](../../engine/THROUGH.md) links those trip records. The engine cannot infer permission to stay aboard from coincident times.
- Four departures have a record at the selected time that lacks the full ordered stop pair. Two have no clear direct alternative within the two-hour window. One festival night boarding on line 600 lacks reliable boarding or alighting evidence.
- The separate first-departure diagnostic agreed with 24 of 50 printed clocks after station verification. It asks for the first scheduled option at or after a threshold. A different first option can coexist with the original minute.

The missing in-seat evidence was also checked in the **original national files before filtering**. All 161,187 transfer rows in the 15 July edition and all 136,603 in the 9 December edition used transfer type 2. Neither edition included a type 4 link. The local extracts therefore have no such links to preserve. Missing evidence cannot tell us whether riders actually had to change buses.

The [follow-up investigation](../continuity/README.md) examines all eleven split journeys with two additional national editions and a December regional file. The old boarding minute disappears in eight cases and remains listed in three. The investigation also identifies three one-minute discrepancies. These are separate observations about individual stops. All eleven full journeys remain held.

The [remaining seven cases](../continuity/OTHER.md) include six meetings between lines 2 and 1 at City Gross with zero time to change. The ordinary minimum is five minutes. In the last case the timetable lists 23:50 at Ronneby, while the July archive allows alighting only. These observations explain the holds without changing any scores.

### Why stop identity now works on these cases

A [reviewed registry](../../src/stopIdentity.ts) scopes each published shorthand or rename to one operator, line, ordered counterpart and named stop IDs. Each edition must independently show the expected order of stops. A competing name or changed ID prevents substitution. No global fuzzy matching, time-based guess or nearest-coordinate guess is used. IDs refer to stop areas in the archive and do not identify a specific boarding platform.

The [line 154 investigation](../boarding/confirmation/README.md) distinguishes a bus stop near a church from a separate ferry landing. The six-stop sequence is required in the requested direction in both editions. The same 16 original cases were replayed with that mapping. On line 122 the 23:05 example remains unresolved.

The Karlshamn labels and initial rule set were fixed in `f6f9977`. The [first run](result.json) at `4abbeff` retained all failures. We investigated the source IDs and stop order subsequently. The [station study](STOPS.md) documents the different July and December spellings, identical coordinates and exact identity restrictions. [The later run](reconciled.json) is a retest. A positive retest does not validate generalisation to unseen names.

## Reproduce the checks

Run from the repository root with Node 22.13+ and Python 3.11+. Standard builds run the frozen boarding study and the new checks before building the interface.

```sh
npm run boarding
npm run extension
npm run check
```

The [replay](__main__.py) verifies the frozen [PDF evidence key](labels.json) and timetable archives. Only the agency, line, dates, locations and old departure enter the TypeScript query. Case labels and thresholds are used separately for scoring. The initial evaluation uses the identity rules available before the station review. It preserves the same report rows and dates for the comparison with the current checker. Both the original and revised outputs must match in full. To save a new station retest for investigation use `python -X utf8 -m validation.extension --output local-notes/stations.json`.

## Inputs

These [GTFS Sverige 2 archives](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) come from Samtrafiken under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The PDF references are separate operator publications. The two days between the file edition and service date allow comparison with a prior publication. The sources can share upstream data.

| National file | SHA-256 |
| --- | --- |
| [sweden-20260715.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260715.zip) | `f5f581697a899642c159127ef93bfe5f2dd7ff8817183bd633381ef9b92a7707` |
| [sweden-20261209.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261209.zip) | `0cab5142567f86b00976c8fc9bcb3e0abba9e82a1a73447b1a093b71a26b8821` |

| All Blekingetrafiken routes with public labels 1, 2 and 600 | SHA-256 |
| --- | --- |
| [blekinge-20260715.zip](fixtures/blekinge-20260715.zip) | `a4753ce7a099cae16086e948a8969118560dbd1f110d7b32e090ac406da2c9f0` |
| [blekinge-20261209.zip](fixtures/blekinge-20261209.zip) | `e23bbb6ae51981778fc968e82aadf3e5b84059eb1bada066ac5dc45a3ae5d3a4` |

To rebuild independently, place the two original files under `local-notes/history`, verify their digests, then run in PowerShell. These extracts include other towns sharing the line numbers and all dates. No record is selected by an expected result.

```powershell
python -m validation.archive.extract local-notes/history/sweden-20260715.zip local-notes/history/sweden-20261209.zip
@'
from collections import Counter
from csv import DictReader
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify

root = Path("local-notes/history")
target = root / "rebuilt" / "extension"

for stamp in SNAPSHOTS["extension"]:
    with ZipFile(root / f"sweden-{stamp}.zip") as source, source.open("transfers.txt") as stream:
        rows = DictReader(TextIOWrapper(stream, encoding="utf-8-sig"))
        print(stamp, Counter(row["transfer_type"] for row in rows))
    freeze(stamp, root, target, labels={"1", "2", "600"})
verify(target, SNAPSHOTS["extension"])
'@ | python -
```
