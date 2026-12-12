# Can you still board at the same time?

Select **Compare schedules → Check a departure**. Choose the operator, line, two dates, boarding stop, destination and old departure. The app searches every relevant journey in the comparison. A new earlier bus can appear while your usual one still runs. A nearby time alone cannot identify your replacement.

![A 07:00 departure disappears on line 2. The earlier and later options are shown separately.](../../examples/Boarding-en.png)

[Phone example in Swedish](../../examples/Boarding-sv.png) · [Evaluation dashboard](../../examples/Boarding-accuracy-en.png) · [All case results](result.json) · [Original study](../accuracy/README.md)

## Reading the evidence

This study preserves the original stop rules and results. The [later regional retest and Karlshamn study](../extension/README.md) show how verified names changed the answers. In the app, **Recheck this departure** uses the latest rules, including when you start from a historical failure.

Did the old minute disappear from the published weekday timetable for that line and ordered stop pair? Each detection below is a potential warning for review. A change that the checker cannot resolve still counts in the denominator. The decision count includes both changes and retained departures. No passenger alerts were sent.

| Sample | Changed minutes detected | Retained, correctly quiet | Held | Unavailable | Decisions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lines 1–6, original trip pairing | 41 / 64 | 8 / 8 | 12 | 11 | 49 / 72 |
| Lines 1–6, boarding check | **59 / 64** | 8 / 8 | 5 | 0 | 67 / 72 |
| Stability control, lines 2–4 | — | 35 / 36 | 1 | 0 | 35 / 36 |
| Lines 7, 8, 123, first test | 2 / 12 | 22 / 23 | 0 | 11 | 24 / 35 |
| Lines 7, 8, 123, retest | 11 / 12 | 23 / 23 | 0 | 1 | 34 / 35 |
| Lines 122 and 154, fresh test | **5 / 16** | — | 1 | 10 | 5 / 16 |

There were no false warnings or incorrect quiet decisions in these samples. A dash means no examples of that kind. The ten unresolved cases on line 154 demonstrate why measuring only decisions would hide a major failure. The city result is a development result. It cannot predict reliability on another line or in another season. Do not pool retests, use the regional sample to estimate false warnings or use these numbers to justify automatic passenger alerts.

All timetable changes compare Friday 31 July with Friday 14 August 2026 in Blekinge. The control compares 14 August with 11 December under the same weekday timetable. The labels come from printed schedules that may share upstream data with the archive. They cannot establish actual operations, operator endorsement or rider usefulness. The two disputed overnight entries remain visible outside the 159 labelled examples across the four samples.

## What changed and when

1. The [original labels and protocol](../accuracy/PROTOCOL.md) and [original observations](../accuracy/observed.json) remain intact. The boarding check gained 18 detections on the same inputs. Five journeys on line 5 stop at [Nättraby Dalby](LINE5.md) in one record and another record starts there at that second. The archive lacks sufficient evidence of a through ride. All five stay under review.
2. We fixed the [plan](PLAN.md) and [35 additional cases](HOLDOUT.md) in commit `dfb516d`. The first checker (`1ae394c`) left all 11 line 123 queries unanswered. [The first run](initial.json) is preserved at `a0c0d40`. A separate short turn on line 3 also caused an extra hold in the first stability run.
3. [Revisions after the first run](REVISION.md) included a narrowly scoped [Sturkö Kvarnen mapping](LINE123.md). The revised rules (`cde9ee8`) left H30 unanswered. The July print shows 22:04 from Sanda and the first direct archive option from 20:00 is 23:40.
4. We froze [16 additional regional cases](CONFIRM.md) at `945fedd` before scoring them. Line 122 yielded five detections and one hold. Neither short printed name on line 154 matched. The [regional investigation](confirmation/README.md) records the source differences. Manually opening longer names after scoring keeps the test result unchanged.

### Three cases to inspect

With the [local monitor](../../MONITOR.md) running, open a case directly. With `npm run dev`, select **Historical accuracy** and search within the relevant sample.

- [T19, line 2](http://127.0.0.1:5187/?view=accuracy&lang=en&case=T19) shows a missing 07:00 and alternatives at 06:53 and 07:13. Use **Recheck this departure** to reconstruct the query from the stop IDs in the source comparison.
- [T31, line 3](http://127.0.0.1:5187/?view=accuracy&lang=en&case=T31) keeps 07:20 despite a new 07:00. [T57, line 5](http://127.0.0.1:5187/?view=accuracy&lang=en&case=T57) shows the separate records at 07:53.
- [V07, line 154](http://127.0.0.1:5187/?view=accuracy&lang=en&case=V07) is one of ten unavailable cases. **Try the longer names** opens a separate manual query with the names recorded in the archive.

## Reproduce the results offline

Use Node.js 22.13+ and Python 3.11+. From the repository root, run `npm ci` once for the app and browser tooling. The scoring commands themselves use only standard libraries.

```sh
npm run accuracy
npm run boarding
npm run boarding:audit
python -m unittest validation.boarding.test_evaluation
npm run check
```

[The replay](__main__.py) verifies the input ZIPs, frozen keys and original study before scoring. It builds five full dated line comparisons, runs the same [TypeScript checker](../../src/boarding.ts) as the interface via [Node](run.mjs) and compares the entire recorded result. The checker receives only the schedules, operator, dates, line, two stop names and the old departure. Neither labels nor printed replacement times participate. Any changed data or result fails verification. To inspect differences without accepting them, run `python -X utf8 -m validation.boarding --output local-notes/replay.json`.

The [consistency audit](audit.mjs) reverses record order while preserving quality links, reconstructs 147 queries from stop IDs and checks a systematic sample of decisions against raw calls. It also reproduces the separate manual name check on line 154. These checks test the code against its own source data. They add no operator labels.

A separate first-departure diagnostic compares the earliest direct listing at or after each search threshold. It agreed on 135/144, 72/72, 69/70 and 7/31 printed clocks in the four current samples respectively. It uses qualified names where supported and retains the literal lookup under `literalFirst`. V06 has no later printed clock and stays in the detection denominator. None of these first options proves the identity of a replacement journey.

## National inputs and frozen extracts

Original cases reuse the [original files](../accuracy/SOURCES.md). The additional lines use two more [GTFS Sverige 2](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) snapshots from Samtrafiken, distributed as [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The date in a file name identifies its edition. Each edition contains multiple service dates. Operator PDFs are separate and are referenced by URL, page and digest in [holdout.json](holdout.json) and [confirm.json](confirm.json).

| National source | SHA-256 |
| --- | --- |
| [sweden-20260730.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260730.zip) | `e2574bb16203419b1b97f440f787c8f639b3c04aad0ed37cd14c259ed769df8d` |
| [sweden-20260813.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/08/sweden-20260813.zip) | `b6ad6a8daf382a70c636ae27194b5d6dd8053f7f969ce3bf95f62ef9eab47b6f` |

| Lines 7, 8 and 123 | SHA-256 |
| --- | --- |
| `fixtures/blekinge-20260730.zip` | `2fc7b06cf57a70f0bc0f70e3074e0869cadfaa0ed90051f3c4ccd58ec75aab18` |
| `fixtures/blekinge-20260813.zip` | `e492708e26f2364d02af8e3c713a91fdd4a26bf596d44cd2bcc9c8044f8e4917` |

The [other two fixture hashes](confirmation/README.md) cover lines 122 and 154. The two extracts produced 160 and 48 comparison rows respectively. Comparing each against the same lines in the complete agency files yielded equal reports apart from the input hashes.

To independently rebuild, save both national ZIPs under `local-notes/history`, verify their SHA-256 values, then run this PowerShell from the repository root. The command keeps every trip, call and service date on the selected lines. It writes to a separate directory and verifies the rebuilt extracts against the distributed checksums.

```powershell
python -m validation.archive.extract local-notes/history/sweden-20260730.zip local-notes/history/sweden-20260813.zip
@'
from pathlib import Path
from validation.archive.freeze import freeze
from validation.integrity import SNAPSHOTS, verify

root = Path("local-notes/history")
for suite, lines in [("boarding", {"7", "8", "123"}), ("boarding/confirmation", {"122", "154"})]:
    target = root / "rebuilt" / suite
    for stamp in SNAPSHOTS[suite]:
        freeze(stamp, root, target, labels=lines)
    verify(target, SNAPSHOTS[suite])
'@ | python -
```
