# Confirmation on two additional regional lines

The [confirmation key](confirm.json) was prepared after the [initial trial](HOLDOUT.md) and before replaying these routes. The two samples remain separate. Only Blekingetrafiken timetables were used to select stops and label departures. The planned replay compares Friday 31 July 2026 using edition **20260730** with Friday 14 August using **20260813**.

**All 16 distinct July boarding minutes were absent from the corresponding August listings.** There were six examples on line 122 and ten on line 154. This sample can test detection of absent minutes and how often the checker withholds a decision. It has no retained examples, so the false-warning rate among retained departures is undefined. It cannot establish that the buses were cancelled or identify their replacements.

## Route selection

Consider the candidate lines in numerical order, requiring published Friday departures in both directions for a fixed pair of stops on one line. The selected segment must require no transfer.

| Line | Decision from the printed schedules |
| --- | --- |
| 9 | No July festival PDF located. The August timetable shows a single loop. |
| 120 | The direct July line 120 departure is before 07:00. Reverse entries run as lines 2 and 121. |
| 121 | No July festival PDF located. August line 121 listings are restricted to school days. |
| 122 | Use Torhamn ↔ Jämjö Parkvägen. Screened for the earlier study but never included in its sample. |
| 123 | Already included in the initial trial. |
| 150 | No matching July PDF located. |
| 154 | Use Horn ↔ Näsvägen, two timed stops on the Hasslö bus segment. |

## Reading the timetables

Apply the [same selection rules](HOLDOUT.md) to the festival timetable for 29 July–1 August and the regular timetable for 10 August 2026–13 June 2027. Search each direction at or after 07:00, 09:00, 12:00, 15:00, 17:00 and 20:00 local time. Count a direct journey only when it lists the boarding stop and then the destination in the same journey. Check the entire August weekday section for the old minute. The first August option after the threshold is a separate observation.

Of 24 searches, the 20:00 search from Torhamn had no July departure. Seven further searches repeated an earlier July boarding. Keep the earliest threshold per boarding. The table preserves the other readings in threshold order.

| Origin | Thresholds sharing a July boarding | July boarding | August first options |
| --- | --- | --- | --- |
| Torhamn | 07:00, 09:00, 12:00, 15:00 | 16:34 | 08:38, 12:50, 12:50, 15:38 |
| Jämjö Parkvägen | 07:00, 09:00 | 09:39 | 08:07, 12:27 |
| Jämjö Parkvägen | 12:00, 15:00 | 16:17 | 12:27, 15:12 |
| Horn | 09:00, 12:00 | 12:55 | 16:30, 16:30 |
| Näsvägen | 09:00, 12:00 | 12:48 | 12:21, 12:21 |

## Source checks and exceptions

The key includes the operator's accessible PDF URLs, SHA-256 digests and one-based page numbers. Each printed minute was checked in its own journey block. The operator’s parallel grids clarify weekdays, mode and direction.

- **122.** The [July grid](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_122_260729_260801.pdf#page=3) and [August grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_122_260810_270613.pdf#page=3) distinguish through services from connections. A trip that becomes line 122 at Jämjö Parkvägen qualifies only for the segment from there to Torhamn. A line 2 arrival advertising a connection does not qualify. July’s 23:05 boarding has no August option after 20:00. Its `firstAfter` is null. August page 9 points to the last weekday journey, with Saturday beginning on page 10.
- **154.** The [July Friday grid](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_154_260729_260801.pdf#page=5) resolves repeated reverse listings for Wednesday through Friday. Use the Friday block on pages 15–19 of the accessible PDF. In the [August grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_154_260810_270613.pdf#page=1), ferry arrivals at Horn are separate from bus departures at 08:25, 16:30 and 17:11. The 16:30 trip allows alighting at Näsvägen. The Friday-only 22:50 departure qualifies.

No school-day restriction applies to these selected journeys. Neither direction required joining trips. The grids and accessible documents are two presentations from one operator. They clarify the printed evidence without independently verifying service in operation.
