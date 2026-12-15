# Transfer to unused stop pairs

## What this measures

Can the upgraded checker answer questions about different journeys in a familiar timetable? This test holds out **line and stop pairs**. It reuses the service dates, printed timetable readings, national releases and some individual buses from the [2,011-question study](../departures/README.md). It cannot establish performance on future releases, real bus operation or passenger demand.

## Selection before prediction

1. Use every line and every stop in the [nine authenticated grids](../departures/reference.json), in their recorded order. Keep the same dates, calendar rules, service exclusions and local times as the [earlier selection](../departures/PLAN.md).
2. Enumerate all unordered pairs on each line. Exclude both directions of every earlier pair in the historical boarding studies through the 12-timetable test and all pairs selected for the New Year study, including those with no eligible calls. Use the existing line and normalized printed stop keys. Do not select by known outcomes or by which stations have matching archive names.
3. In each remaining direction, take distinct **earlier** direct boarding minutes from 05:00 through 22:59. Both stops must appear in order on one printed journey. Respect the recorded nonstandard stop sequences. Keep journeys with the same clock at different boarding stops separate. Record directions without an eligible boarding and make no substitutions.
4. Take every minute for a direction with 12 or fewer eligible departures. For a longer sorted list of length n, take the 12 indices given by floor(k × (n − 1) / 11) for k from 0 to 11. This includes first and last departures and limits domination by frequent routes. Give each sampled question equal weight.
5. Commit the plan, selection code and exact earlier questions before running the predictor. Then save and commit both unscored predictions for each question before joining to the later printed clocks. The predictor receives the report, line, dates, question ID, stops and earlier minute. It receives no printed outcomes or later printed clocks.

## Scoring and reporting

Compare the previous automatic checker at [41d9a75](https://github.com/SaiManas2106/did-my-bus-move/commit/41d9a75) and the upgraded automatic checker on the same questions in both row orders. A printed boarding minute is retained if a single eligible later journey serves both stops in order at that boarding minute. A missing minute indicates a change to that direct boarding, without implying a cancellation. A warning on a retained minute and a confirmation on a changed minute are errors. Withheld cases remain in the denominator, including lines absent from the Blekingetrafiken files.

Publish both sets of results by line and for the complete sample. Also report separate breakdowns by holiday versus weekday control, inside versus outside the operator files, and whether the same line, boarding stop, date and minute appeared in the 2,011 questions for another destination. These breakdowns overlap. They must never be added together. The targets are at least 1,000 questions, 95% automatic coverage and 99% agreement among decisions, with zero false warnings, incorrect confirmations or decisions on ungraded cases. Preserve the first result if a target fails. This study cannot authorize passenger advice.
