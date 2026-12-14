# New stop pairs on lines 3 and 6

**280 of 280 first answers matched the published timetable.** The checker detected 214 changed boarding minutes and confirmed 66 retained minutes. It issued zero false warnings and zero incorrect confirmations in this selection. The supplementary control had 14 unanswered questions on the first attempt.

The [registered plan](PLAN.md) defined a new line and pair of stops as the unit of selection. Each original bus can supply several questions. These are five previously unscored pairs in both directions across 111 printed trips, using two lines, familiar dates and previously used archives. The exercise tests generalization to different pairs. It cannot establish an error rate for all of Blekinge, actual vehicle movements or user demand.

| First run | Questions | Changed correctly | Retained correctly | Unanswered |
| --- | ---: | ---: | ---: | ---: |
| 3 · holiday | 174 | 142 | 32 | 0 |
| 6 · holiday | 106 | 72 | 34 | 0 |
| 682 · planned control | 0 | 0 | 0 | 0 |
| **Initial plan** | **280** | **214** | **66** | **0** |
| 630 · additional control | 14 | 0 | 0 | 14 |

**Across both selections the original checker answered 280/294 (95.24%).** The supplement is shown separately because the planned line 682 Saturday service required booking and skipped the selected stop. It contributes no eligible journeys. The [registered direction diagnostic](PROTOCOL.md) added no decisions on the new pairs. All five primary targets passed. No passenger messages were generated.

## Order of the evidence

1. [Select journeys and register the diagnostic](https://github.com/SaiManas2106/did-my-bus-move/commit/64a855f), then [record the additional control](https://github.com/SaiManas2106/did-my-bus-move/commit/8cf9e60). Keep the original empty selection.
2. [Freeze the readings, predictor and direction rule](https://github.com/SaiManas2106/did-my-bus-move/commit/62ca44a). The reference reader used both operator formats without seeing archive times or predictions. See [readings, exclusions and sources](READINGS.md).
3. [Save raw predictions](https://github.com/SaiManas2106/did-my-bus-move/commit/7710c67). The frozen checker receives only the original boarding queries and archive comparisons. Rebuilding with reversed report rows must give the same result.
4. [Score every prediction](https://github.com/SaiManas2106/did-my-bus-move/commit/38293f1). The [first score](result.json) is locked before checking the two printed control names.

## Line 630 after scoring

On 19 December and 2 January, the [dated planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) lists Olofströms resecentrum → Kylinge Pukaviksvägen (C → A) and the reverse (B → C). The national files call the endpoints Olofström Resecentrum (740011176) and Kylinge väg 121 (740010864). S Kylinge (740032687) is a separate call. The 09:31 trip reaches **both** Kylinge stops at 09:47 in the archives. The printed name or arrival minute alone cannot settle the match.

On 14 December 2026 we checked eight result pages with 32 direct journeys, including four late boundaries. Each included trip takes 16 scheduled minutes. The [stop check](../../src/unseen.ts) verifies all 17 calls in order, S Kylinge separately and both directions across all 17 trips per day. It then asks the original boarding checker again using the verified names. This retest supports **14 retained minutes**, separately from the original 14 unanswered controls. It cannot change a saved journey or produce a warning.

## Reproduce

Run `npm run build`, then `npm run boarding:audit`. To replay individual journeys, open **Historical accuracy → Lines 3 and 6**. U001 starts the main set. U281 starts the additional control. Compare the first result and the stop review. The browser checks the full comparison file against a reviewed SHA-256 digest before rerunning a decision.

```sh
python -X utf8 -m validation.unseen --check
python -X utf8 -m unittest validation.unseen.test_study
python -X utf8 -m validation.unseen.kylinge
node --experimental-strip-types --test tests/directionProof.test.mjs
```

Append `--online` to the Kylinge command for the eight live queries, while these dates remain searchable. The [3 and 10 December source files](../forward/READINGS.md) supply the line 3 and 6 extracts. The [archive fixtures](../archive/README.md) supply line 630.
