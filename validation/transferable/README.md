# Will the automatic checker work on different stop pairs?

The [selection commit](https://github.com/SaiManas2106/did-my-bus-move/commit/7f16840) fixed **1,005 questions across 62 previously unused line and stop pairs**. The [plan](PLAN.md) specifies how to compare the [previous checker](https://github.com/SaiManas2106/did-my-bus-move/commit/41d9a75) and [upgraded checker](https://github.com/SaiManas2106/did-my-bus-move/commit/9220385). This is a holdout of stop pairs within familiar timetables. It uses the same service dates and [source documents](../departures/READINGS.md) as the earlier 2,011 questions. The results cannot establish performance on future releases or actual bus movements.

## Results on the same questions

The [predictions](https://github.com/SaiManas2106/did-my-bus-move/commit/348d8f3) were recorded before scoring. The upgraded checker answered **883 of 1,005 questions (87.86%)**, up from **351 (34.93%)**. All 351 earlier decisions were preserved. Of the 532 additional answers, 242 followed verified station identification, 268 followed a direct journey check, and 22 used dated evidence from the planner. These are automatic checks on authenticated timetable files, including previously collected planner observations. Neither checker produced an observed false warning or incorrect confirmation against the printed reference.

| Sample | Questions | Previous answers | Upgraded answers | Upgraded coverage | Changes detected | Same minute confirmed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All selected questions | 1,005 | 351 | 883 | 87.86% | 785 | 98 |
| Within Blekingetrafiken files | 903 | 351 | 883 | 97.79% | 785 | 98 |
| Outside those files | 102 | 0 | 0 | 0% | 0 | 0 |
| Holiday comparison | 897 | 345 | 877 | 97.77% | 785 | 92 |
| Weekday control | 108 | 6 | 6 | 5.56% | 0 | 6 |
| New boarding key | 163 | 22 | 162 | 99.39% | 161 | 1 |
| Earlier boarding key, different destination | 842 | 329 | 721 | 85.63% | 624 | 97 |

**The overall 95% coverage target failed.** It requires 955 answers. The 97.79% figure applies only to questions within the operator files. On lines 1, 2 and 4 all 216, 270 and 135 questions respectively were answered. Line 5 received 256 answers to 276 questions. All six on line 362 were confirmed. Each of the 102 questions on line 562 stayed unanswered.

The printed reference contains 796 changed and 209 retained minutes. Of the 122 holds, 11 concern journeys from Karlskrona centrum to Roslundavägen across the [split at Dalby](../departures/DALBY.md), U0784–U0794. The recorded zero-change evidence starts further along the journey. Nine other holds concern portions of the [disputed 22:25 trip](../departures/READINGS.md#the-2225-on-1-january-requires-operator-clarification), including a 22:50 boarding at Roslundavägen. Those nine minutes appear in print. The remaining 102 holds are external controls.

## What is new?

The [earlier inputs](inputs.json) exclude 20 matching pairs from the older studies and all 39 pairs selected for the New Year study, including those with no eligible departures. Of the unused pairs, 103 directions had earlier journeys and 57 had none. The sample takes up to 12 evenly spaced departures per direction from 3,868 eligible boarding minutes. All printed directions with eligible departures are represented.

| Line | New unordered pairs | Directions | Questions | Distinct boarding keys | Questions with a new boarding key |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 9 | 18 | 216 | 96 | 0 |
| 2 | 15 | 24 | 270 | 105 | 54 |
| 4 | 10 | 16 | 135 | 81 | 65 |
| 5 | 16 | 27 | 276 | 175 | 44 |
| 362 | 6 | 6 | 6 | 3 | 0 |
| 562 | 6 | 12 | 102 | 51 | 0 |
| Total | 62 | 103 | 1,005 | 511 | 163 |

A boarding key combines the line, earlier date, printed origin and boarding minute. Several destinations can share a key. Of the 1,005 questions, 842 use a key that appeared in the previous 2,011 with another destination. The other 163 questions represent **84 distinct new boarding keys**. Only two of those questions have a retained minute in print. One was confirmed and the other withheld. The 99.39% coverage for this group says little about the risk of false warnings on future unchanged departures. The study counts questions, so a single bus can contribute to multiple results.

Lines 121 and 211 have no eligible ordinary weekday departures. Line 175 has no unused pair. The six controls on line 362 and the 102 [external controls on line 562](../departures/EXTERNAL.md) use the ordinary weekday comparison. The four city lines compare weekdays with holiday service. The operator files cover 903 questions. Holding the 102 external controls caps overall coverage at **89.85%** even before any other uncertainty. The results retain this denominator and also report coverage within the operator.

## Reproduce the test

From the repository root, run the commands below with local dependencies installed.

```powershell
python -X utf8 -m unittest validation.transferable.test_study
python -X utf8 -m validation.transferable --check
```

The [selector](selection.py) uses the earlier printed columns. The [prediction step](predict.py) verifies the selection digest and passes the comparison report, dates, line, question ID, endpoints and earlier boarding minute to the checker. The [scorer](__main__.py) independently walks the printed columns in actual travel order. Two separate journeys meeting at a station cannot establish a direct boarding. A same-minute arrival at the destination with no unambiguous alternative is left ungraded.

For the original run, the files were created in three stages. Each creation command refuses to overwrite a saved file. Use the verification command above for routine checks.

1. `python -X utf8 -m validation.transferable.selection` records the [selection](inputs.json).
2. `python -X utf8 -m validation.transferable.predict` writes [unscored predictions](predictions.json) and their [checksum](predictions.sha256).
3. `python -X utf8 -m validation.transferable --score` joins those predictions to later printed minutes and writes [individual outcomes](result.json) and the [summary](summary.json). The three pairs of subgroup scores are overlapping views of the same sample.
