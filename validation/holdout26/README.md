# New stop pairs in Blekinge

**The released checker answered 299 of 388 questions (77.06%). All 299 decisions agreed with the printed timetables.** It missed the 95% coverage target. It needed 369 decisions to meet that target, 70 more than it made. The 89 open questions remain in the denominator.

[English desktop](../../examples/New-stop-pairs-en.png) · [Swedish phone](../../examples/New-stop-pairs-sv.png) · [Open the local study](http://127.0.0.1:5187/?view=accuracy&lang=en&study=holdout26) · [All results](result.json) · [Why 89 stayed open](OPEN.md)

## What was tested

Can a passenger still board at the original minute for a journey to the same destination? A warning means the original minute is absent. A nearby departure does not establish a replacement. A quiet answer means a direct option still exists at the old minute. Where the evidence is insufficient the checker leaves the question open.

| Comparison | Line | Decisions / questions | Changes found / changed | Quiet / retained | Open |
| --- | --- | ---: | ---: | ---: | ---: |
| Mon 7 → 14 Dec · Sölvesborg | 2 | 31 / 65 | 1 / 2 | 30 / 63 | 34 |
| Thu 17 → 24 Dec · Sölvesborg | 1 | 15 / 17 | 15 / 17 | — | 2 |
| Same | 3 | 6 / 20 | 6 / 20 | — | 14 |
| Wed 16 Dec 2026 → 6 Jan 2027 · Karlshamn | 2 | 202 / 235 | 202 / 235 | — | 33 |
| Wed 2 → 9 Dec · control | 2 | 14 / 14 | — | 14 / 14 | 0 |
| Same | 433 | 6 / 12 | — | 6 / 12 | 6 |
| Same | 434 | 9 / 9 | — | 9 / 9 | 0 |
| Same | 681 | 16 / 16 | — | 16 / 16 | 0 |
| **Total** | | **299 / 388** | **224 / 274** | **75 / 114** | **89** |

- **Zero false warnings** among 114 retained minutes. Of these, 75 got a quiet decision and 39 went unanswered. Both holiday groups contain only changed minutes. They offer no test of false warnings for holiday departures that stay the same.
- **Zero incorrect quiet decisions** among 274 changes. The checker detected 224 changes (81.75%) and left 50 open.
- **388 of 388** original answers reproduced, including after reversing archive row order. The sample size, accuracy, false-warning and reproduction targets were met. Coverage failed. A successful software check confirms that these original findings remain reproducible.
- The separate question about the first available time at or after the old minute agreed in 605 of 764 comparisons. It counts both service dates and excludes 12 later grids with no remaining printed option in scope. This diagnostic cannot change the boarding decision.

## How to verify the order of the work

1. [Published checker 8f15278](https://github.com/SaiManas2106/did-my-bus-move/tree/8f15278669187a456d537008a85fcf93e88685cc) and [selection plan b1c688a](https://github.com/SaiManas2106/did-my-bus-move/blob/b1c688adbb99c1034878d44a852df525eb47ec6f/validation/holdout26/PLAN.md).
2. [Printed columns b30e2de](https://github.com/SaiManas2106/did-my-bus-move/blob/b30e2deeea8a71a65eec900bd07d1abb92fcc9a4/validation/holdout26/printed.json) and [two readings](READINGS.md). The single transcription correction concerned the **original** departure at City Gross in H266. The old grid gives 18:05 and the next eligible time in the later grid is 18:09. The released checker received only the original route, stops, boarding minute, operator and service dates along with the comparison report.
3. [Raw answers a85cf2d](https://github.com/SaiManas2106/did-my-bus-move/blob/a85cf2d803f60c40ded9f4a74cd5f1dd6138d9a6/validation/holdout26/first.json), committed before scoring. The [replay](__main__.py) checks both readings, the raw predictions and the scored output. [A second implementation](test_archives.py) enumerates records directly in the distributed ZIPs, including service dates, stop order and access. [The browser code audit](audit.mjs) pins the released source hashes and checks the answers on both row orders.

## Limits

All eight corridors use line and stop pairs absent from earlier boarding scores, even ignoring dates, direction and boarding times. The 388 questions span 205 old timetable columns. Several questions can refer to one bus. Karlshamn line 2 alone accounts for 235 questions. The two automated readings used the same operator material. The published grids and GTFS data may share inputs. Some printed pages were issued after both archives. Comparisons before 9 December use retrospective service records. No result here demonstrates what a rider knew on the day, whether a vehicle ran or how often future warnings will be correct.

The [stop pair retest](RETEST.md) covers the same questions after improvements to stop identification, direction checks and holiday service. It answered 353 of 388 questions. Its 54 additional decisions do not change this first score. The [earlier seven-line retest](../independent/RETEST.md) concerns previously examined questions and must stay separate from these results.

## Reproduce locally

After [setup](../../README.md#try-it-locally), run the following at the project root.

```sh
npm run holdout26
python -X utf8 -m unittest validation.holdout26.test_study validation.holdout26.test_archives
node --experimental-strip-types validation/holdout26/audit.mjs
```

The [plan](PLAN.md) links the 25 November and 9 December Samtrafiken GTFS Sverige 2 editions. The two distributed extracts retain all Blekingetrafiken routes numbered 1, 2, 3, 433, 434 and 681 across towns. To reproduce them from the national ZIPs, save the two files under their original names in `local-notes/history` and run `python -X utf8 -m validation.holdout26.rebuild local-notes/history`. The [builder](rebuild.py) checks the original files and verifies both extract hashes. The operator timetable links and both PDF digests per corridor are in [printed.json](printed.json).

| Distributed file | SHA-256 of extract | SHA-256 of national ZIP |
| --- | --- | --- |
| [`blekinge-20261125.zip`](fixtures/blekinge-20261125.zip) | `d57709d186645186a13c56ab7b9790bb77b640562bfbf2f81edfacae678d4e54` | `1f77e660cbf1ca30f8b17efe5d9cdce5771e0b9d199ae6bd883bceb7089615c6` |
| [`blekinge-20261209.zip`](fixtures/blekinge-20261209.zip) | `c0fcfc42aa3e9bdf83ad45d76a57f7f406da744521b28fc994a4344291c24a8c` | `0cab5142567f86b00976c8fc9bcb3e0abba9e82a1a73447b1a093b71a26b8821` |
