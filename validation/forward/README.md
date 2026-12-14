# New year · what happens when two stop names differ?

**Two stop names account for 173 missing answers.** The amended date comparison answered 285 of 467 questions on the first attempt. A separate retest answered 458. Nine cases still require review. Neither run produced a false warning or an incorrect confirmation against the selected published timetable.

## Three views of the same selection

| Evaluation | Answered | Changes detected | Retained minutes confirmed | No answer |
| --- | ---: | ---: | ---: | ---: |
| Original date plan | 19 / 467 (4.07%) | 0 / 340 | 19 / 127 | 448 |
| Amended dates, first predictions | 285 / 467 (61.03%) | 201 / 340 | 84 / 127 | 182 |
| Same amended dates, stop retest | 458 / 467 (98.07%) | 331 / 340 | 127 / 127 | 9 |

The original plan paired different weekdays on two lines. The engine rejected the 444 affected questions before boarding prediction. The 23 Tuesday controls produced 19 answers and four missing stops. The [date amendment](AMENDMENT.md) retained every printed minute and applied the same Saturday and Sunday sections on **19 and 26 December 2026**. Both dates are Saturdays. The [holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on 26 December. Both national editions contain service on each amended date and on both Tuesdays for the control lines.

Each row describes the same selection. Do not combine the three totals. The original city dates remain unsupported. Only the retest exceeded the 95% coverage target. It reused the questions that revealed the naming problem. A fresh trial is needed to measure how this improvement transfers to other dates or places.

| Line and supported dates | First answers | Retest answers | Retest warnings | Retest confirmations |
| --- | ---: | ---: | ---: | ---: |
| 3 · 19 → 26 Dec | 107 / 232 | 223 / 232 | 187 | 36 |
| 6 · 19 → 26 Dec | 159 / 212 | 212 / 212 | 144 | 68 |
| 153 · 15 Dec → 12 Jan | 13 / 17 | 17 / 17 | 0 | 17 |
| 171 · 15 Dec → 12 Jan | 6 / 6 | 6 / 6 | 0 | 6 |

## Evidence behind the two names

**Amiralen** is Karlskrona Amiralen, `740031800`, at 56.197291, 15.644462 in both editions. On the tested dates, line 3 passes Stationsvägen Slottsbacken and Lallerstedts gata on either side. Line 6 uses Stationsvägen Slottsbacken and Annebo. The check distinguishes Gullberna from Gullberna station. See Y061 and Y314 in the [retest](retest.json).

**Gillabro Karlskrona** is Gillabro, `740032134`, at 56.256430, 15.512524. On line 153 the adjacent calls are Björkeryd and Målatorps vsk. The test also checks the order of Bränteknuva vsk, which has a similar name to another stop. See Y445.

The [stop lookup](../../src/forwardStops.ts) is limited to these specific printed pairs, operator, lines, service dates and archive editions. It checks the full set of expected calls in both directions. Repeated IDs, inconsistent names, incomplete records, changed neighbors or a missing original departure prevent mapping. Both verified names are passed back to the original boarding checker. The lookup never issues a warning on its own. Identity checks require verified archive data. A file supplied by someone else can claim the same metadata.

The [raw archive checks](test_study.py) independently read the active calendars, stop order, permissions and minutes for all 458 decisions on each date in each edition. The remaining **Y209–Y217** from Spandelstorp toward Bastasjö retain the original checker's partial-journey holds. A hold counts as an unanswered question.

## Additional checks

The [original-date audit](ORIGINAL_DATES.md) examines the 444 unsupported questions directly in the two archives. The [Spandelstorp review](SPANDEL.md) investigates two buses at the same minute. Neither adds an automated boarding decision. Open **Historical accuracy → Four-line test** to replay both answers for each question. The browser checks the full comparison file against a reviewed digest before attempting a stop match.

A [subsequent direction retest](../remaining/README.md) resolved the nine Spandelstorp timetable questions. The original two scores above remain unchanged.

## Reproduce the result

The [plan](https://github.com/SaiManas2106/did-my-bus-move/commit/e4885a403dc84531de3485bef74fe77ab17f00b8), [reference](https://github.com/SaiManas2106/did-my-bus-move/commit/99cb1f4c5834ea87f1153b9541952dbefd93f5ee), [amendment](https://github.com/SaiManas2106/did-my-bus-move/commit/9af59136f1bdf099a1d7e37e16030e015f99824e), [raw predictions](https://github.com/SaiManas2106/did-my-bus-move/commit/5ee17b1c9fa319b518fd5db183fafd2661f08735) and [first score](https://github.com/SaiManas2106/did-my-bus-move/commit/ceee5eb8d6f1a04c91b13b6ba2b1929d68bfcb12) were recorded separately. The [readings](READINGS.md) include source checks, repeated minutes and exclusions. The [first result](result.json) keeps the original scope separate from the amended date comparison. The [retest](retest.json) adds only the verified names and updated outcomes.

Run these commands from the repository root with the [local prerequisites](../../README.md#try-it-locally). No network requests or passenger messages are involved.

```sh
python -X utf8 -m validation.forward --check
python -X utf8 -m validation.forward.retest --check
python -X utf8 -m validation.forward.spandel --check
python -X utf8 -m validation.forward.original_dates --check
python -X utf8 -m unittest validation.forward.test_study validation.forward.spandel_test validation.forward.original_dates_test
node --experimental-strip-types --test tests/forwardStops.test.mjs
```

The test covers 18 new line and stop pairs from 116 timetable columns. Some questions concern the same bus. The two printed formats and public archives may share upstream data. These are schedule comparisons. They cannot establish actual vehicle movements, whether a passenger received a warning or future accuracy.
