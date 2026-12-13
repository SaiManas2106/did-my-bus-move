# Christmas timetable test plan

Freeze the [published boarding checker](https://github.com/SaiManas2106/did-my-bus-move/tree/15c9e1f52371b98f852b44b48d5bf6a22fc3ae5f) before prediction. This round tests whether warnings remain accurate when some departures survive a holiday timetable. The previous new-pair holiday groups contained only changed departures. No new alias, time exception or study-specific decision rule will enter this first score.

## Selection

Use all adjacent pairs in the following **selected** sequences, in both directions. Trips can make intervening stops. Each line and unordered stop pair must be absent from prior boarding studies regardless of date, direction and minute. Use the spelling of the printed calls. Include only direct timed columns on the selected line, excluding connections, school-only or reservation-only departures. Use departure times from 05:00 through 22:59 Stockholm time. Later arrivals are allowed.

| Group | Service dates | Selected stops in printed order |
| --- | --- | --- |
| Ronneby · 1 | Sat 12 → Sat 26 Dec 2026 | Fanjunkarevägen → Kallinge torg → Ronneby resecentrum → Hjorthöjden |
| Karlshamn · 1 | Sat 19 → Sat 26 Dec 2026 | Svängsta centrum → Asarum Storgatan → Östralycke → Sjukhuset |
| Regional · 561 | Fri 18 → Fri 25 Dec 2026 | Jämshög → Näsum Genvägen → Axeltorp → Bromölla station |

These are purposively chosen corridors with legible calls in the [operator catalogue](https://www.blekingetrafiken.se/tidtabeller/). The [holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on both Christmas Day and Boxing Day. The service nights are outside this test. Christmas Eve exclusions on Saturday grids do not apply on 12 or 19 December. Keep the actual service dates in both archive files.

Use Samtrafiken GTFS Sverige 2 [3 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip) and [10 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip). Keep every Blekingetrafiken route sharing the public line number on each date, including other towns. Trips and feeds are shared with other studies. This is a new-question evaluation, not independent evidence about actual vehicles or passenger demand.

## Procedure

1. Commit this plan before extracting the comparisons or running the checker. Record columns from the accessible text and cross-check against the visual timetable. Resolve differences against the PDFs before committing the key. Pin the source hashes, printed pages, distinct calls and both travel dates.
2. Run the existing current checker on complete dated reports. Send only the old line, stops, boarding time, agency and travel dates. Commit the predictions before calculating the scores. Recheck with the rows reversed and all quality references remapped.
3. Keep all questions including holds and missing originals. Report changed and retained minutes separately. A warning on a retained minute or a quiet answer on a changed minute is a failure. The later grid retains a departure if a qualifying trip between the same two stops exists at the exact displayed minute. Also report the first available printed departure at or after the old minute separately.
4. Targets are at least 200 unique questions, at least 95% coverage, at least 99% correct decisions, zero false warnings and 100% reproduction. Report any failure in full. Keep fixes and later retests separate. No messages or alerts are delivered.
