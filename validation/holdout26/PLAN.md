# New corridors · evaluation plan

Freeze the [published checker](https://github.com/SaiManas2106/did-my-bus-move/commit/8f15278669187a456d537008a85fcf93e88685cc) and use its current policy. Commit this plan before building the comparisons or running the questions. Commit the operator readings and exclusions next. Save the raw answers in a third commit before scoring. Report the first result as observed even if a target fails. Do not fit the rules to this sample.

## What is new

Use previously unscored line and stop pairs, in both directions unless noted. Check for reuse against all earlier boarding questions even when the boarding minute and dates differ. The region, public line numbers 1, 2 and 3, some stops, calendar announcements and national source releases are familiar. Line 434 also provided context for stop names in an earlier investigation. The 433, 434 and 681 boarding questions use line numbers absent from all previous boarding scores. The holiday tests concern new routes within towns sharing public numbers. This is a new-question evaluation within the same network. Multiple questions may concern the same bus.

I used the [operator catalogue](https://www.blekingetrafiken.se/tidtabeller/), printed grids and a list of the agency's line numbers to choose these corridors. The design includes dated changes, new holiday dates and ordinary service. It favours legible, directly timed stop pairs away from interchange terminals. Report the number of dated old timetable columns, separate groups and lines, and the pooled scores. Do not assume a representative or independent sample of riders. Printed timetables and archives can share sources.

| Group | Service dates | Timetable and selected calls in travel order |
| --- | --- | --- |
| weekday | Monday 7 → 14 December 2026 | Sölvesborg 2 · Nogersunds hamn → Hanöhus → Mjällby centrum |
| eve | Thursday 17 → 24 December 2026 | Sölvesborg 1 · Valjeviken → Nexövägen, listed direction only |
| eve | Same | Sölvesborg 3 · Hjortakrokskolan → Furulundsgymnasiet → Norra Kämpaslätten |
| january | Wednesday 16 December 2026 → 6 January 2027 | Karlshamn 2 · Mörrum Stationsvägen → Asarum kyrka → Sjukhuset Länsmansvägen → City Gross |
| control | Wednesday 2 → 9 December 2026 | Ronneby 2 · Ekenäs badplats → Vidablick |
| control | Same | 433 · Mjällby centrum → Istaby → Ljungaviken |
| control | Same | 434 · Mariehäll → Kulla → Kylinge vsk → Sandbäck station, listed direction only |
| control | Same | 681 · Norra Vilboken → Volvo huvudkontoret |

Use the [25 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261125.zip) and [9 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261209.zip) national files in that order. Keep all Blekingetrafiken services using each selected line number, including other towns. Do not identify a service by the expected stop or filter away ambiguity. Use dated records for both travel days. The [operator holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Saturday daytime service on Christmas Eve with no night buses and Sunday service on 6 January. The ordinary weekday comparison spans the [14 December timetable change](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/).

## Locked procedure

- Use every adjacent pair in the **selected** sequence with both stops explicitly timed in the same column. Intervening calls are allowed. Use distinct boarding minutes from 05:00 to 22:59 Stockholm time in both grids. A destination can be later. Apply day and start/end footnotes. Exclude booking-only, school-only and overnight columns, connections and journeys without regular boarding and alighting. Deduplicate identical repeated grid pages. Use accessible tables to expand frequency blocks. A second automated reading should verify the selected calls before prediction. Record any differences and reconcile against the original PDF before locking.
- A minute is retained if an eligible direct option exists on the same pair at exactly that minute in the later grid. Compute the first printed option at or after the threshold separately. Never silently change spelling, use neighbouring times as matches, substitute a service date, discard an unresolved answer or drop a difficult line. Only the report, operator, line, printed endpoints, old minute and dates go to the checker.
- Count unique questions by line, ordered stops, old minute and date pair. Also report uniqueness ignoring dates. Require at least 200 unique labelled questions, 95% decisions across labelled questions, 99% correct among decisions, **zero false warnings** and 100% reproduction of predictions and recorded scores. Require both retained and changed examples. Use integer counts for threshold tests. Also report the retained denominator behind false warnings and the number of changed questions left open.
- A false warning must fail the current release check. Preserve any historical failure in the first report, investigate separately, and do not silently relabel or suppress it. Include a reversed-row replay with remapped quality references. No notification delivery or inference about actual bus operation.
