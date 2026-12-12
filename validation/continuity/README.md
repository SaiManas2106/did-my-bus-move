# Can you stay aboard when two records meet?

**The timetable shows one journey. Permission to stay aboard is still unconfirmed for all 11 July departures.** We can answer a narrower question at Karlshamns resecentrum. For eight of these departures the later national schedule has no regular pickup at that minute on the same line in either direction. Three minutes still have a pickup. These observations leave the [earlier result of 7 decisions in 25 cases](../extension/README.md) unchanged.

In the local app open **Historical accuracy → New tests → Karlshamn · Retest → Review split journeys**. Select **PDF and archive differ** to find the three discrepancies. Choose **Compare the printed times** and expand a source record for the trip IDs, transfer rule and December regional platform. Use **All 11 reviews** to download the evidence independently of the original evaluation.

![Printed and archived clocks for line 2 at Mörrum Bygatan](../../examples/Split-en.png)

[Swedish phone example](../../examples/Split-sv.png) · [Results and sources](review.json) · [Printed readings](printed.json) · [Transfer rules](transfers.json) · [Regional observations](regional.json) · [The other seven held journeys](OTHER.md)

## What if you changed buses?

Open [the ordinary transfer review](CONNECTIONS.md) for a separate check on the 22 split listings for 11 December and the six City Gross examples. For each, the two national editions agree on a later departure that allows the minimum time for an ordinary change. Regional times are approximate. These possibilities cannot confirm the original through rides.

## What changed at the boarding stop?

All departures start at Karlshamns resecentrum. Line 1 goes to Svängsta centrum and line 2 to Mörrum Stationsvägen. The dates are **Friday 17 July 2026** during Östersjöfestivalen and **Friday 11 December 2026** under the regular timetable. December times are the closest printed departures strictly before and after the original time. A separate column shows whether the old minute is still listed. None of these alternatives establishes a replacement vehicle.

| Case | Line | July | December earlier | Same minute | December later |
| --- | ---: | --- | --- | --- | --- |
| S07 | 1 | 07:23 | 06:52 | 07:23 | 07:53 |
| S08 | 1 | 09:23 | 08:53 | 09:23 | 09:53 |
| S09 | 1 | 12:23 | 11:53 | 12:23 | 12:53 |
| S11 | 1 | 17:30 | 17:08 | Absent | 17:37 |
| S12 | 1 | 20:00 | 19:37 | Absent | 20:07 |
| S19 | 2 | 07:05 | 06:56 | Absent | 07:26 |
| S20 | 2 | 09:05 | 08:56 | Absent | 09:26 |
| S21 | 2 | 12:03 | 11:56 | Absent | 12:26 |
| S22 | 2 | 15:03 | 14:56 | Absent | 15:18 |
| S23 | 2 | 17:03 | 16:56 | Absent | 17:26 |
| S24 | 2 | 20:07 | 20:00 | Absent | 20:30 |

**Two traps for a time-only search.** In December a line 1 bus ends its journey at 20:00 (S12) and a line 2 bus ends its journey at 07:05 (S19). Neither is a boarding. At 15:12 on line 2, the short service to Kreativum misses the destination. The 15:18 express reaches it.

The [stop check](../../src/stopTime.ts) runs only after a held earlier split with verified stop identity. It looks at all directions on the selected operator, line and service dates. It requires a single original pickup, reliable source coverage and regular service at the stop in both files. Multiple pickups at the selected minute, restricted access, unresolved conflicts or an overlapping estimated time can suppress the note. No direction or destination is inferred from a remaining pickup. A hold cannot be saved as a verified journey or used for an alert.

## What the sources establish

**Operator publications.** For each July example the grid puts the endpoints in one column and the accessible edition presents a single journey. Neither gives explicit instructions about staying aboard at the junction. The two formats have one publisher. The [source log](../extension/NOTES.md) and [key](../extension/labels.json) include the URLs, page references and hashes. The 36 [readings](printed.json) give departure, intermediate departure, destination arrival and accessible page, with the original July journey first and December options in time order. The grid for July covers Wednesday to Friday and the accessible weekday heading includes Friday too.

**Three one-minute differences** appear when comparing the original column with the national records. Both pairs of national editions reproduce them. The other 33 sampled sequences agree at these three timepoints. No tolerance was applied. A difference cannot identify which clock was operationally correct.

| Case | Clock | Operator PDF | National archive |
| --- | --- | --- | --- |
| S12 | Svängsta centrum arrival | [20:31, p. 41](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/stadsbuss_03karlshamn_1_260714_260719_tillganglig.pdf#page=41) | 20:32 |
| S21 | Mörrum Bygatan departure | [12:30, p. 29](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/stadsbuss_03karlshamn_2_260714_260719_tillganglig.pdf#page=29) | 12:31 |
| S22 | Mörrum Bygatan departure | [15:30, p. 31](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/stadsbuss_03karlshamn_2_260714_260719_tillganglig.pdf#page=31) | 15:31 |

**National archives.** The [trace](trace.py) starts from a unique regular pickup. It reads a single ordered record when possible. Otherwise it requires a unique incoming and outgoing record at the same stop and second, then reads the onward record up to the destination. It rejects a revisit to the junction before the destination. The line 2 December loop returns to Mörrums kyrka after the destination. A trace describes the source rows only. The [production checker](../../engine/THROUGH.md) requires an explicit in-seat link to confirm a ride across two records.

| Sample | Two records meeting at the same second | Generic minimum for a transfer | Single record |
| --- | --- | --- | ---: |
| July line 1 | 5 at Stora vägen | 0 min | 0 |
| July line 2 | 6 at Mörrum Bygatan | 0 min | 0 |
| December line 1 | 11 at Stora vägen | 5 min | 2 |
| December line 2 | 11 at Mörrums kyrka | 3 min | 1 |

All four national files have only type 2 transfer rows. The three relevant generic rules have no trip IDs. The 22 December splits allow zero minutes, below the ordinary connection minimum. July's zero minimum also gives no assurance that riders can stay on board. [GTFS Schedule](https://gtfs.org/documentation/schedule/reference/#linked-trips) defines type 4 for explicit in-seat transfers. [Trafiklab's data guide](https://www.trafiklab.se/api/gtfs-datasets/overview/static-data/) explains transfer times and approximate calls. Neither matching clocks nor matching platforms establishes the missing permission.

**Regional comparison.** The [public Blekingetrafiken feed listing](https://mobilitydatabase.org/feeds/gtfs/mdb-3245) provided a [copy captured on 10 December](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) with feed version 9 December. Its SHA-256 is `a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341`. The [regional audit](regional.py) selects applicable trips by calendar, route, departure and permitted pickup. It compares all 25 December readings and confirms the same trip IDs, clock sequences and record counts. Both sides of the 22 splits share a platform. All sampled regional boarding, intermediate and arrival times have `timepoint=0`, meaning approximate or interpolated. The 189 regional transfer rows use type 1, with no type 4. We did not obtain a July regional edition. Its observations remain null. Samtrafiken supplies both feeds, so this is a consistency check with shared upstream data.

## Reproduce the result

Run `npm run continuity` to recreate both national comparisons, exercise the production checker, validate the frozen evidence and compare the result with [review.json](review.json). The script uses the project's Node and Python runtimes and no network. Run `npm run check` to include synthetic cases, browser checks and the rest of the study. A new review can be written separately with `python -X utf8 -m validation.continuity --output local-notes/review.json`.

The first replay uses the [two previous fixtures](../extension/README.md#inputs). The second uses all Blekingetrafiken trips with public numbers 1 or 2 from two adjacent [GTFS Sverige 2 editions](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The dates in the filenames identify editions. They do not prove availability before a specific departure.

| Source | SHA-256 |
| --- | --- |
| [sweden-20260716.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260716.zip) | `aacd9ce78555e5da355223b094513cc2ae22921578220e8624efb10d8dffe4f6` |
| [sweden-20261210.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip) | `ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d` |
| [blekinge-20260716.zip](fixtures/blekinge-20260716.zip) | `0dcc54d3a1281299a331399279aedb4651307849efafd4a929f641bb2fcbbf82` |
| [blekinge-20261210.zip](fixtures/blekinge-20261210.zip) | `a5ac4a08dab2927205cb94596b8f77d55669c08fb919b3b4e3efa6e6ba5bedba` |

For an independent source check place the national files dated 15 and 16 July and 9 and 10 December under `local-notes/history`. Save the regional copy as `local-notes/extension/region-20261209.zip`. Run these PowerShell commands from the repository root.

```powershell
python -X utf8 -m validation.continuity.transfers --directory local-notes/history --check
python -X utf8 -m validation.continuity.regional --directory local-notes/extension --check
python -m validation.archive.extract local-notes/history/sweden-20260716.zip local-notes/history/sweden-20261210.zip --out local-notes/rebuilt/agency
@'
from pathlib import Path
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify

root = Path("local-notes/rebuilt")
for stamp in SNAPSHOTS["continuity"]:
    freeze(stamp, root / "agency", root / "continuity", labels={"1", "2"})
verify(root / "continuity", SNAPSHOTS["continuity"])
'@ | python -
```

This investigation followed inspection of the original failures. The same 11 cases underlie each edition comparison. The additional 25 printed options are supporting records. None should be pooled with unseen accuracy samples. No live operations, rider demand or passenger outcomes were measured.
