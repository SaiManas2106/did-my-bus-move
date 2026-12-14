# Checking held minutes against the complete line

This is a **post-score retest**. The first run remains unchanged. This check answers one question about a dated schedule. Does the same line still list a regular direct boarding at this exact minute, from this stop to the requested stop? It cannot identify a cancellation, a replacement bus, a particular vehicle or an actual journey. It supplies no passenger advice.

## Findings on the original holds with identified stops

| First reason | Line and dates | Questions | Schedule evidence |
| --- | --- | ---: | --- |
| Uncertain | 150, 18 and 25 December | 132 | The original minute had one direct trip. The later timetable had a direct trip on either side of the minute and none at it. |
| Uncertain | 150, 19 and 26 December | 5 | The 06:09 Stadshuset Maxi boarding was present in every variant on both dates. |
| Uncertain | 150, 19 December and 2 January | 6 | The 06:06 Viggenområdet boarding was present in every variant on both dates. |
| Partial | 1, 18 and 25 December | 17 | Twelve later departures had already passed the destination. Five original Varvet departures had a second trip coming from Saltö at the same time. |
| Partial | 150, 18 and 25 December | 1 | At 19:14 in Listerby the original file lists both a direct trip to Karlskrona centrum and one coming from there. Neither preserved that direct minute on the later date. |

The separate scan agreed with the readings for these 150 missing and 11 retained minutes. Several questions share the same trip. The sample was already known during development. This result gives no independent estimate for new pairs. An additional question resolved after a stop-name check belongs in the wider retest. Five ambiguous line 150 late-night warnings are outside this proof.

## Why the first checker held them

The quality review links candidate matches across editions. One conflict in a duplicate group can block many different departures in the same connected set. On line 150, the 06:00 departures from Kallinge torg include three records, two calling at Silleboda and one at Rosenholm at 06:37. This is a genuine disagreement. For the two Saturday comparisons every record agrees on the selected endpoints, access, order and times. The complete collection of paths, including that disagreement, is unchanged on each comparison. No variant wins by majority.

The ordinary checker also protects against a through journey or a short turn. For example, on 25 December a bus at Bergåsa centrum at 06:38 had already visited Kungsmarken B-huset at 06:30. The requested direct journey goes the other way. Its original 06:38 trip reached Kungsmarken B-huset at 06:45. A reverse trip may board at its first stop even though alighting there is forbidden.

## Requirements

The [offline function](../../src/scaleProof.ts) receives a validated full report, the directed question and an eligible hold. It never receives the later printed answer. Rebuild from both [verified archive slices](README.md) before calling it. It checks the source metadata, operator, dates, line, trip and call totals. Totals alone cannot authenticate a report. A coverage gap, notice, timing review, explicit continuation or filtered report stops the proof.

For each date the scan checks both names and IDs across all records. Every trip touching either endpoint must have a simple path, regular access, precise minute times and ordered calls. Group duplicates on that date by terminal IDs and starting time. All members must agree on both endpoint calls and order, including any absence. Only separate groups can be assessed independently.

* Retention requires the same collection of complete duplicate paths and calls on both dates, including multiplicity. Trip IDs can change.
* A missing minute requires one direct original trip, no direct later trip then, and regular later departures in the requested direction within two hours on **both** sides. A competing trip must have visited the destination strictly earlier, with no possible same-clock handoff at its terminus. A short turn or an ambiguous return leaves the question open.

Run `node --experimental-strip-types --test tests/scaleProof.test.mjs` from the repository root. The test rebuilds the four comparisons, checks both row orders and compares the separate results to the published readings. Mutation tests cover conflicting duplicates, a direct boarding that reappears, incomplete service, altered access and clocks, a short turn and a possible continuation.
