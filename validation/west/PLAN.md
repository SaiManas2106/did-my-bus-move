# A first test on two additional Blekingetrafiken lines

Lock the boarding checker at [41b823b](https://github.com/SaiManas2106/did-my-bus-move/commit/41b823b6af9f22eb61bf926e4c1b6154f00eaa2b). Neither line has been included in the earlier boarding scores. The towns, some dates and some stops are familiar. Use published timetable readings collected independently of archive predictions. Commit those readings before extracting or inspecting the trips. Downloading and checking the version of a national file is separate from looking at its journeys.

The original target was 24 July. Since the operator's regular summer editions could not be retrieved, use the festival Friday with timetable PDFs for both lines. The change was made before looking at archive journeys or predictions.

| Group | Fridays in 2026 | National files in order |
| --- | --- | --- |
| Change of timetable | 17 July to 13 November | 14 July, 9 November |
| Same timetable | 13 to 20 November | 9 November, 17 November |

Check file names, internal versions and hashes. If an edition fails, use the nearest earlier valid file covering the service date or the next valid file up to the service date. Document any substitution before scoring. Use every trip on both lines for these service dates.

## Selection from the operator PDFs

Use both directions of these printed stop pairs.

- Line 350, Pukaviks rondell to Sölvesborgs resecentrum, Pukaviks rondell to Ysane kyrka and Karlshamns resecentrum to Sölvesborgs resecentrum.
- Line 370, Tingsryd terminal to Karlshamns resecentrum. Exclude connections on lines 240 and 840.

For each pair take the first confirmed direct departure at or after 06:00, 07:00, 09:00, 12:00, 15:00, 17:00 and 20:00 before 23:00. Keep the first threshold for each distinct minute on the same pair. Record eligibility restrictions, duplicate and empty selections. Exclude trips with school-only conditions or unresolved exceptions and document them. Check the entire later timetable for a retained minute on the same ordered pair. Separately record the first qualifying later departure at each selected threshold, or null if none. This is a diagnostic only.

## Evaluation

Use unique case prefixes W for the change comparison and Y for the control. Send only the operator, line, printed stops, old departure and service dates to the published checker. Save the first predictions before any changes to identity or matching. Compare the results with the printed answers only after prediction. Count correct warnings, wrong warnings, wrong quiet decisions, correct quiet decisions, holds and unavailable cases by line and group. Keep unresolved cases in the denominators. Do not mix stability controls with changes or count a repeated stop pair on the same journey as a separate bus.

If a station label blocks decisions, investigate its stop references and order in both editions after the first result is recorded. Any assisted recheck must be shown separately. No fitting of candidate times, connection permissions or service dates to the answer key. Neither the published schedules nor this technical test establishes passenger demand or actual bus movements.
