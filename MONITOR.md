# Timetable monitor

**What changed between two published timetable files for the exact same travel dates?** A change can affect a stop in the middle of a journey even when the bus leaves its origin at the same time. This tool tracks the public archive, checks the data and lets a reviewer follow a change to the original trips.

![December archive replay with a one-minute change on route 150](examples/Monitor-en.png)

[Phone view in Swedish](examples/Monitor-sv.png) · [Quality review](QUALITY.md) · [Archive sources](validation/archive/SOURCES.md) · [Matching method](engine/README.md)

## Two ways to use it

**Archive replay** works offline after [setup](README.md#try-it-locally). Run `npm run dev` and select **Timetable monitor**. The app uses the actual 3 and 10 December 2026 files for the week of 14–20 December. Three simulated check times demonstrate the initial reference, a new release and an unchanged response. These times do not establish when the files first appeared online.

**Local checks** need internet access and a running Python process. From the repository root with Node.js 22.13+ and Python 3.11+ available as `python`, run the following.

```sh
npm ci
npm run build
npm run monitor
```

Open [the English dashboard](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en) or [the Swedish dashboard](http://127.0.0.1:5187/?view=monitor&mode=local&lang=sv). Keep the process running. The monitor continues with the browser closed. Ctrl+C ends the process. It does not install a startup service or change the operating system's schedule.

- The first check saves a reference for lines **1, 150 and 600**. Later checks compare seven consecutive service dates starting on the current Stockholm date. Both snapshots are evaluated for the same dates.
- The default interval is six hours, with a 30-minute retry after a failed check. Set an interval between one hour and one day with `npm run monitor -- --interval-minutes 180`. A restart resumes from the latest recorded check. After a sleep or interruption the process runs one overdue check. It cannot reconstruct releases that appeared and disappeared in the gap.
- The browser refreshes the local summary every 30 seconds. Only the Python process contacts the timetable sources. An open page reports a connection failure if the local service stops.
- The server binds to loopback. The app exposes no endpoint for running a check, writing decisions or changing the baseline. The browser can read the dashboard, public examples and retained comparisons.
- Check completion times come from the computer clock. The database uses UTC. The dashboard uses Stockholm time. The Windows fallback uses the current European daylight-saving rule when the Python time zone database is unavailable.

## Saved journeys

Open **Compare schedules → Check a departure** from a comparison. Select the dates, line, stops and old time. Choose **Save journey** on a verified result with matching weekdays, then **View saved journeys**. A saved journey follows the original weekday and time. A later result never overwrites your choice with a suggested alternative.

![Two saved Monday departures, one with an earlier option and one still listed](examples/Saved-en.png)

- The app stores up to 24 choices in this browser at this address. Each contains the operator, line, stop names and IDs, service weekday and departure time. Other profiles and local ports have separate storage. Anyone using this profile at the same address can see these choices. Use **Remove** for one, or **Clear saved journeys → Confirm clear** for all. This leaves quality reviews and the monitor database intact.
- The Python process tracks editions for lines **1, 150 and 600**. The browser checks your list against a selected comparison when you open the monitor or it refreshes. The server never receives the saved list. There are no background alerts. **Archive replay** always uses its historical dates. **Local checks** need two comparable editions and a service day still in the window.
- **Same time listed** requires a verified boarding and destination at the saved time. **Time no longer listed** shows other nearby options. These may be different trips. **Check needed** gives the reason when the evidence falls short, including an unsupported route, a changed stop ID or an unresolved through ride.
- Local results are held if the publication and archive dates disagree, the check failed, a release superseded the comparison, or a gap interrupts its history. When the current publication date is unavailable, the dashboard keeps any known publication gap visible and holds decisions until the dates agree again. The last reading must be within 24 hours, the next check no more than one minute overdue and the edition at most seven Stockholm calendar days old. These conservative limits do not guarantee that the operator has published every change.

[Phone example in Swedish](examples/Saved-sv.png) · [Saved journey rules](src/savedJourneys.ts) · [Browser tests](tests/savedJourneys.spec.mjs)

## Read the evidence

1. Open **Archive replay** and select **New version** in the history. The top strip always describes the latest check. The detail panel initially selects the most recent available comparison.
2. Select **150**. On 14 December the 05:45 from Kallinge torg has the same origin time in both files. At Karlskrona Kungsplan the scheduled departure moves from 06:42 to 06:41.
3. Expand **Find time changes by stop**. For Kungsplan, the seven dates include **51 earlier and 54 later** departures. Choose Kvarngatan or one specific day. Stop counts can overlap because the same journey can change at more than one stop. A visit with both a changed departure and arrival is counted once, preferring regular pickup. Only exact, permitted times with matching stop IDs on aligned journeys are eligible.
4. Open **Compare schedules** or **Quality review** to see the complete selected comparison. These links preserve the release pair. The route selector filters the monitor's detail panel. Review decisions remain separate from the monitor and passenger cards.

| Classification for 14–20 December | Journey records |
| --- | ---: |
| Timing differences | 105 |
| Stop pattern or access differences | 1,161 |
| One file only | 0 |
| Withheld for review | 12 |
| Same in both files | 1,665 |
| Total | 2,943 |

These are classifications of records across service days. A stop-pattern record may also contain a timing difference. The counts cannot establish how many buses actually ran or how many passengers would have missed a trip. A second regression test for 7–13 December identifies five missing line 600 weekdays and withholds 220 records.

## Publication and archive availability

The [Trafiklab GTFS Sverige 2 documentation](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) describes the public [version file](https://api.resrobot.se/samtrafiken/gtfs/feed_info.txt), the [historical archive](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/) and the separate API for the newest national ZIP. The newest ZIP requires an API key. The monitor uses the two public sources without credentials. A version number alone provides no timetable evidence.

On 12 December 2026, the public version file reported **11 December**, while the newest available archive was **10 December**. A repeat conditional request returned HTTP 304. The monitor recorded the gap and produced no invented comparison. The first observation shown on the dashboard is the earliest matching reading in retained history. A date printed on a release cannot establish the exact time it was published. The day count in the comparison is relative to the selected check and the first difference in that seven-day window.

## Safeguards and limits

| Situation | What happens |
| --- | --- |
| Same file | Conditional requests reuse the stored version indicator. An identical national SHA-256 also suppresses a duplicate comparison. The rolling service window is checked again. |
| Same version with different bytes | The new contents are compared with the accepted reference and labelled a reissue. The selected routes can still be identical. |
| Unexpected data | A future version, a file over seven days old, a reversal or an invalid source cannot replace the reference. A missing published-version reading is marked unavailable. |
| Coverage warning | A line missing from one file on the same day, or a daily count that halves or doubles, holds the candidate for review. The comparison remains accessible. A day with no service in either source is listed separately. |
| Failed transfer or interruption | Bounded retries handle transient responses. The SQLite transaction commits the check, report and reference together. An interruption before commit leaves the previous complete state readable. |
| Retention | The latest 60 checks, compressed reports and the accepted reference are kept under `reports/monitor`. One pending candidate can be cached separately for conditional rechecks. Checksums are verified on read. Old comparison links expire when pruned. |

The seven-day age and count thresholds are conservative engineering choices. A real service change can also trigger a hold. Smaller data gaps can escape them. The monitor only inspects the newest available archive entry in the current or prior month. A change to an older archive after a newer edition appears may go unnoticed.

The initial download is a national ZIP. The 10 December check transferred about 70 MB. The source reader limits downloads to 128 MiB and declared expanded contents to 1.5 GiB, filters the selected lines and discards temporary downloads during normal cleanup. It checks the agency, feed version, schedules, stop references and calendars. Hashes detect data changes but cannot authenticate a publisher. The database and review exports are ignored by Git and excluded from the build. If the project is in a synced folder, select an unsynced local folder with `--directory` to keep the checkpoint out of that sync.

## Operations and recovery

| Command | Effect |
| --- | --- |
| `npm run monitor:once` | Run one real check. The exit code is 0 for an accepted or unchanged file, 1 for a failure and 2 for a hold. |
| `npm run monitor:status` | Print persisted check history without network access. The running dashboard is the source for the live next-check time. |
| `python -m monitor serve` | Serve retained results without scheduling any network checks. |
| `python -m monitor watch --directory reports/second-monitor --port 5188` | Run an isolated monitor with its own local database. |
| `python -m monitor rebaseline` | Explicitly establish a new reference without comparing it to the old one. This can bridge an expired old calendar after a long interruption. |

Stop the watcher before manual recovery. If a valid candidate was held because the previous calendar no longer covers the selected dates, inspect the files first. The rebaseline command checks the incoming file and records the former reference date without claiming a change across the gap. If a checkpoint fails its checksum, preserve it for inspection and use a new directory. No action here sends a message to riders.

## Verification

Run `npm run check`. The [source tests](engine/tests/test_monitor_source.py) simulate HTTP failures, repeated responses, invalid ZIPs and partial files. [Comparison tests](engine/tests/test_monitor_compare.py) include both real December windows. [Transition tests](engine/tests/test_monitor_run.py) cover cached holds, reissues, recovery, corruption, interruption and retention. [Scheduler tests](engine/tests/test_monitor_service.py) use a controlled clock and an actual loopback server. [Browser tests](tests/monitor.spec.mjs) cover publication lag, connection loss, evidence links, stop filters, keyboard navigation and automated accessibility checks. The build replays committed data offline. CI does not poll the live archive or deploy the site.
