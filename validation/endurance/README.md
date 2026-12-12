# How does the monitor recover after an interruption?

**The scheduler committed 386 checks across 113 days and 18 hours of simulated time.** It retained the most recent 60. All 112 comparison reports passed the app's reader. A separate child process stopped abruptly with an uncommitted update. After reopening SQLite, the monitor recovered the earlier reference and applied the next comparison once.

These results describe a repeatable, offline fault exercise. No machine ran for 113 days to produce them. No live archive, existing monitor directory, network listener or rider data is involved.

## Reproduce the checks

Use the [project prerequisites](../../README.md#try-it-locally). Run from the repository root.

```sh
python -X utf8 -m validation.endurance --check
python -X utf8 -m unittest engine.tests.test_monitor_recovery engine.tests.test_monitor_service engine.tests.test_monitor_run
```

Omit `--check` to print the measured counts. The command creates temporary SQLite databases, tiny generated national-style archives and a temporary record of each dashboard observation. It removes them on normal exit. The [reference counts](result.json) are compared only after the actual run. The deterministic checks also compare the expected edition, status, times, report hashes, service window and retained history at every step.

## What the simulation exercises

The [replay](__main__.py) runs from 19 October 2026 at 22:30 UTC to 10 February 2027 at 16:30 UTC. It crosses Stockholm's autumn clock change, month boundaries and New Year. The production [watcher](../../monitor/__main__.py), [archive reader](../../monitor/source.py), [comparison](../../monitor/compare.py) and [SQLite store](../../monitor/store.py) run against a controlled clock. The [simulated transport](archive.py) stands in for HTTP responses. The watcher still reads the version signal and directory listing, validates the archives, filters the three lines and computes each seven-day comparison. Response retries run without a real sleep.

Eight cycles include corrected timetable bytes behind an unchanged ETag, a superseded edition, missing line 600, an advertised version ahead of the archive, a missing version signal, transport timeouts, truncated files, an invalid ZIP and a retry that succeeds. The test reopens watchers both periodically and at vulnerable boundaries. After an extra nine days asleep, the old file is held as stale before a new edition arrives.

| Recorded check | Count | Verification |
| --- | ---: | --- |
| First reference | 1 | No invented change before a second file exists |
| Unchanged | 240 | No duplicate comparison |
| Updated | 88 | Newer version compared with the accepted reference |
| Same-day correction | 8 | Full verification after 24 hours detects each correction |
| Held | 33 | 8 superseded, 16 missing-line, 8 invalid archive and 1 expired edition |
| Failed | 16 | Transport retries exhausted, reference retained and next check due in 30 minutes |

### Recovery and retention

- **56 watcher restarts** preserved the stored events and the due time. Eight delays of 36 extra hours each triggered one catch-up check.
- **30 competing scheduled checks** saw an earlier commit for the same interval and made no additional request. The test uses two independent watcher objects with a shared database and a deterministic order of execution.
- **Four interruptions before commit and four backwards clock jumps** rolled back the attempted writes. During retry the app could still read the previous events, with advice suppressed.
- **One additional process exit** used a separate database. A child exited without running Python cleanup after SQLite had staged the comparison, new reference and source history. The parent reopened the database, checked the old state and retried. This exercises process loss. It does not simulate disk damage or a power cut.
- **326 old checks** were pruned. All 95 retired comparison IDs stopped resolving. The remaining reports still matched their recorded checksums. SQLite's integrity check passed.

### What the app saw

The [app audit](check.mjs) loads the production monitor parser, saved-journey checker and alert preview. It checks every committed state and each of the eight uncommitted interruptions. The 394 observations include 70 states where held data, source failures, missing or mismatched publication evidence, or an unfinished retry had to block advice. All 70 withheld a draft.

The 96 accepted comparisons contained 65 changed and 31 retained departures for a synthetic line 600 journey. The checker issued the expected preview only for the 65 changes. A separate line 1 journey remained unchanged and never produced a warning. A suppressed draft is a decision in memory. No notification was sent.

## Limits

All flows use small fictional timetables and a fast virtual clock. These results measure the specified recovery behavior. Real elapsed uptime, network latency, notification delivery and historical timetable accuracy require separate evidence. For real file conflicts see the [December replay](../releases/README.md). For routine operation and recovery options see the [monitor guide](../../MONITOR.md#operations-and-recovery).
