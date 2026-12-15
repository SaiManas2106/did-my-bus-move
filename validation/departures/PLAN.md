# Unseen directed pairs on nine lines

Register the selection before extracting the departure times. Use Europe/Stockholm dates. A separate machine-assisted reader uses the [public printed and accessible timetables](https://www.blekingetrafiken.se/tidtabeller/) and the [operating calendar](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) without inspecting the new prediction data. These two formats may share a source. This test is about scheduled boarding minutes only.

## Selection

Use each pair **two positions apart** in each city sequence, in both directions. Use exact printed stop names for the comparison, recording any expansion of the headings below.

* Karlskrona line 1, Thursday 17 to Thursday 31 December 2026, weekday to Saturday. Lyckeby Slottsbacken, Amiralen, Kungsmarken B, Bergåsa centrum, Kungsplan, Varvet, Saltö.
* Karlskrona line 2, same dates. Jämjö Parkvägen, Jämjö centrum, Sturkövägen, Lyckeby centrum, Amiralen, Bergåsa station, Karlskrona centrum, Varvet.
* Karlskrona line 4, Friday 18 December 2026 to Friday 1 January 2027, weekday to Sunday. Rödebyholm, Rödeby centrum, Uranvägen, Amiralen, Bergåsa station, Karlskrona centrum, Varvet.
* Karlskrona line 5, same dates. Skillingenäs, Dalby, Roslundavägen, Nättraby hörnet, NKT Arena Karlskrona, Bergåsa station, Karlskrona centrum, Varvet.
* Regional lines 121, 175, 211, 362 and 562, Wednesday 16 December 2026 to Wednesday 13 January 2027, ordinary weekdays. On each line select every adjacent pair of the first five regular printed stops in the first weekday grid, in both directions. Skip connections and duplicate rows. Document nonstandard services without substitutions.

Exclude previously tested unordered line and stop pairs across the earlier boarding studies including scale. Disclose excluded or empty pairs. No replacements. Include all distinct regular direct boardings 05:00–22:59 at the first stop that also serve the destination later on that journey. Exclude booking, school-only, transfer and night services. Apply date restrictions. Disclose ambiguous readings and keep any ungradable eligible question in the total. Count multiple pairs per trip separately.

## Check and score

Use the full Blekingetrafiken line for each service date from the 12 December (earlier) and 14 December (later) [national editions](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/). National SHA-256 values are `a57e94feb7da7c9b0a42ecbe1afb692b844492448a4e16f74171ba9d34803d74` and `e6ddf9bb23db47ae21ee6c4ad9643bead3c6f5b170938d072bff727ac5257bac`.

Freeze the existing checker at [1429db5](https://github.com/SaiManas2106/did-my-bus-move/commit/1429db54f94d2a0ca487bf671df6d44e08f4bcdc). Use the same boarding, conflict, calendar, stop and complete-line rules as the scale retest, including their existing scope limits. No study-specific adaptations in the first score. Record the reference and the original questions, then commit the unscored predictions before comparing to the later operator labels. Replay in reverse row order. Preserve this first result. Report any subsequent improvements separately.

A confirmed minute requires a regular direct boarding at that minute on the target date. A missing minute alone cannot establish cancellation. Count a change on a retained minute as a false warning and a confirmation on a missing minute as an incorrect confirmation. Include unavailable files, unknown stops, conflicts and unanswered questions in coverage. Report coverage and agreement by line, control and holiday. Aim for 1,000 questions, at least 95% verified coverage, 99% agreement among decisions, zero false warnings, incorrect confirmations and unresolved warnings. Stop passenger use on any failure. No passenger messages or live deployment.
