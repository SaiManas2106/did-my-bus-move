# A first boarding test on lines 173, 255 and 256

Use the published [3a10ba4 checker](https://github.com/SaiManas2106/did-my-bus-move/commit/3a10ba4a907300fda7f86225efa08ade07091041). The boarding questions are new. The operator, some places, archive editions and July event are familiar. Earlier notice matching included a different 2024 trip on line 256. The operator schedules were available to choose segments. Commit this plan before inspecting departure records from the archives, freeze the operator readings next and record predictions separately before scoring. Make no adjustments to the matcher for these routes.

| Group | Fridays in 2026 | GTFS Sverige 2 editions | Lines |
| --- | --- | --- | --- |
| P, festival to regular service | 31 July → 20 November | 30 July → 19 November | 173 |
| Q, same printed timetable | 20 November → 4 December | 19 November → 3 December | 173, 255, 256 |

Use both directions of these stop sequences. For each adjacent pair in the list, ask about every distinct printed boarding minute from 05:00 through 22:59. Other stops may lie between the two on the bus route.

- **173** · Bygatan Tving → Fridlevstad → Rödeby centrum. This is the next regional route after line 172. Stop the comparison at Rödeby to avoid requiring a transfer onto line 4.
- **255** · Gärestad → Edestad → Johannishus station.
- **256** · Gö vändplats → Kuggeboda → Listerby E22.

The special July timetables at Ronneby for 255 and 256 were for a different festival with departures after midnight. Use these routes only to check for unnecessary alerts during regular service.

Use the Friday block of each operator grid. Require a later printed call at the destination in the same column. A continuation from line 4 explicitly changing number at Rödeby counts on the 173 section. A connection in a separate column does not. Exclude advance bookings, school-only departures, and ambiguous service restrictions. Inspect the accessible schedule for qualifications missing from the grid. Omit an old question if its exact later minute has uncertain eligibility. Record exclusions before comparing the data.

A minute is retained if an eligible direct option at that minute remains. Record the first eligible later-period departure at or after the old minute separately. Give the checker only the line, operator, endpoints, dates and original boarding time. Keep all unanswered questions in the score and separate the change group from the control. Multiple questions may describe one vehicle.
