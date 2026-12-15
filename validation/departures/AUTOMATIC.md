# Which boarding minutes can the app check automatically?

Open **Historical accuracy → New Year test**. Search for **D1676** and choose **Check this departure**. At 06:09 from NKT Arena Karlskrona to Roslundavägen, the earlier direct journey spans two timetable records. The dated planner shows that the passenger can stay on board at Nättraby Dalby. The later timetable has no direct departure at that minute. The app reloads the full line and computes the result locally.

[English example](../../examples/Automatic-en.png) · [Svenskt exempel](../../examples/Automatic-sv.png)

## How far does it work?

| Test | Questions | Previously answered | Now answered | Coverage | Changed | Same | Held | Wrong changes | Wrong confirmations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Development replay](automatic.json) | 2,011 | 723 | 1,930 | 95.97% | 1,602 | 328 | 81 | 0 | 0 |
| [Different stop pairs](../transferable/README.md) | 1,005 | 351 | 883 | 87.86% | 785 | 98 | 122 | 0 | 0 |
| Within the operator files in the second test | 903 | 351 | 883 | 97.79% | 785 | 98 | 20 | 0 | 0 |

**The 95% target was missed on the full second sample.** All 102 external questions remain unanswered. The other 20 holds concern two line 5 issues. Eleven journeys extend beyond the section supported by the recorded planner observations. Nine touch the disputed evening departure. The [first test](README.md) still records the original false warning. Zero observed errors in the new checks cannot guarantee error-free advice.

The [new stop pairs](../transferable/PLAN.md) were selected before the [checker](https://github.com/SaiManas2106/did-my-bus-move/commit/9220385) was frozen. [Both predictions](https://github.com/SaiManas2106/did-my-bus-move/commit/348d8f3) were recorded before scoring. The pairs use familiar timetable releases. In 842 of 1,005 questions, the same origin, minute, earlier date and line had already appeared with a different destination. Several questions can refer to one bus. A separate timetable period and an agreed operator scope are needed for a prospective evaluation.

## When can the additional check run?

| Lines | Earlier service | Later service |
| --- | --- | --- |
| 1 and 2 | 17 December 2026 | 31 December 2026 |
| 4 and 5 | 18 December 2026 | 1 January 2027 |
| 175 and 362 | 16 December 2026 | 13 January 2027 |

The [inventory builder](inventory.py) verifies the two [fixed national extracts](README.md#how-to-reproduce-the-evidence) and compares each complete service day in both editions. The browser checks a canonical SHA-256 digest of the parsed comparison against the [six approved reports](inventory.json). This includes the actual calls and stop IDs. Copying an archive label or its source hashes cannot approve altered records. The [checker](../../src/automatic.ts) keeps a private snapshot, so changes to the caller's object cannot change the approved schedule.

Only whole-minute boardings from 05:00 through 22:59 on the specified dates can use this additional check. A new release needs a new review. The checker reads the two full timetables and the dated supporting evidence. The scoring program keeps the reference answers separate. The app uses the results file to display the study and runs the check again when a reader opens a departure.

## Where did the 1,207 additional answers come from?

| Evidence used on the development sample | Answers | Limit |
| --- | ---: | --- |
| [Station identities](LOCATIONS.md) | 888 | Printed names must resolve to unambiguous stop IDs on the verified line. A similar name or a matching time cannot establish identity. |
| Direct journey evidence | 229 | The exact boarding, permission to board and alight, direction and downstream stops must support a decision. Competing segments with different paths remain open. |
| [Planner-confirmed direct journeys](DALBY.md) | 90 | Only the observed crossing of Nättraby Dalby is eligible. A shared terminal and a matching clock cannot establish a direct ride. |

The earlier 723 answers were preserved. All 12 local source conflicts and 69 outside controls remain in the denominator. The [16 disputed cases](RESOLUTION.md) include four of those outside controls. At Sturkövägen both the printed and archived minutes are blocked, including intermediate destinations. The app can open each of the 1,942 local questions at the actual archived boarding. The extra results compare scheduled minutes only. They cannot save a journey, issue a passenger alert, establish a cancellation or verify actual operations.

## Reproduce the checks

Use Node.js 22.13 or later with Python 3.11 or later from the repository root.

```sh
npm ci
npm run automatic
node --experimental-strip-types --test tests/automatic.test.mjs
python -X utf8 -m unittest validation.departures.automatic_test validation.departures.resolve_test validation.transferable.test_study
```

The [regression test](../../tests/automatic.test.mjs) also enumerates every eligible directed boarding minute across the printed stops on the six approved grids. It checks each decision against the later printed columns and fixes the per-line totals. Of 8,183 questions, 6,644 showed a change, 1,403 retained the minute and 136 stayed open. No incorrect decisions were observed. This overlaps the two samples above and must be reported separately. It covers the transcribed stops and times only.

Run `npm run check` for the integrated build, evidence and browser checks with the [local browser prerequisites](../../README.md).
