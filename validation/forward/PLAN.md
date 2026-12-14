# New year · first test plan

Use the [14 December checker](https://github.com/SaiManas2106/did-my-bus-move/tree/ae9eb79cc79adfff3a0b8d54d2fd671eab9af40a) with the current policy and unchanged dependencies. Commit this plan before extracting timetable minutes or checking outcomes. For selection we looked at the [operator catalogue](https://www.blekingetrafiken.se/tidtabeller/), national agency and route IDs, prior studies, timetable stop names, table headings and service notes. No results determine inclusion.

## Exact selection

Take every adjacent pair **within each sequence below** in both directions. These are selected calls, so stops in between are allowed. Use printed names, Blekingetrafiken bus services and the Stockholm service dates shown. Keep every other route with the same operator and public number in the archive comparison.

| Group | Line | Dates | Sequence |
| --- | --- | --- | --- |
| Ordinary weekend | 3 | Saturday 2 → Sunday 3 January 2027 | Bastasjö → Spandelstorp → Lyckeby centrum → Amiralen → Gullberna |
| New Year's Day | 6 | Saturday 19 December 2026 → Friday 1 January 2027 | Verkö färjeterminalen → Verkö → Knösö → Lyckeby centrum → Amiralen |
| Tuesday controls | 153 | 15 December 2026 → 12 January 2027 | Björkeryd → Gillabro Karlskrona → Bränteknuva vsk → Harstorp → Allatorp norra → Allatorps gård → Allatorp → Rosenholm |
| Tuesday controls | 171 | 15 December 2026 → 12 January 2027 | N Flymen → Fjärdsjömåla → Stubbelycke → Rödeby centrum |

Use the [operator's holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) for Sunday service on 1 January. Read Saturday and Sunday sections for lines 3 and 6, weekday sections for 153 and 171. Include ordinary scheduled same-line direct columns, including partial journeys when both calls are served. Exclude onward connections on other lines, school-only departures, restricted pickup or drop-off, reservations and service nights. Select boardings at 05:00–22:59 inclusive. For each distinct earlier direction and boarding minute, label it retained if another eligible trip connects both calls at that minute on the second date. A distinct minute is a change. A different arrival minute alone is not a change. Report duplicate boardings only once.

Lines 153 and 171 are absent from previous boarding scores. The public numbers 3 and 6 appeared before. Check that no unordered pair on its line was scored earlier, regardless of dates, times or direction. Record any overlap or source ambiguity and withhold that pair before prediction, without replacing it. The two city routes share a pair on different lines. Dates are new comparisons. Prior studies use some of these sources and service days. This is a new-question test, with several questions per bus. It cannot measure actual operation or passenger demand.

## Reproduction and safeguards

1. Check the operator's accessible journey text against its visual grid, including hourly repetitions, notes and blank cells. Verify the PDF hashes, document pages and any exclusions. Commit the reference before prediction. The formats come from the same operator and can share mistakes.
2. Build the dated comparisons from Samtrafiken GTFS Sverige 2 archives for [3 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip) and [10 December 2026](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip). Neither the later printed times nor the labels enter the queries. Commit raw predictions before computing agreement. Verify replay with reordered rows and adjusted quality references.
3. Publish original outcomes by group and line even if targets fail. Coverage counts all questions including holds and missing originals. Accuracy counts decisions only. Report warnings on retained minutes and quiet decisions on changed minutes separately. Targets are at least 200 unique questions, 95% coverage, 99% accuracy among decisions, zero false warnings and full reproducibility. Changes to the checker require a separately identified retest. No passenger messages are sent.
