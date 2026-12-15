# A New Year check on 2,011 new boarding questions

**One false warning appeared in the original test.** On line 5 from Karlskrona centrum toward NKT Arena Karlskrona the checker flagged 22:25 on 1 January 2027. The published Sunday timetable includes that minute. The dated journey planner and national archives omit it. The original error stays in the score against the printed reference. The current safeguard withholds the advice. These tests cover planned boarding minutes. They cannot establish whether a bus actually operated.

## How much could the checker answer?

The [first score](result.json) covered 29 new line and stop pairs across seven eligible lines. Two further lines only offered school journeys. The sample includes 1,936 holiday questions and 75 weekday controls. The printed reference shows a change in 1,610 boarding minutes and retains 401. Several questions can refer to the same bus. The two timetable formats may share a source.

| Evaluation on the same 2,011 questions | Answered | Coverage | Correct changes | Correct confirmations | False warnings | Incorrect confirmations | Withheld |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original checker, locked before scoring | 724 | 36.00% | 614 | 109 | 1 | 0 | 1,287 |
| Separate stop-name trial, locked before scoring | 1,202 | 59.77% | 899 | 302 | 1 | 0 | 809 |
| Earlier checker after the safeguard | 723 | 35.95% | 614 | 109 | 0 | 0 | 1,288 |
| Separate timetable review including those 723 | 1,855 | 92.24% | 1,528 | 327 | 0 | 0 | 156 |
| [Automatic archive check](AUTOMATIC.md) | 1,930 | 95.97% | 1,602 | 328 | 0 | 0 | 81 |

**The 95% target requires 1,911 verified answers.** The automatic archive check clears this by 19 on the original sample, which informed its development. It misses the target on [1,005 questions with different stop pairs](../transferable/README.md), covering 87.86% overall and 97.79% within the operator files. Neither test establishes performance on future releases. No passenger alerts are enabled.

The [disputed departure](READINGS.md) affects D1629, D1721, D1829 and D1921. The first run already withheld three of them. The safeguard also checks intermediate stops and suggested alternatives. Open **Historical accuracy → New Year test** to inspect the [English](../../examples/New-Year-en.png) or [Swedish](../../examples/New-Year-sv.png) view. Downloading the results preserves both original scores and both replays.

## What did the separate review add?

The [follow-up](retest.json) adds 842 answers after checking [stop identities and whole routes](LOCATIONS.md), 153 after checking [direction and duplicate journeys](direction.mjs), and 137 after checking [through journeys at Dalby](DALBY.md). The direction checks distinguish 62 arrivals after the bus already passed the destination and 91 duplicate records with matching evidence at the selected stops. The review requires both archive editions to agree on the service for each date. It cannot change a guarded answer or enable a passenger message.

| Why a question remains open | Questions |
| --- | ---: |
| Line 562 absent from both operator extracts | 69 |
| Unverified stop identity | 54 |
| No nearby alternative | 13 |
| Uncertain timing or eligibility | 10 |
| Multiple possible trips | 4 |
| Disputed evening trip | 4 |
| Partial journey | 2 |

## Follow-up on all 156 holds

The [first review](https://github.com/SaiManas2106/did-my-bus-move/commit/d512b16) was saved before merging the [case-by-case follow-up](followup.json). Comparing complete timetables from both releases supports **75 additional local answers**. The resulting 1,930 of 2,011 (95.97%) includes 1,602 changed and 328 retained minutes. At this stage the evidence was retrospective. The [later implementation](AUTOMATIC.md) computes its answers directly from the schedules and recorded planner observations. One bus can account for several questions, and the same archives can repeat an error.

| Follow-up | Questions | Added within Blekingetrafiken | Other operator matches | Still disputed |
| --- | ---: | ---: | ---: | ---: |
| [Line 2](EARLY.md) | 5 | 2 | 0 | 3 |
| [Line 4](EARLY.md) | 39 | 34 | 0 | 5 |
| [Line 5](EVENING.md) | 43 | 39 | 0 | 4 |
| [Line 562](EXTERNAL.md) | 69 | 0 | 65 | 4 |
| Total | 156 | 75 | 65 | 16 |

The 81 questions without support within Blekingetrafiken include 12 local disputes and all 69 external controls. Three original boarding times on line 2 differ by a minute. Five line 4 records appear to end early despite direct planner journeys. Four line 5 questions share the disputed 22:25. The 65 external matches belong to Skånetrafiken. The remaining four external questions share a single journey timed one minute later in both releases on both days.

Use **Show unresolved questions** to inspect all 16 in the app. The [additional source review](RESOLUTION.md) explains why all 16 stay on hold. **Download results** keeps each stage separate. The [cross-check](followup.py) rejects any missing or duplicated question, an attempt to count an outside answer as local, a disagreement with the printed reference, or an attempt to clear the disputed line 5 service.

The [source safeguards](../../src/sourceAgreement.ts) also cover what a rider can actually select in an import. At Sturkövägen the archive lists 15:21, 16:02 and 16:22, one minute earlier than the printed times under test. Selecting those three archive minutes in the unguarded comparison would produce two warnings and a confirmation. They are outside the scored questions. The checker now withholds both clock variants on the disputed day. It also checks the five short turns and the four external records. A source conflict can only remove advice. It cannot supply an answer or validate a stop identity.

## How to reproduce the evidence

The [selection](PLAN.md) was fixed before reading departures. A separate reader compared two formats of each of the nine [operator timetables](READINGS.md). The [original comparison](https://github.com/SaiManas2106/did-my-bus-move/commit/1429db5) and a [separate trial of known station names](TRIAL.md) ran without later timetable labels. Their [predictions](https://github.com/SaiManas2106/did-my-bus-move/commit/569dc14) were committed before the [first score](https://github.com/SaiManas2106/did-my-bus-move/commit/9fa95f2). Reversing the row order must reproduce each answer. No substitutions were made for the ten pairs without eligible earlier calls. No unordered line and stop pair was reused from the previous 164.

Run `npm run departures` for the offline replay. To rebuild both extracts, use `python -X utf8 -m validation.departures.rebuild PATH_TO_DEC_12_ZIP PATH_TO_DEC_14_ZIP` with the original filenames. National hashes appear in the selection. The data source is [GTFS Sverige 2](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) from Samtrafiken.

| National release | Fixed line slice | SHA-256 |
| --- | --- | --- |
| [12 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261212.zip) | blekinge-20261212.zip | 7d306c11d31902fc4a42beff9ca1f2d2e760609dcab0cb612e263b167dcef380 |
| [14 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261214.zip) | blekinge-20261214.zip | 7c9d5aef5a386d7c3e1aaca8949f3db51487b5aacf69b489b866d37cba4f8588 |
