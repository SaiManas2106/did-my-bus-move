# Regional confirmation evidence

This is the first run. The [retest with verified names](../../extension/README.md) found 15 of the same 16 changes. The counts below preserve the original failures.

The checker detected **5 of 16** changes in the printed timetables for Friday 31 July and Friday 14 August 2026. It held one departure for review and could not resolve the stop names for ten others. All 16 original boarding minutes were absent in August. With no retained examples, this sample cannot estimate a false-warning rate.

The [selection notes](../CONFIRM.md) explain the two routes and repeated search times. The [frozen key](../confirm.json) records the PDF pages and labels. The [recorded results](../result.json) list V01–V16 under `verification`. The score asks whether the old boarding minute still serves the destination. Comparing each file's first option after a threshold is a separate check.

## Line 122 · Torhamn and Jämjö Parkvägen

**V01.** The [July timetable](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_122_260729_260801.pdf#page=1) lists 16:34 as the first Torhamn departure after 07:00. The archive also lists a 10:06 departure arriving at Jämjö Parkvägen at 10:25. Trip `22587122010004` runs under service `000114`, explicitly added for 31 July in `calendar_dates.txt`. The archive contains the printed 16:34 journey too. Its boarding minute disappears in August, so V01 counts as detected despite the first-option discrepancy.

**V03–V05.** The [August timetable](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_122_260810_270613.pdf#page=3) shows buses continuing as line 122 at Jämjö Parkvägen. Each printed time matches a line 2 arrival with drop-off only in the full agency archive. The line 122 boarding follows later at the same stop, ID `740010723`.

| Case | Printed time and line 2 arrival | Archived line 122 departure | Torhamn arrival in both sources |
| --- | --- | --- | --- |
| V03 | 08:07 | 08:10 | 08:38 |
| V04 | 12:27 | 12:34 | 12:50 |
| V05 | 17:14 | 17:15 | 17:31 |

This pattern suggests different timing conventions where lines change. The records cannot establish whether passengers could stay aboard or which minute applied on the street. The regional extracts contain only lines 122 and 154. Checking line 2 requires the full agency source.

**V06.** The [July grid](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_122_260729_260801.pdf#page=3) lists 23:05 from Jämjö Parkvägen to Torhamn. The August grid has no qualifying departure after 20:00. The checker holds this case because the later file offers no clear direct option within two hours of 23:05. The empty August first option has no clock to compare. V06 still counts in the 16 changes.

## Line 154 · Horn and Näsvägen

**V07–V16** are unavailable under the frozen rules. Both the [July PDF](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_154_260729_260801_tillganglig.pdf#page=1) and [August PDF](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_154_260810_270613_Tillganglig.pdf#page=1) list *Horn (Kyrkan)* in the stop sequence, shortened to *Horn* in departure listings. The second printed name is *Näsvägen*. The bus records use **Hasslö Horn kyrka** (`740010554`) and **Hasslö Näsvägen** (`740024855`). The full agency files also contain **Hasslö Horn** (`740072529`), a separate ferry stop on routes 1908 and 1916. The [August grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_154_260810_270613.pdf#page=1) separates ferry arrivals from bus departures.

To explore V07 manually, open **Compare schedules**, choose **July to August 2026 · 122, 154** and expand **Check a departure**. Select line 154, **Hasslö Horn kyrka** to **Hasslö Näsvägen**, and **08:55**. This follows the longer archive names after the test. It leaves all ten original outcomes and the score unchanged.

The [separate audit](../audit.mjs) repeated this manual check in both directions. All ten old minutes had one qualifying direct departure in July and no corresponding minute in August, with at least one nearby alternative. This is a follow-up on known cases. It adds no detections to the frozen result.

Even with those names, the August archive includes 12:41 and 15:39 departures from the church that the printed weekday grid omits. These affect the first options for V08 and V09. Neither publication establishes actual bus operations.

## Input files

See the [boarding evaluation guide](../README.md) for the archive inputs and replay procedure. The SHA-256 values below identify the two regional extracts.

| Extract | SHA-256 |
| --- | --- |
| [blekinge-20260730.zip](fixtures/blekinge-20260730.zip) | `884182f84e3481f4744fd18e0a89fa5fa91b16b4b1719203241732a6d3cc56e0` |
| [blekinge-20260813.zip](fixtures/blekinge-20260813.zip) | `635fe21385f7703e2ac9922d96ce91c1deb314a7533015f39bedb3c4a6cc8001` |
