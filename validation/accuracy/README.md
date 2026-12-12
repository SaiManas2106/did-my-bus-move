# Historical accuracy in Karlskrona

**The engine detected 41 of 64 changes to the usual departure minute (64.1%).** It made a decision on 49 of 72 labelled departures (68.1%). All eight departures that kept their minute were correctly left alone. All 23 unanswered cases were changes.

A passenger relying only on these candidates would have had **no warning for 23 of the 64 changes**. The project keeps passenger notifications disabled.

[View the original evidence and plan](https://github.com/SaiManas2106/did-my-bus-move/commit/606437e674d25ad254f9614925229f96aef2a533) · [Per-case results](observed.json) · [Archive sources](SOURCES.md) · [Swedish phone example](../../examples/Accuracy-sv.png)

![Historical accuracy dashboard showing 49 decisions, 12 holds and 11 unavailable departures](../../examples/Accuracy-en.png)

## What was measured

For a specific line, boarding stop, destination and Friday, can the passenger **still board at the old scheduled minute**? We used twelve Blekingetrafiken timetable PDFs to record the answers before running the comparisons on this sample. The [evidence key](key.json) includes the public URLs, SHA-256 digests, page references and exceptional cases. The [plan](PROTOCOL.md) specifies six search times in each direction and the decision rules. The two publications and the archive can share upstream data. These are independently recorded labels, without independent field observations or operator endorsement.

For each query the engine first pairs complete journeys in the dated archive editions. The [evaluation](scoring.py) then examines the actual boarding stop and subsequent destination. It receives the old departure and search time. It cannot see the expected new time or whether the old minute survived until scoring. A warning here is a **candidate derived from the comparison**, including journeys whose wider stop pattern changed. This measures a particular decision rule. The monitor’s list of aligned stop changes uses a narrower rule.

## Festival to regular service

Friday 31 July → Friday 14 August 2026. We counted a change when the old minute was absent for the stop pair. The dates belong to different timetable periods with intervening days.

| Line | Changed | Detected | Kept minute, correctly quiet | Held | Unavailable | Decisions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 12 | 9 | 0 | 3 | 0 | 9 / 12 |
| 2 | 12 | 11 | 0 | 1 | 0 | 11 / 12 |
| 3 | 9 | 5 | 3 | 4 | 0 | 8 / 12 |
| 4 | 10 | 10 | 2 | 0 | 0 | 12 / 12 |
| 5 | 12 | 0 | 0 | 1 | 11 | 0 / 12 |
| 6 | 9 | 6 | 3 | 3 | 0 | 9 / 12 |
| **Total** | **64** | **41** | **8** | **12** | **11** | **49 / 72** |

There were **zero false warnings in eight retained examples** and **zero wrong quiet decisions**. The latter counts only explicit decisions. The 12 ambiguous pairings and 11 unsupported old journeys remain in the denominator of 64 changes. Reporting only the decisions would hide the principal failure mode. Eight retained examples are too few to establish a general false-warning rate.

A separate check asked for the first direct departure at or after each search time. The archive and the printed timetables agreed on **123 of 144 dated first options**. All 21 differences were on line 5.

### Evidence worth opening

Start the local app, open **Historical accuracy → Original trip pairing** and search by ID. The [boarding check](../boarding/README.md) shows the follow-up study. The links below work while the [local monitor](../../MONITOR.md) serves the build. The evaluation uses bundled data and works without the monitor through `npm run dev` too.

- **[T31 · A new option can coexist with the old one](http://127.0.0.1:5187/?view=accuracy&lang=en&method=original&case=T31).** On line 3 from Karlskrona centrum to Bastasjö, the first option from 07:00 became 07:00. The 07:20 was still listed. The engine correctly kept quiet. [July, page 23](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/stadsbuss_01karlskrona_3_260729_260801_tillganglig.pdf#page=23) · [August, page 30](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_3_260810_270613_Tillganglig.pdf#page=30)
- **[T19 · A detected change does not certify the replacement](http://127.0.0.1:5187/?view=accuracy&lang=en&method=original&case=T19).** Line 2 left Karlskrona centrum at 07:00. Its paired journey leaves at 06:53. A passenger arriving at 07:00 sees 07:13 as the first remaining option. In 21 of the 41 hits the paired time differed from the printed first option, including 17 before the search threshold. These measure different questions.
- **[T51–T62 · Missing direct records](http://127.0.0.1:5187/?view=accuracy&lang=en&method=original&case=T51).** Follow-up inspection found six departures under Nättraby Dalby where the operator printed Dalby. In the opposite direction five old trips at the printed minute end at Nättraby Dalby while the published journey reaches Nättraby hörnet. One remaining case was held. We kept every discrepancy in the baseline. The next investigation needs a verified stop mapping and evidence of through service before combining records.
- **[T49 and T50 · Two readings of one overnight conflict](http://127.0.0.1:5187/?view=accuracy&lang=en&method=original&case=T49).** The [July listings on page 40](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/stadsbuss_01karlskrona_4_260729_260801_tillganglig.pdf#page=40) give 02:34 and 02:36 at Uranvägen for departures at 02:20 from Karlskrona centrum. Neither yielded an exact old boarding under the service-day interpretation. Both remain visible outside the 72 labels. Neither produced a warning.

## A separate stability check

Friday 14 August → Friday 11 December 2026. Lines 2, 3 and 4 had the same printed weekday timetable for both dates. Of 36 retained minutes, the engine stayed quiet for 35, held [C31](http://127.0.0.1:5187/?view=accuracy&lang=en&method=original&case=C31) because two records matched the old boarding, and raised zero false warnings. All 72 dated first options agreed. The 35 quiet records had changes elsewhere in their stop patterns.

This control checks boarding-time stability against one publication. A later unpublished revision could change what passengers saw. It contains no labelled changes, so detection of changes is undefined. It reuses August observations and stays separate from the main result.

## Reproduce the checks

Python 3.11+ is sufficient for the offline replay. Run from the repository root.

```sh
python -X utf8 -m validation.accuracy --check
python -m unittest validation.accuracy.test_scoring validation.accuracy.test_evaluation
```

The first command verifies the key and five source slices, runs the engine three times and compares every recorded result, including errors and abstentions. `npm run accuracy` runs the same check. Development, production builds and GitHub Actions run it automatically. The dashboard loads its checked-in data only on demand. **Download both samples** exports both full samples, including source links and record IDs, regardless of the current filters.

For an investigation run `python -X utf8 -m validation.accuracy --output reports/candidate.json` and compare the candidate with [observed.json](observed.json). Investigate differences before accepting new output. Keep the original label set and record changes to the scoring method. Fresh cases from another release are needed to evaluate any matching improvements made using these findings.

As a cross-check, we ran the same queries directly on the full agency files. All 74 transition records (including the two disputed readings) and 36 stability records reproduced the decisions, first departures and diagnostics in the smaller files.

For the three new archives on lines 2, 3 and 4 we also checked the inputs in detail. All 1,601 journeys, 33,793 stop calls, 1,286 comparison rows and 24 grouped review cases matched the full agency data. File digests differ by design. [Rebuilding instructions](SOURCES.md)

| Lines 2, 3 and 4 | Scheduled journeys on the test date | SHA-256 of the included file |
| --- | ---: | --- |
| [31 July](fixtures/blekinge-20260724.zip) | 481 | `dffea508664862c799588be3b3ab788ea33af9fa62a0fc2790f7d5673329a83b` |
| [14 August](fixtures/blekinge-20260807.zip) | 551 | `24dd74f8314274437e7010cf12ed16e393e0d46dc7da09df430776aff25a6d38` |
| [11 December](fixtures/blekinge-20261210.zip) | 569 | `f015fa9e0ec68ef0b932f715fca93dca22479195960040e9a829249e995b420e` |

These are selected scheduled journeys in one city. The study cannot establish punctuality, alert delivery, warning lead time, passenger demand or performance across the network.
