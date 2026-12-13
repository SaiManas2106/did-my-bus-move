# Seven-line retest

**The revised checker answered 266 of the original 274 questions.** The extra 99 decisions include 29 newly detected changes and 70 confirmations that the same minute remains available. All 266 decisions agree with the original printed labels. Eight questions still lack a decision, including one printed change.

We used the [first results](README.md) to develop these rules. This is a retest on known schedules. The [first run](result.json) remains the evidence for how the previous checker performed on new questions. The two rounds use the same seven lines, 141 dated columns and [printed key](printed.json). They cannot be counted as separate samples. No passengers or actual vehicle movements were observed.

| Measure | First test | Retest |
| --- | ---: | ---: |
| Decisions | 167 / 274 (60.95%) | 266 / 274 (97.08%) |
| Printed changes detected | 60 / 90 | 89 / 90 |
| Retained minutes confirmed | 107 / 184 | 177 / 184 |
| False warnings | 0 | 0 |
| Incorrect quiet decisions | 0 | 0 |
| Unresolved | 107 | 8 |
| First eligible departure matches, separate diagnostic | 404 / 545 | 536 / 545 |

All five [pilot thresholds](PLAN.md) pass on the retest. The first run still misses the coverage threshold. Zero observed mistakes cannot guarantee zero mistakes on the next release. Repeated questions about one bus are correlated. Some dates are ahead of the archive releases, and the archive and operator can share sources.

## Where the 99 extra decisions came from

| First reason | Questions | Warnings added | Confirmed unchanged | Still open |
| --- | ---: | ---: | ---: | ---: |
| Unidentified stop | 70 | 15 | 48 | 7 |
| Repeated stop | 22 | 0 | 22 | 0 |
| No direct option within two hours | 14 | 14 | 0 | 0 |
| No exact original boarding | 1 | 0 | 0 | 1 |

- **[Stop identification](STOPS.md).** The checker verifies the printed name, stop ID and ordered calls on the relevant line in both editions. It identifies the stops for all 70 questions. In L009, Jämshög and Kylinge correspond to Jämshög Bygatan and Kylinge väg 121. S Kylinge is a separate stop. Seven questions still have timetable conflicts.
- **[Repeated terminal](LOOPS.md).** The checker considers which visit permits boarding and alighting on an unchanged loop. Compare L207 with L218. Confirming the same departure requires a single eligible ride on both dates. This rule cannot raise a warning.
- **[Christmas service](DISTANT.md).** If no option is within two hours, the checker can still establish that a specific minute disappeared on 25 December. It verifies the complete applicable service on 500 or 630 on both dates. The rule covers 18 cases. Four were originally blocked by stop names and are counted in the first row above. L154 shows 14:47, 16:47 and 20:47 as daytime service for a missing 06:37. None is presented as a replacement. These comparisons cannot create a saved journey or alert draft.

| Travel dates in 2026 | Line | Decisions | Changes detected | Confirmed retained |
| --- | --- | ---: | ---: | ---: |
| 11 → 18 December | 630 | 33 / 39 | 3 / 3 | 30 / 36 |
| 11 → 18 December | 682 | 19 / 20 | 2 / 2 | 17 / 18 |
| 12 → 26 December | 1 | 94 / 94 | 36 / 36 | 58 / 58 |
| 18 → 25 December | 500 | 40 / 40 | 36 / 36 | 4 / 4 |
| 18 → 25 December | 630 | 12 / 13 | 12 / 13 | — |
| 20 November → 4 December | 9 | 22 / 22 | — | 22 / 22 |
| 20 November → 4 December | 320 | 35 / 35 | — | 35 / 35 |
| 20 November → 4 December | 635 | 11 / 11 | — | 11 / 11 |

A dash means no eligible printed questions of that type. The [complete results](retest.json) give each decision, linkable case ID, printed pages and source files.

## When the checker withholds a warning

**Line 630 · L019, L020, L026, L027, L033, L034 and L201.** The 3 November edition [on page 3](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=3) and [accessible timetable](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613_Tillganglig.pdf) show the two early weekday columns from City Gross without separate effective dates. The files can change at the same URLs. Check the SHA-256 digests in the printed key.

| Towards Olofström | 11 December in both archives | 18 December in both archives |
| --- | ---: | ---: |
| City Gross | 05:58 | 05:56 |
| Pukaviks rondell | 06:22 | 06:20 |
| Kylinge | 06:27 | 06:25 |
| Jämshög | 06:35 | 06:33 |

The original printed labels include both columns on both weekdays. The archive calendars alternate between the two. For example, warning about the 06:22 at Pukaviks rondell on 18 December would contradict the printed grid. For the Christmas comparison, even the starting Friday lacks that exact 06:22 boarding. The [weekday safeguard](../../src/weekdayEvidence.ts) can only withhold a result. It checks the ordered stop IDs, precise minute, timetable validity and applicable weekday. It works with printed and archive names. A dated operator clarification is needed to choose between these readings.

**Line 682 · L045.** The [regular 07:32 from Kyrkhult](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_682_260810_270613.pdf#page=1) has no exact departure in either archive. A school-day trip at 07:28 cannot establish it.

## Reproduce the results

Run from the repository root with the documented Node and Python versions.

```sh
npm run independent
python -m unittest validation.independent.test_retest validation.independent.test_pairs
npm run check
```

The [frozen checker](frozen/src/boarding.ts) reproduces the [original predictions](first.json) before the [retest](retest.py) runs the current checker. Both checkers receive only the comparison and original query fields. The [audit](audit.mjs) verifies the five frozen sources against commit 4e1fb8f. The retest preserves the original questions, pages and labels, rejects a false warning or incorrect quiet decision and checks the full saved result. Numeric clocks in the new evidence objects are seconds after the service day starts. Loop positions start at zero in JSON.

The full check also runs three separate safeguards. These counts do not increase the seven-line score.

- The [regression audit](regression.mjs) repeats every retest case in both row orders and rechecks the mapped cases with full archive names. It compares all earlier results with the prior code, including 503 distinct labelled questions and two disputes after removing 135 repeat entries. There are 227 correct warnings, 234 correct quiet decisions and no wrong decisions. No disputed case receives a warning.
- The [longer-pair test](test_pairs.py) checks 123 further printed questions on the same corridors and dates, excluding 12 repeated combinations. It detects 40 of 40 changes and confirms 79 of 83 retained minutes. Four more questions about the same line 630 conflict remain held. No false warnings were observed.
- The [loop tests](../../tests/loopBoarding.test.mjs) exercise both legs of all 128 printed circuits, including the first 22 questions, and challenge the rule with ambiguous and altered records.

In **Historical accuracy → Seven lines**, change the round to compare the same case in each version. The review queue, notes and exports stay separate for each round. [English desktop](../../examples/Seven-retest-en.png) · [Swedish phone](../../examples/Seven-retest-sv.png)
