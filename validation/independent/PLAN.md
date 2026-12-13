# Locked test across four service patterns

Use the [4e1fb8f boarding checker](https://github.com/SaiManas2106/did-my-bus-move/commit/4e1fb8ff6601a55576c5e487259685e7dab86329) without adjusting its rules. These are new boarding questions in a familiar network. The operator grids were inspected to choose corridors. Prior work examined the December announcement on lines 630 and 682, line 1 in other towns, and a 2024 notice on 320. This test cannot claim that the network, release dates or every line number are unseen.

## Decision criteria before replay

Require **at least 200 unique labelled questions**, **at least 95% decided among all labelled questions**, **at least 99% correct among decisions**, **zero observed false warnings** and **100% reproduction of predictions and recorded results**. Compare integer counts without rounding. Evaluate all criteria together across the four groups and show separate denominators for each group and route. An incomplete replay fails verification. A reproducible result that misses a performance target remains a valid negative finding. These are pilot targets, with no network-wide or statistical guarantee.

Commit this plan before inspecting the new archive journeys. Next commit printed readings and exclusions. Freeze predictions in another commit before scoring. Preserve all original answers including holds, gaps and incorrect decisions. No post-test stop mappings, minute tolerance or rescoring.

## Selection

Use the following dates and operator grid sections for services in 2026. Each path is read in both directions. Each consecutive pair in a listed path forms one direct boarding question per distinct eligible old minute. There may be intervening calls on that same bus.

| Group | Travel dates | Archive editions | Line and printed sequence |
| --- | --- | --- | --- |
| Weekday change | Fri 11 → Fri 18 Dec | 3 → 10 Dec | 630 · Norra Vilboken → Jämshög → Kylinge → Pukaviks rondell |
| Weekday change | Same | Same | 682 · Ryd terminal → Kyrkhult → Biskopsmåla |
| Weekend | Sat 12 → Sun 20 Dec | 3 → 10 Dec | 1 in Ronneby · Kallinge torg → Almvägen → Ronneby resecentrum |
| Christmas Day | Fri 18 → Fri 25 Dec | 3 → 10 Dec | 500 · Bergkvara busstation → Fågelmara → Jämjö centrum |
| Christmas Day | Same | Same | 630 · Jämshög → Pukaviks rondell |
| Ordinary Friday control | Fri 20 Nov → Fri 4 Dec | 19 Nov → 3 Dec | 9 · Bergåsa station → Sjukhuset huvudentrén → Bergåsa station |
| Ordinary Friday control | Same | Same | 320 · Skogsborg → Hällaryd skola → Åryds kyrka |
| Ordinary Friday control | Same | Same | 635 · Pukaviks rondell → Mörrums kyrka → Asarum kyrka |

- Use local time 05:00 through 22:59. A later call at the destination must be explicitly printed in the same column. No connections, school-only departures, booking requirements, or pickup and drop-off violations. Omit an old question if later eligibility at that exact minute is uncertain. Exclude from both periods any departure with an unresolved qualification. Record the reasons. For the five-minute hospital loop only, take the first column and every twelfth column thereafter, once in each direction along that loop. Use the complete eligible later schedule for all comparisons.
- Use Friday services and dated footnotes for 630 and 682 across the [14 December timetable change](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/). Use the actual Saturday and Sunday sections for Ronneby. The [operator's 9 December Christmas notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service **with night buses** for Christmas Day. Read daytime Sunday columns only for the target labels. Explicit night-only entries are outside this comparison. The checker must use archive calendars and exceptions for 25 December itself. A service-pattern comparison is not evidence that a recurring timetable was revised.
- Count a unique question by line, ordered endpoints, exact old minute and both dates. Also report unique line, endpoints and old minute without dates. Count the printed departure as retained if an eligible direct option still exists at that minute. A missing minute is a printed change, even if another departure is nearby. The separate first-option diagnostic starts at the old minute.
- Only operator, line, printed endpoints, old minute and travel dates cross the prediction boundary. A correct warning or a correct quiet decision counts as correct. An incorrect one counts against decision accuracy. A hold or missing response reduces coverage. Report overlaps between questions about the same printed column. No claim concerns actual vehicles, passenger preferences or live alert delivery.
