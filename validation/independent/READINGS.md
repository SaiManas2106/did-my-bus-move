# Printed questions before prediction

The [plan](PLAN.md) was fixed at `e8086ba`. The [operator readings](printed.json) contain the selected calls, original grid pages and SHA-256 hashes for seven grid PDFs and their seven accessible versions. The printed grids determine the service pattern, line, footnotes and page. The accessible versions supply the individual times, including the expanded frequency columns. Both formats are from the same operator.

| Service comparison | Line | Grid pages, old → new | Old columns used | Boarding questions |
| --- | ---: | --- | ---: | ---: |
| Weekday change | 630 | 1, 3 → 1, 3 | 13 | 39 |
| Weekday change | 682 | 1, 2 → 1, 2 | 13 | 20 |
| Saturday → Sunday | 1, Ronneby | 3, 7 → 4, 8 | 47 | 94 |
| Christmas Day | 500 | 1–2, 5–6 → 4, 8 | 20 | 40 |
| Christmas Day | 630 | 1, 3 → 2, 5 | 13 | 13 |
| Regular Fridays | 9 | 1 → 1 | 11 | 22 |
| Regular Fridays | 320 | 1, 2 → 1, 2 | 18 | 35 |
| Regular Fridays | 635 | 1, 2 → 1, 2 | 6 | 11 |

All 274 combinations of line, ordered stop pair and minute are unique even without dates. The questions refer to 141 dated old timetable columns. A column can contribute multiple questions. Thirteen columns for 630 occur in both the weekday and Christmas comparisons on different dates, with different pairs. The four groups have different purposes and uneven sample sizes.

## Reading rules and exclusions

- **630.** On page 1, d applies through 13 December and o from 14 December. On page 3 take the Friday column at 21:38 from City Gross. The conditional extension beyond Norra Vilboken does not enter the selection. The Christmas comparison uses Jämshög and Pukaviks rondell directly, skipping Kylinge in the printed sequence. Shaded connector rows and the 02:02 night column do not qualify.
- **682.** Drop the 07:10 school-day column bY and phone-marked prebooked trips. Apply d and o as on 630. The unused Monday–Thursday column and the Friday column at 13:50 share the same printed calls on the selected pair. Only Friday counts.
- **1.** Follow the Ronneby grid only. The first file's date is Saturday 12 December and the second is Sunday 20 December. Expand the printed half-hourly interval using the accessible listings. The 22:54 boarding at Almvägen remains eligible even though it reaches Ronneby at 23:04. Trips with old boarding times from 23:00 onwards and after midnight do not enter the sample.
- **500.** Take only line 500 columns in each grid. Exclude feeder 121 and all stops with one-way boarding restrictions. All selected calls are outside the restricted zones.
- **9.** The grid has 128 five-minute loops from 06:20 through 16:55. Use the first and each twelfth column thereafter. Both halves of the loop qualify. A return arrival at Bergåsa is never an additional boarding. The later timetable uses all eligible columns.
- **320.** Exclude train connections and the after-midnight Friday column. The 07:27 from Åryds kyrka serves Hällaryd skola and continues via Väggaskolan. The Skogsborg call is absent.
- **635.** Use the Friday-specific 19:46 departure from Volvo nya. The first reverse journey calls at Asarum kyrka before the cutoff and at Mörrums kyrka after it, so only the second pair enters the sample.

The [operator holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) was published on 9 December 2026 at 15:32. Its 25 December pattern is Sunday service with additional night service. The transcript uses daytime Sunday calls for the printed target. The original departure remains on the ordinary Friday of 18 December. No night-service conclusions can be drawn.

`forward` uses each listed stop sequence in order. `reverse` uses the reverse order. A dash denotes an absent call. The grid name `from14` selects the regular Friday service on or after 14 December. None of the printed times alone confirms what actually ran.
