# Line 5 at Nättraby Dalby

On 18 December 2026 a traveller boarding at Bergåsa station at **09:19** can search the [public planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) for a direct journey to Nättraby hörnet. It shows one line 5 journey with zero changes, calling at NKT Arena at 09:28, Dalby at 09:37 and Roslundavägen at 09:40, arriving at 09:45. In the national timetable, one record ends at Dalby at 09:37 and another starts there at 09:37.

The [offline check](dalby.mjs) uses this kind of positive, dated evidence to reconcile the two records. Equal times at Dalby alone cannot prove a direct journey. A direct itinerary in the planner describes the published passenger journey. It cannot establish the vehicle used or whether the trip ran.

## Evidence collected on 15 December

| Date | Direct itineraries spanning the split | Additional early trips from Dalby | Planner searches used |
| --- | ---: | ---: | ---: |
| 18 December 2026 | 45 | 2 | 14 |
| 1 January 2027 | 14 | 1 | 5 |

The [observations](dalby.json) preserve the search origin, local date, time, selected result positions, linked stop IDs, destination display and printed minutes. Each selected result shows a single city bus journey on line 5 from bay B to bay A. All selected times are shown without the planner's estimate marker. Other calls can be estimates. The observed paths correspond to 45 possible earlier boarding minutes from Bergåsa station to Nättraby hörnet, 45 from NKT Arena Karlskrona to Roslundavägen and 47 from Dalby to Nättraby hörnet. These are counts of directed minutes across related scheduled trips. They do not measure independent accuracy.

* **Peak hours.** Searches from Bergåsa station often return quicker express services in the afternoon. Those bypass Dalby. Nine eligible journeys were found by starting one stop earlier at Galgamarkstrappan, choosing fewer changes and adding ten minutes to the minimum interchange time. Each direct result includes all five named calls. The 16:37 Bergåsa departure includes a note about a line 153 connection at Rosenholm. The 17:19 departure has a school-day note. It appears on the selected date in both the planner and the active national schedule, within [Karlskrona's autumn term](https://www.karlskrona.se/skola-och-forskola/lasarstider-och-lov/). Neither note grants authority to use another date.
* **Early service.** Two weekday records and one New Year record start at Bokskogsvägen. They include both Dalby and Nättraby hörnet on a single record. Each has a separate direct search from Dalby. The 03:43 result displayed on New Year's morning falls outside this comparison.
* **Disputed late journey.** The 22:25 path from Karlskrona centrum and the 22:32 Bergåsa, 22:41 NKT and 22:48 Dalby calls provide no answers or corroborating journeys. The last selected departure from Bergåsa is at 22:02. Its arrival at Nättraby hörnet at 22:25 belongs to that earlier trip.

## Verification

The caller must validate and rebuild the complete line report from the two fixed timetable files. The check verifies the dates, operator, full trip inventories and the [planner evidence](dalby_planner.py) digest. It requires unique matching records at Dalby, exact timing, permitted boarding and alighting, the complete station sequence and agreement on the five selected minutes. It checks all relevant later boardings. A bus already past the destination cannot preserve the direct minute. One example is the 07:59 at Bergåsa on New Year's Day, which has already passed Nättraby hörnet at 07:41.

The check consumes only timetable and planner observations and an original boarding query. It has no access to the expected later answer. The method was developed during follow-up and provides no passenger advice. The [tests](../../tests/dalby.test.mjs) reconstruct both directions of the report order, exercise every observed segment and introduce inconsistent operators, estimates, timings, permissions and duplicate trips. The optional online replay depends on the planner still offering the selected dates and the same result windows.

```powershell
python -X utf8 -m validation.departures.dalby_planner --check
node --experimental-strip-types --test tests/dalby.test.mjs
python -X utf8 -m validation.departures.dalby_planner --check --online
```
