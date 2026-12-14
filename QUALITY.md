# Reviewing timetable evidence

**Can an operator trace a suspicious change to the original records before it reaches passengers?** The December example shows why departure and arrival times alone can be misleading. Three journeys agree about both ends of a trip, yet disagree about an intermediate stop.

The [guided demo](PROPOSAL.md) also illustrates two risks on line 1. In **X126** a blank timetable cell would hide a journey that the planner still shows. In **X262** two archive records describe a direct journey. The [dated review](validation/holiday26/REVIEW.md) preserves the original 70 holds, shows the minute and platform on each date and explains how the checker prevents contradictory warnings.

![Review of the competing 06:37 stops on line 150](examples/Quality-en.png)

[Swedish mobile view](examples/Quality-sv.png) · [Run locally](README.md#try-it-locally) · [Engine reference](engine/README.md) · [Data provenance](validation/archive/SOURCES.md)

## Review printed boarding times

Open **Historical accuracy** and select **120 & 172**, **173, 255 & 256**, or **350 & 370**. The first test and retest have separate histories. Choose **Review discrepancies** to see all unanswered, held, disputed or incorrect decisions across both comparisons in that round. This queue covers all lines in the selected study, regardless of earlier filters. To start at one case, use **Review this case** in its evidence panel.

1. Select the [line 173 retest](validation/fresh/STOPS.md) and open **P19**. Compare the operator's Friday grid with the July archive. The candidate left Rödeby centrum at a scheduled 17:37 in the file, one minute before the printed time. The table below starts its search at 17:38, so it displays a different departure.
2. Follow **Same archive trip** to **P25**. The difference repeats at Fridlevstad. Check the boarding rule, line number and direction. The two questions refer to one archived trip. A later departure cannot establish which time passengers saw.
3. If the evidence is insufficient, leave the case open. To **Confirm discrepancy** or **Mark as explained**, enter a source, page or trip identifier and a reason. The reviewer determines the quality of that explanation. The app checks only its length and permitted characters. Reopening requires a new reason and retains the earlier decision.
4. Choose **Download review brief** for the listed cases, source pages, candidate records and saved notes. **Back up history** saves JSON for this exact study and round. The JSON file is for restoration. The brief is for reading. Neither is sent automatically.

The [English review](examples/Review-en.png) and [Swedish review](examples/Review-sv.png) use local browser storage. Leave personal information out of notes and check the contents before sharing a file. Opening a linked PDF contacts the operator's site. Review decisions cannot modify the checker, alerts, scores or original evidence.

Each backup is bound to the entire study and the ordered cases by SHA-256. A changed input, a different round or an unrelated history cannot silently overwrite a decision. A matching backup can extend the existing history with confirmation. A changed tab blocks further edits until reload. If storage is unavailable, download before leaving. If the saved file cannot be read, download the damaged copy before clearing the history. Clearing requires confirmation and only affects that round in this browser.

## Trace a boarding minute

Choose **120 & 172 → Stop ID retest**. In the review, open **Z18** and expand **Check the sources**. The line 4 record ends at Rödeby at 17:03 with boarding closed. Both regional records start at 17:10. The trip towards Skogsvägen calls at Spjutsbygd. The one towards Fur sjukhus skips it. Check the [four dated records](validation/discrepancies/README.md) before treating a same-minute pair as a duplicate.

Use the case links below the source list to switch between all eight findings. **All eight cases · JSON** saves public trip evidence and one counterexample. It excludes local reviewer notes. **N16**, the counterexample, has a 16:27 city arrival and a confirmed 16:28 regional departure in both the printed and archived records. Adding one minute indiscriminately would break that match.

## Review Christmas service

Open **Historical accuracy → Christmas service**. Check [the full selection and the city subset](validation/holiday26/README.md). Select 561 to see all 149 regional questions held or unavailable. Compare X025 and X026, then replay each question. X126 shows why the airport platform conflict must remain open. X259 has two trip records. X282 shows a long gap and the [driver signalling rule](validation/holiday26/REGIONAL.md). X372 and X397 stay disputed. Compare the [timetable retest](validation/holiday26/TIMETABLE.md) to the original score. Downloading with any filter active should still include all 430 results.

Run `npm run holiday26` and `node --experimental-strip-types validation/holiday26/audit.mjs` to check the original readings, wrong-operator controls, reversed row order and warning restorations. These tests fail on an incorrect decision even when total coverage stays unchanged.

## Review new stop pairs

Choose **Historical accuracy → New stop pairs**. The [first run](validation/holdout26/README.md) covers 388 questions in four comparisons. Only 299 received a decision. The 89 open questions count towards coverage. The 114 retained minutes include 39 unanswered questions. Inspect **H001** for a name mismatch, **H031** for a printed Monday trip absent from both archives, **H066** for a distant holiday departure and **H306** for a possible through journey.

Use a reason link to open the corresponding queue. **Review discrepancies** covers all 89 cases. The review brief lists both travel dates and printed pages, including the comparison that crosses into 2027. Check the [archive evidence and limits](validation/holdout26/OPEN.md) before recording a finding. Review notes live in this browser. Download a backup to preserve them. Notes have no effect on the original predictions.

Choose **Stop pair retest** to see [the second round](validation/holdout26/RETEST.md) on the same questions. Check that the summary stays at 353 of 388 decisions when filtering. Open **H091** and inspect the full Christmas Eve service. Open **H226** to compare direction evidence. In **H306**, check the order of the two calls at Mörrums kyrka. It should stay on hold even when both records meet at the same minute. For **H031**, the other scheduled trips are for inspection only.

Open the [35 open cases](http://127.0.0.1:5187/?view=accuracy&lang=en&study=holdout26&run=retest&review=1). Compare [the six published times](validation/resolve35/church.md) with the two records for H306 and check [the September exception dates](validation/resolve35/monday.md) for H031. Download the operator questions in each language. They should contain no personal notes. Neither the file nor the study sends anything.

The retest review and its downloadable brief cover 35 cases. The original review still lists 89. Notes and exports stay separate. Recheck a departure to see the current logic with the selected comparison. For the three missing original trips, open the schedules instead. When a saved departure moves to a different second of the same displayed minute, expect a hold.

## Review a new line

Open **Historical accuracy → Seven lines**. The top section always describes the entire selected round. Start with the [first test](validation/independent/README.md). Choosing a line or travel period filters the lower scores and evidence. Each reason link opens an example in the 107-case review. The case picker groups entries by reason. The exported review brief includes all unresolved cases in this study. Each remains bound to the first prediction, even when a reviewer supplies a later explanation.

- **Stop identity** includes Jämshög, Kylinge and Åryds kyrka. Verify names and stop order in both editions. Two archive stops contain the name Kylinge.
- **Repeated stop** covers the line 9 hospital loop. Identify which visit allows pickup and which allows drop-off.
- **No nearby option** covers departures on line 500. Check the holiday rules and the two-hour search window.
- **Boarding minute** points to L045. Check the 07:32 printed minute and the separate school-day condition on the nearby journey.

Choose **Seven-line retest** for the [revised rules](validation/independent/RETEST.md). The summary counts all 274 questions. The two reason links open the seven timetable conflicts on 630 or the single unavailable departure on 682. Open **L020** to see how an archive omits one of two printed weekday minutes. **L201** has no confirmed original 06:22, so the link opens the schedules without selecting a different journey.

On the eight unresolved retest cases, open **Service dates and sources** to inspect the two active date lists, including the change between 11 and 14 December on 630 and the school break on 682. Download the [eight case records](validation/conflicts/result.json) for the archive versions, dated trips and source links. These timetables share a publisher. Agreement does not establish a missing printed date restriction.

**See the first test** and **See the retest** switch rounds for the same case. Each round keeps its own evidence, review history, backup and brief. The retest brief includes the conflicting printed times, source page and dates lacking archive confirmation. A review decision cannot change a score or trigger a notification.

## A one-minute review

1. Open **Quality review** in the local pilot. The December 3 and 10 comparison opens with four cases. Select **150**. For Saturday 19 December, two 06:00 departures from Kallinge torg list **Silleboda** at 06:37. The third lists **Rosenholm**. Stop 29 is the first difference. The files alone cannot tell a rider which of those stops to use.
2. Expand **Trip IDs and stop times**. Select the earlier journey and each of the three later records. The table highlights the differing call on the relevant trips and preserves the original stop IDs. Search the queue for `740032108` to see why filtering for Rosenholm must keep the alternatives.
3. Clear the search and select **600**. The first file has zero journeys for 7 December. The second has 44 for that very same day. Both files list 44 on 14 December. This produces one coverage case. Calling the 44 records new services would be unsupported.
4. Select **Confirm issue** to record that the files disagree. For a sample note, use “On 7 December file A lists zero line 600 trips and file B lists 44. Verify the earlier release.” Save the decision, then open **Export review**. Download the text report to read the evidence or save the JSON to resume on another browser. A decision only changes the local review history.
5. Choose the **10 December** comparison. Its two covered Mondays show the 05:30 → 05:28 shift under **Compare schedules**. The earlier review stays with its original report. Switch back to see it again.

## What enters the queue

| Finding | Evidence to inspect | Appropriate next check |
| --- | --- | --- |
| Conflicting stops or times | The earliest differing call among records with the same departure and endpoints in one file. Arrival, departure, stop ID, boarding, alighting and exactness all matter. | Check the specific stop and service day with the operator. Other calls may differ too. |
| Duplicate departure | Same departure and endpoints with no differing call in the duplicate group. | Verify whether records represent distinct services. |
| Missing service data | Full-line counts from both snapshots on both dates, before boarding filters. A dash means the optional day is unavailable. | Compare another release and check the service calendar. A zero in one file cannot prove cancellation. |
| Notice disagreement | Manually transcribed published times, source link and any unique unchanged journey supporting the previous time. | Confirm stop, direction, date and timing in a separate source. A blank record list means no unique retained match was found. |
| Uncertain match or timing issue | Candidate IDs, trip sequences, missing or repeated boarding stops, estimated times and access restrictions. | Review the full trip before using a time. |

Every row classified as `review` belongs to one case. A separate notice case can refer to an unchanged record or have no linked row. The [archive replay](validation/archive/replay.py) adds these cases for its curated notice examples. An ordinary local comparison has no announcement source. Cases do not cover every possible error. **Compare schedules** still shows added, removed and changed records requiring judgement even when the queue is empty.

## Source and decision safeguards

- Expand **Source files** for the versions, declared coverage, service dates, SHA-256 hashes of both ZIPs and report fingerprint. The engine checks both inputs again after reading. The browser validates the structure, counts, case membership, first difference and linked boarding evidence. Use known sources. A hash cannot authenticate a publisher.
- The date check uses the Stockholm calendar. Expired declared coverage or past comparison dates take priority. Missing or non-date versions are unknown. Future or reversed dates warrant investigation. A later ISO version over seven days old prompts an update check. Seven days is an advisory choice for this pilot. A version date cannot prove exactly when a file became available.
- **Confirm issue** records a discrepancy. **Mark explained** records why the reviewer considers it understood. Both require 8–1,200 characters of evidence. **Reopen case** adds a reason and keeps the previous decision. No outcome changes a passenger card or approves an alert.
- Saved decisions use this browser's local storage on this origin. The review contains case IDs, outcomes, device timestamps, notes, source hashes and a SHA-256 fingerprint of the parsed report, including field order. The report itself stays in memory. Keep personal information out of notes. On a shared computer, clear the local decisions under **Export review** after saving any needed backup.
- The text export includes all cases, trip IDs and relevant differences. The JSON backup contains decisions and requires the same report. Import rejects a different fingerprint, invalid history, unknown case, incompatible prior entries or a file over 4 MiB. It cannot verify the author's identity. Use trusted backups.
- If storage is unavailable, export before leaving. If another tab changes the review, copy unsaved notes and export saved decisions before reloading. The checks detect stale writes. This is a local, single-reviewer tool with no shared database, access controls or signed audit log.
- The file picker accepts comparison JSON up to 32 MiB. Older reports without quality evidence remain readable under **Compare schedules**. Regenerate them with the current engine for review. Fingerprinting requires localhost or HTTPS. External links open the cited websites only when followed.

## Reproduce the checks

Run `npm run check` after [setup](README.md#try-it-locally). The suite runs the engine, imports actual CLI output into the browser parser, replays archived schedules, checks the passenger examples and exercises the production build. [Browser tests](tests/quality.spec.mjs) cover exports, restore, data changes, damaged storage, conflicting edits, keyboard access and small screens. CI repeats the browser tests in WebKit.

The development and production builds check all distributed archive ZIPs against [recorded SHA-256 values](validation/integrity.py) before generating examples. Run `python -m validation.integrity` for this check alone. Keep rebuilt ZIPs in a separate folder because compression differences can change the digest even for identical tables.

| Evidence | Outcome | Interpretation |
| --- | --- | --- |
| [October and December releases](validation/archive/README.md) | 6/12 October examples in each comparison. 4/7 and 5/7 December examples. | Some published changes remain unresolved. The comparisons overlap. |
| [First weekday departures](validation/first_departures/README.md) | 8/12 exact departure and arrival pairs across two dates. Four differences on line 5. | The PDF times were recorded before the replay. Literal naming and the single-trip requirement matter. |
| [Rider pilot](validation/README.md) | Nine dated times agree with schedule records. Two service dates have multiple matching records. | Agreement at the selected endpoints cannot certify intermediate stops. |

These are offline regression checks. Passing means the results, including the disagreements, are reproducible. The [local monitor](MONITOR.md) can record new releases and reissues for review. Measuring false warnings requires independently labelled changed and unchanged trips across more releases. No alerts, deployment or rider feedback are part of this evaluation.
