# Timetable monitor

When a travel-day check fails before boarding, the local weekly view and its text download show the nominal retry and the next recorded completion. The same details are in each row of `npm run monitor:final` and in the JSON `retries` array. The watcher's standard retry is 30 minutes after failure. The following record can be another failure or a manual check. It cannot reveal when polling started, whether the machine slept or why there was a gap. A completion exactly at departure is late. Each weekend departure has its own cutoff.

The [guided demo](PROPOSAL.md) shows a summary of the local 14–20 December checks. The [verification record](monitor/VERIFICATION.md) keeps missed travel windows separate from later checks, including failed attempts. A successful download after departure cannot repair a missed window.

**What changed between two published timetable files for the exact same travel dates?** A change can affect a stop in the middle of a journey even when the bus leaves its origin at the same time. This tool tracks the public archive, checks the data and lets a reviewer follow a change to the original trips.

![December archive replay with a one-minute change on route 150](examples/Monitor-en.png)

[Phone view in Swedish](examples/Monitor-sv.png) · [Quality review](QUALITY.md) · [Archive sources](validation/archive/SOURCES.md) · [Matching method](engine/README.md)

The local server reads the static app and public examples into memory at startup. A rebuild leaves open pages on the same version. Stop and restart the monitor after the build finishes to switch versions, then refresh open tabs. Timetable checks and private comparisons continue to come from the local database on every request.

## Check the nine December journeys

The [local pilot week](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en#transition) now includes a second reading of the retained timetable. The reader checks the ZIP directly. It counts agreement in the stored file separately from agreement on the travel date before boarding. Older checks without that second reading cannot be filled in after the fact. Run `npm run monitor:verify -- --text` for the [same evidence and the current time window](monitor/VERIFICATION.md). The check is read-only and sends no alerts.

### Read the pilot-week report

The [week report](monitor/final.py) answers one question for each of the nine departures on 14–20 December 2026. Did the monitor record the scheduled stop pair and times **on the travel date before boarding**, with agreement from both timetable readers and an aligned source?

Run either command against an existing local checkpoint. Use the same `--directory` and interval as the watcher. Omit `--pilot-windows` if the watcher uses a fixed interval. The first command prints a summary. The second prints JSON.

```sh
python -X utf8 -m monitor transition --final --pilot-windows --text
python -X utf8 -m monitor transition --final --pilot-windows
```

The report uses a single read-only snapshot and the computer clock. It always includes the full week. There is no option to advance the clock or remove an unsuccessful day. The command keeps file hashes, trip IDs and raw timetable records out of this summary. Keep its local observation times private.

| Report status | Meaning |
| --- | --- |
| `provisional` | At least one boarding window remains open or ahead. A window closes exactly at departure. The last cutoff is 06:00 Stockholm time on 20 December 2026. |
| `incomplete` | All nine windows are closed and at least one lacks timely, consistent evidence. A subsequent download cannot fill a missed window. |
| `complete` | All nine windows are closed and each has a qualifying match. Later conflicting evidence or loss of relevant history can still change a subsequent report. |

Use `summary.timelyVerified` for the number of qualifying departures. The denominator is nine even when the most recent archive contains fewer trips. `summary.maximumTimely` gives the current count plus every window still open or ahead. This upper bound cannot predict success. For example, a single missed departure leaves at most eight timely matches. `summary.archiveMatches` separately counts matching journeys in the stored file, which may be older than the advertised edition.

The last check **before** each departure must match in both readers. It must start and finish on the travel date, use a file at most seven Stockholm calendar days old, and match the edition advertised at that check. A rejected or ambiguous attempt can interrupt an earlier match. A conflicting reading later that day can require review. One weekend check may cover both journeys, with a separate cutoff for each line. A check completed at 05:16 is late for line 1 and could still count towards line 150 at 06:00.

| Row state | What to inspect |
| --- | --- |
| `verified`, `provisional`, `pending` | A qualifying closed window, a match in an open window, or a date with no conclusion yet. Only `verified` counts. |
| `missed`, `late` | No pre-departure attempt and no verified later match, or the first qualifying match came at or after departure. |
| `changed` | The primary timetable reader found a different scheduled arrival for the selected departure. The second reader could not confirm the expected time. Check `lastBefore.observedArrival`. |
| `inconsistent`, `pruned` | Readings disagree, proof is invalid, or the 60-check retention limit could have removed relevant observations. |
| `lag`, `unverified` | The last pre-departure file was behind the advertised edition, or another check requirement failed. An absent record alone cannot prove cancellation. |

The JSON retains the [primary assessment](monitor/assessment.py), [cross-check](monitor/VERIFICATION.md) and last attempts on either side of boarding for each journey. `history` counts retained polls, including failures, once each. `source` keeps the latest publication and accepted edition separate. Their date gap cannot establish when a file became available. `schedule` and `nominal` give [estimated starts](#find-the-next-chance-to-check-before-boarding). They never affect the score. No result authorizes alerts, shows whether a vehicle ran or measures warning accuracy.

Run `python -X utf8 -m unittest engine.tests.test_monitor_final` to repeat the [offline checks](engine/tests/test_monitor_final.py) on disposable histories and simulated dates.

## Two ways to use it

**Archive replay** works offline after [setup](README.md#try-it-locally). Run `npm run dev` and select **Timetable monitor**. The app uses the actual 3 and 10 December 2026 files for the week of 14–20 December. Three simulated check times demonstrate the initial reference, a new release and an unchanged response. These times do not establish when the files first appeared online.

Expand **Archive checks · Line 150** in the replay to [follow a single journey across seven files](validation/releases/README.md). For travel on 14 December, Karlskrona Kungsplan changed from 06:42 to 06:41 in the file dated 4 December. The archive index listed no file for the 5th during collection. The 7 and 8 December filenames disagreed with the dates inside the files. Both were held. The monitor resumed on the 9th using the 6th as its reference. The check times are simulated.

An additional run starts the seven-day window on 11 December. For that Friday, the first edition had no line 600 trips and the second had 44. The monitor flagged incomplete coverage and withheld the comparison from saved journeys.

**Local checks** need internet access and a running Python process. From the repository root with Node.js 22.13+ and Python 3.11+ available as `python`, run the following.

```sh
npm ci
npm run build
npm run monitor
```

Open [the English dashboard](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en) or [the Swedish dashboard](http://127.0.0.1:5187/?view=monitor&mode=local&lang=sv). Keep the process running. The monitor continues with the browser closed. Ctrl+C ends the process. It does not install a startup service or change the operating system's schedule.

- The first check saves a reference for lines **1, 150 and 600**. Later checks compare seven consecutive service dates starting on the current Stockholm date. Both snapshots are evaluated for the same dates.
- The default interval is six hours, with a 30-minute retry after a failed check. Set an interval between one hour and one day with `npm run monitor -- --interval-minutes 180`. A restart resumes from the latest recorded check. After a sleep or interruption the process runs one overdue check. It cannot reconstruct releases that appeared and disappeared in the gap.
- Keep one watcher per checkpoint directory. If two watchers share a checkpoint, each checks the last committed time inside the SQLite transaction before contacting the archive. A check already covered at that interval is skipped. A busy writer may cause a retry. The manual `once` and `rebaseline` commands still run immediately.
- The browser refreshes the local summary every 30 seconds. Only the Python process contacts the timetable sources. An open page reports a connection failure if the local service stops.
- The server binds to loopback. The app exposes no endpoint for running a check, writing decisions or changing the baseline. The browser can read the dashboard, public examples and retained comparisons.
- Check completion times come from the computer clock. The database uses UTC. The dashboard uses Stockholm time. The Windows fallback uses the current European daylight-saving rule when the Python time zone database is unavailable.

### Temporarily increase coverage for the December pilot

The optional `--pilot-windows` flag limits the normal check interval to **180 minutes from 00:00 on 14 December until 06:00 on 20 December 2026**, Stockholm time. It keeps an already shorter interval. Without this flag the standard six-hour schedule is unchanged.

Use one watcher for the existing checkpoint. To switch modes, stop the previous process before starting the replacement in the same project and directory. This is a local process. It cannot wake a sleeping computer or start itself after a reboot.

```sh
python -X utf8 -m monitor watch --pilot-windows
```

The watcher calculates the next check from the last recorded completion. It can start at midnight when the last completion was at least three hours earlier. On 20 December, a temporary check due at or after 06:00 would miss the last departure and is skipped. The configured interval resumes automatically from the last real completion. For example, after a 03:15 completion on the final day, a 360-minute watcher is next due at 09:15. A failure still triggers a 30-minute retry, including across these boundaries.

For the same estimates, use the same `--pilot-windows`, `--directory` and any custom `--interval-minutes` settings in a second terminal. These commands only read the checkpoint.

```sh
python -X utf8 -m monitor transition --opportunities --pilot-windows --text
python -X utf8 -m monitor transition --review --pilot-windows --text
python -X utf8 -m monitor.verification --pilot-windows --text
```

With the computer awake, starts at 00:30 and 03:30 could both complete before 05:16. A different alignment, such as 02:45 and 05:45, gives just one regular chance. Processing time, a late publication or a failed check can still leave a window unverified. The dashboard shows the normal interval in effect now and a separate next check time. The watcher attempts one overdue poll after sleep and never fabricates past observations.

#### Recover an unconfirmed publication before departure

The archive can be readable while the advertised edition is missing, older or newer. The travel-day check then lacks the required source agreement. With `--pilot-windows` the [watcher](monitor/run.py) can bring the next poll forward when both of these conditions hold.

1. The accepted check started and finished on that Stockholm travel date, and its advertised edition does not match the archive.
2. The regular start would leave 30 minutes or less before departure, or miss it entirely.

The watcher aims for 45 minutes before departure. This allows for the existing 30-minute retry after a failed transfer and 15 minutes for processing. The poll must still start at least 60 minutes after the accepted check, before the regular start and strictly before boarding. Each departure permits at most one such acceleration. The two weekend departures have separate cutoffs. A restart uses the last real completion, and waking after a cutoff drops the expired opportunity. This adjustment runs inside the existing local process. No wake timer or scheduled task is installed.

For example, consider a simulated Wednesday completion at 02:05:21 with a missing publication reading. The next regular start would be 05:05:21 for a 05:28 departure. The watcher instead targets 04:43. If that poll fails at 04:43, its retry becomes due at 05:13. Only an actual, qualifying completion can count. A successful file check with an aligned signal keeps the ordinary schedule. Rejected files and failed checks retain their existing handling.

The private `--opportunities` and `--final` reports include `schedule.publicationRecheck` when an earlier poll is planned. It shows the current estimate, regular estimate and exclusive departure cutoff. Otherwise the field is null. The `retry` flag and each row's `retries` still refer only to failed checks. These projections do not show whether the watcher is running. Run `python -X utf8 -m unittest engine.tests.test_pilot_publication` to repeat the [offline recovery tests](engine/tests/test_pilot_publication.py).

**Retention matters.** At three-hour spacing the full 150-hour pilot has at most 50 regular starts. With an unconfirmed publication at every check, the simulated watch had at most 53 starts across 180 whole-minute starting offsets. That simulation assumes immediate completions and no failed transfers or manual polls. The rolling limit stays at 60 checks. Retries, extra manual checks or a shorter custom interval can displace earlier records. Export the private pilot week evidence before older observations expire. See the [clock and storage tests](engine/tests/test_pilot_windows.py).

## Saved journeys

Open **Compare schedules → Check a departure** from a comparison. Select the dates, line, stops and old time. Choose **Save journey** on a verified result with matching weekdays, then **View saved journeys**. A saved journey follows the original weekday and time. A later result never overwrites your choice with a suggested alternative.

![Two saved Monday departures, one with an earlier option and one still listed](examples/Saved-en.png)

- The app stores up to 24 choices in this browser at this address. Each contains the operator, line, stop names and IDs, service weekday and departure time. Other profiles and local ports have separate storage. Anyone using this profile at the same address can see these choices. Use **Remove** for one, or **Clear saved journeys → Confirm clear** for all. This leaves quality reviews and the monitor database intact.
- The Python process tracks editions for lines **1, 150 and 600**. The browser checks your list against a selected comparison when you open the monitor or it refreshes. The server never receives the saved list. There are no background alerts. **Archive replay** always uses its historical dates. **Local checks** need two comparable editions and a service day still in the window.
- **Same time listed** requires a verified boarding and destination at the saved time. **Time no longer listed** shows other nearby options. These may be different trips. **Check needed** gives the reason when the evidence falls short, including an unsupported route, a changed stop ID or an unresolved through ride.
- Local results are held if the publication and archive dates disagree, the check failed, a release superseded the comparison, or a gap interrupts its history. When the current publication date is unavailable, the dashboard keeps any known publication gap visible and holds decisions until the dates agree again. The last reading must be within 24 hours, the next check no more than one minute overdue and the edition at most seven Stockholm calendar days old. These conservative limits do not guarantee that the operator has published every change.

[Phone example in Swedish](examples/Saved-sv.png) · [Saved journey rules](src/savedJourneys.ts) · [Browser tests](tests/savedJourneys.spec.mjs)

## Alert preview

With the local monitor running, open the [line 150 example](http://127.0.0.1:5187/?view=monitor&lang=en&mode=demo#preview) in a browser with no saved journeys. In **Archive replay**, the example uses the timetable comparison for 14 December. The 06:42 at Karlskrona Kungsplan no longer appears. The preview lists 06:41 and 07:42 as other departures. A second check with identical advice keeps one preview. Try **Restore old time**, **Hold the file**, **Jump to expiry** or **Simulate removal** to see it disappear. Each action starts from the original evidence and leaves the archive and saved list untouched.

If you already saved journeys, expand **Preview a timetable alert** on a qualifying change. **Local checks** use the actual clock and omit the simulation controls. A draft requires a verified old boarding, the absence of that minute in the newer file and a usable alternative. The [calendar rules](validation/calendar/README.md) also apply. When the evidence becomes uncertain, the draft disappears.

The app keeps one draft in the open view per journey, service date and mode. It identifies the journey by operator, line, ordered stop IDs, weekday and departure time. A reissued file with the same advice cannot create another draft. Different options replace the advice. A restored departure withdraws it. The preview expires at the earlier of the saved time and the first listed alternative. The app rechecks freshness at Stockholm midnight and when the page becomes visible again. A late check or an expired source can withdraw it sooner.

The preview stays in memory. It never requests notification permission or sends a message. Closing or reloading the page loses the preview history. The tests cover repeated checks in one view. Delivery across devices, tabs and restarts remains untested and disabled.

[English example](examples/Notice-en.png) · [Swedish phone](examples/Notice-sv.png) · [Decision rules](src/notice.ts) · [Browser tests](tests/notice.spec.mjs)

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

### Check the first week and weekend against actual releases

Open [Pilot week](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en#transition) or [Försöksvecka](http://127.0.0.1:5187/?view=monitor&mode=local&lang=sv#transition). Each row compares one [dated pilot card](src/schedule.ts) with the most recently accepted timetable in the local database. Expand a row to inspect the two stop IDs, candidate trips, arrival times and counts before and on or after that date. **Download pilot week** saves the full evidence as JSON. With an existing database, the same report is available offline.

```sh
python -X utf8 -m monitor transition
```

| Dates in December 2026 | Line | Boarding stop | Alighting stop |
| --- | --- | --- | --- |
| Mon 14 to Fri 18 | 600 | Ronneby Resecentrum · 740000069 · 05:28 | Karlskrona Kungsplan · 740020510 · 05:59 |
| Sat 19 and Sun 20 | 150 | Kallinge torg · 740000104 · 06:00 | Bergåsa station · 740001537 · 06:43 |
| Sat 19 and Sun 20 | 1 | Lyckeby Slottsbacken · 740032193 · 05:16 | Saltö · 740031870 · 05:48 |

Two different questions matter.

1. **Does the stored file match the pilot?** The [reader](monitor/transition.py) uses the service calendar and exceptions, Blekingetrafiken bus line, exact stop IDs and names, stop order, regular pickup and drop-off, exact times and a direct trip. It checks all nine date and route combinations independently of the polling window. A loop with repeated endpoints, a restricted call, an approximate time or conflicting records needs review. Several records with the same exact endpoint times count once per row. The file may be behind the advertised edition. An absent line, a calendar outside the file or a missing pair cannot establish a cancelled bus.
2. **Did the monitor find a current match on the service date before departure?** The headline counts one timely result per departure and date once the window closes. A check at exactly 06:00 is already too late for the 06:00 bus. Expand the row for each attempt, why it counted or was excluded, the first and last matches and the observations around departure. The original window counts and trip records are still available below this assessment.

The local `watch`, `once` and `rebaseline` commands keep compact evidence with each accepted check while the rolling window overlaps the pilot week. The report retains the national archive digest and a separate digest of the filtered file. Arrival values in JSON are seconds from the service day's midnight. The latest stored file can be audited after upgrading, but earlier events without recorded trip checks stay unmeasured. Old checks expire under the same 60-check retention policy. Export the report before history expires if a longer study is needed.

The [browser](src/Transition.ts) independently verifies the dates, times, identities, retained event links and counts. A damaged or inconsistent report disables its download. The audit never enables rider advice. Simulated archive checks have no pilot week panel. These observations describe published schedules only. They cannot establish actual vehicle movements, whether a rider was warned or the exact time an edition became available.

### Check the window against today's clock

The local dashboard uses the device clock in Stockholm time. It shows the next departure window and the next check reported by the running monitor. The display advances even if no new observations arrive. Only a completed check counts. The history downloads preserve the original observation-based results.

The read-only command below checks all nine windows. The second example selects the two departures on Saturday 19 December and prints a shorter report. Use the same `--directory` as the watcher if it has a custom location.

```sh
python -X utf8 -m monitor transition --review
python -X utf8 -m monitor transition --review --service-date 2026-12-19 --text
```

1. **Before the travel date**, check the estimated next time. The CLI uses the last recorded check plus the interval, normally 360 minutes or 30 minutes after a failed check. Supply `--interval-minutes` to match a custom watcher interval. This command cannot tell if the watcher is running and never changes its schedule. A six-hour interval can skip an entire early departure window.
2. **From Stockholm midnight to departure**, a matching observation is provisional. For example, on 19 December a check completed at 05:16 is too late for line 1 but can still count for line 150 at 06:00. A gap in checks can reflect sleep, a stopped process or a storage issue. The records alone cannot identify the cause.
3. **At or after departure**, an empty window is marked missed even if the last check was yesterday. A later match is marked late. A later eligible disagreement on the same day changes the result to mixed. The report keeps the last attempt on either side of the cutoff, including failed attempts. It never treats a missed check as a missing bus.
4. **Before older checks expire**, keep a copy of the pilot week JSON if you need the underlying evidence. Once retained history starts on or after the service day's midnight and earlier checks have expired, the review reports partial history instead of certifying a match or a gap. A clock behind the latest check blocks the live review.

The [clock review](monitor/review.py) returns `pilot-review/1`. Its `state` uses the clock, while `verdict` preserves the history-only finding. `lastBefore` and `lastLater` here refer only to attempts on the travel date. The wider cross-date interval is available in the assessment below. `estimatedNext`, `nextSlot` and `intervalRisk` describe scheduling only. Nothing here issues rider warnings, changes the accepted file, schedules checks or reconstructs missed observations.

### Find the next chance to check before boarding

The next scheduled check alone can be misleading. For example, a check at 18:02 in Stockholm is too early to count for a trip tomorrow. At six-hour intervals, the next start could be 00:02. If the computer sleeps through this opportunity, 06:02 would already be too late for all three pilot boarding times.

Run the [private report](monitor/opportunities.py) in the project containing the monitor database. Match the watcher's `--directory`, `--interval-minutes` and [temporary pilot setting](#temporarily-increase-coverage-for-the-december-pilot). The second command selects both Saturday departures and prints JSON.

```sh
python -X utf8 -m monitor transition --opportunities --text
python -X utf8 -m monitor transition --opportunities --service-date 2026-12-19
```

- **Read the source first.** The report shows the most recent check and keeps the last accepted edition and the last advertisement visible across failures. An edition date gap counts calendar days. See [publication timing](#measure-the-14-december-transition) for actual observations. Even a perfectly timed poll can fail to establish current service.
- **Look for a window with one possible start.** Keep the computer awake with the local watcher running. A check must start on the travel date and finish before departure. A start at 05:16 misses the 05:16 departure but could still cover 06:00. If no start falls inside the window, the report shows the first estimate at or after departure.
- **Recheck after a new observation.** The first estimate uses the last recorded completion, including the 30-minute retry after failure or an earlier [publication recheck](#recover-an-unconfirmed-publication-before-departure). Later projections apply the configured interval and any temporary pilot cap assuming aligned publications, no further failures, no sleep and zero processing time. Each actual completion can shift later checks. If an estimate has already passed, check the local dashboard. This offline reader cannot tell whether the process is running. It suppresses projections until there is a new starting point.

The `pilot-opportunities/1` export keeps the [verified travel-day result](monitor/VERIFICATION.md) in `state` and estimates in `nominal`. All start and cutoff timestamps include Stockholm offsets. The nested `latestAdvertisement` uses the original UTC poll times. `firstMarginSeconds` is the time between the first estimated start and the exclusive departure cutoff. `distinctStartsInWindows` counts overlapping weekend checks once. A missing or overdue estimate gives an unknown count for remaining windows. The [tests](engine/tests/test_transition_opportunities.py) cover exact cutoffs, non-daily intervals, source failures, expired history and read-only operation.

This command reads one local snapshot. It makes no requests, changes no schedules, creates no background tasks and issues no rider warnings. Estimates never count as observations. Keep the report private.

### Review the recorded evidence on each service day

Choose **Download summary** or **Hämta sammanfattning** for a plain-text copy in the current language. It includes the latest accepted and advertised editions observed in the last check, its Stockholm timestamp, and the nine scheduled departures. A later held file can leave an older accepted timetable on screen. Check the latest observation before drawing conclusions. A gap between edition dates does not measure a publication delay.

The [assessment](monitor/assessment.py) can also be generated offline. It reads a single transaction without changing the polling schedule, database or stored decisions.

```sh
python -X utf8 -m monitor transition --assessment
```

The [local dashboard](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en#transition) exposes the same `pilot-assessment/1` under `pilotAssessment`. The [browser](src/TransitionAssessment.ts) rebuilds the result and verifies all fields before offering the summary. The earlier `pilot-week/1` JSON and `publication-lag/1` exports are unchanged. Window counts may include a date in an older check's seven-day window. The assessment uses only checks whose monitoring window began on the travel date and whose completion was on that same Stockholm date.

| Verdict | What the retained checks establish |
| --- | --- |
| `pending` or `gap` | No retained check on this date. Pending means the observation history has not reached it. Gap means a later date is already present. The report uses the last observation, never the reader's clock. |
| `timely` | An eligible check matched before departure. The last pre-departure attempt also matched and no eligible check on that date conflicted. |
| `late` | The first eligible match was at or after departure and no eligible check disagreed. |
| `interrupted` | An earlier match was followed by an inconclusive last pre-departure attempt. A later matching file cannot restore this as a timely result. |
| `mixed` | Eligible results disagree or the same check has conflicting candidate records. Inspect the individual readings. |
| Other results | A consistent non-match retains its reason, such as a different arrival, missing pair or no records for the line. When nothing qualifies the summary gives the last exclusion, with all attempts listed. |

Each check must have accepted a file, read a publication signal and found the advertised edition or a newer one. Files over seven Stockholm calendar days old, skipped dates, missing evidence and observations outside the relevant window cannot count. `secondsToDeparture` is positive only before boarding. The event IDs connect each reading to the original check. `lastBefore` and `firstLater` are the closest attempts on either side of departure, including failed attempts or adjacent days. Their interval in seconds stays unknown if either is missing. A gap is unobserved time. It cannot confirm continuous availability.

[Assessment tests](engine/tests/test_monitor_transition_assessment.py) and [clock tests](engine/tests/test_monitor_transition_review.py) cover midnight, exact departures, different weekend times, missing checks, stale files, discrepancies, expiry, read-only operation and the Windows time zone fallback. [Parity checks](tests/transition.test.mjs) compare browser and Python calculations. [Browser tests](tests/transition.spec.mjs) cover time advances without a new reading, keyboard access, small screens and both downloads in English and Swedish. The tests use isolated clocks and simulated check histories.

### Measure the 14 December transition

Open [Publication timing](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en#publication) or [Publicering och arkiv](http://127.0.0.1:5187/?view=monitor&mode=local&lang=sv#publication) while the local monitor is running. The summary shows the newest advertised edition. If more than one has been recorded, choose an edition to inspect its observations. Expand **Retained checks** for a chronological record in Stockholm time. **Download timing report** saves the full report with UTC timestamps, without passenger data. The [browser checks](tests/lag.spec.mjs) cover keyboard navigation, both languages, mobile widths and the export.

The [browser](src/monitor.ts) independently reconstructs the report from retained checks. If the optional summary is inconsistent, only the timing panel and its download become unavailable. Saved journey decisions never use these measurements.

Run this command from the project folder containing your local monitor history. It reads a consistent snapshot of the existing database without contacting the source, polling, changing the schedule or creating a missing database.

```sh
python -X utf8 -m monitor lag --service-date 2026-12-14
```

The [report](monitor/lag.py) uses 14 December 2026 by default. Choose another ISO date to inspect a different service day. While the monitor runs, the [local status endpoint](http://127.0.0.1:5187/monitor/current.json) includes the same default report as `publicationLag`. All timestamps are UTC check completions. The transition boundary is midnight in Stockholm. The offline archive replay has a simulated clock and never supplies this report.

| Report field | Interpretation |
| --- | --- |
| `checksBefore`, `checksOnOrAfter` | All retained checks on either side of the Stockholm date, including attempts that failed or were held. The two nearest check timestamps show the observation gap around midnight. |
| `coveringChecks`, `currentChecks` | Accepted windows that include the target date without skipping it, and the subset with a fresh version reading and an accepted edition at least that new. A counted window does not guarantee a departure on every line or establish whether a warning is safe. |
| `firstSignal`, `lastBehind`, `spanSeconds` | Earliest retained advertisement of this edition, last subsequent check accepting an older file, and elapsed seconds between them. The clock stops at the last such observation. A missing signal cannot erase an outstanding edition. |
| `acceptedAt`, `acceptedVersion`, `waitSeconds` | First check at or after the signal accepting the target edition or a newer one. A measured wait requires an older accepted file at or after that signal and a later exact match. A match at first sight, skipped edition or missing reading gives no measured wait. |
| `missingSignals`, `unusableChecks`, `longestGapSeconds` | Missing version readings, checks without an accepted file, and longest interval between any two consecutive checks. The first two counts can overlap. |
| `historyPruned` | Older checks have expired. All times and counts describe only retained observations. A remembered signal with no surviving check has no inferred start time. |

An edition stays **pending** after an older file is observed. A matching acceptance closes it as **accepted**. A jump past it closes it as **superseded** and leaves its wait unknown. A signal without any usable observation is **unknown**. A held file never closes a gap. A later matching file can close one even if its own signal is missing, but that check does not count towards `currentChecks`.

The interval from the last older reading to the first qualifying acceptance brackets a change in the monitor's observations. A delayed download, validation failure, or a pause between checks can all widen it. No result here establishes when the provider uploaded a file, continuous archive unavailability, actual journeys, or guaranteed notice. Several advertised editions can overlap, so their times must not be added together. Same-day reissues share the date label. The version signal alone cannot identify a file correction.

Run `python -m unittest engine.tests.test_monitor_lag engine.tests.test_monitor_service` for the [observation and retention tests](engine/tests/test_monitor_lag.py) and the [local HTTP checks](engine/tests/test_monitor_service.py).

## Safeguards and limits

| Situation | What happens |
| --- | --- |
| Same file | Conditional requests reuse the stored validators when available. A matching national SHA-256 suppresses a duplicate comparison. Every check revalidates the rolling service window. A conflicting HTTP 304 fails the check. |
| Same version with different bytes | A new file that passes the checks is compared with the accepted reference and labelled a reissue. The selected routes can still be identical. The monitor rejects a return to a superseded hash or an earlier known modification time for the same edition. |
| Unexpected data | A future version, a file over seven days old, a reversal or an invalid source cannot replace the reference. Missing, regressing and future publication readings are marked unavailable. The last known publication gap survives restarts and history pruning. |
| Coverage warning | A line missing from one file on the same day, or a daily count that halves or doubles, holds the candidate for review. The comparison remains accessible. A day with no service in either source is listed separately. |
| Failed transfer or interruption | Bounded retries handle transient responses. SQLite commits the check, report, source history and reference together. If the checkpoint is busy or the clock moves backwards during a check, the watcher flags the interrupted check and blocks saved journey results until it records a new check. |
| Retention | The latest 60 checks, compressed reports and the accepted reference are kept under `reports/monitor`. One pending candidate can be cached separately for conditional rechecks. Checksums are verified on read. Old comparison links expire when pruned. |

When the same edition stays current, the first eligible check after 24 hours requests the full file even if the server still offers the same validators. This can catch a correction under a reused version or ETag. Failed forced requests also count toward the 24-hour limit. If the server supplies no usable validator, a regular check may need the full file. The monitor only inspects the newest available archive entry in the current or prior month. A change to an older archive after a newer edition appears may go unnoticed. Same-version corrections are tested with simulated responses. The December replay shows a change across dated versions.

The seven-day age and count thresholds are conservative engineering choices. A real service change can also trigger a hold. Smaller data gaps can escape them. If a valid first file has no trips for a required line across the window, the monitor keeps it for rechecking without accepting a baseline. An older edition cannot replace it.

The initial download is a national ZIP. The 10 December check transferred about 70 MB. The source reader limits downloads to 128 MiB and declared expanded contents to 1.5 GiB, filters the selected lines and discards temporary downloads during normal cleanup. It checks the agency, feed version, schedules, stop references and calendars. Hashes detect data changes but cannot authenticate a publisher. The database and review exports are ignored by Git and excluded from the build. If the project is in a synced folder, select an unsynced local folder with `--directory` to keep the checkpoint out of that sync.

## Operations and recovery

Each check ID covers the stored summary, sequence number and report checksum. The monitor verifies those IDs and the order of the retained records when reading history, including on restart. A missing interior record, damaged summary or broken report reference stops the monitor from acting on that history. This can detect accidental changes. It cannot prove the contents are authentic or detect a complete rollback to an older database copy. A damaged history makes the dashboard status unavailable. Stop the watcher, preserve the affected directory for inspection and use a separate directory for a fresh baseline.

On the first check after upgrading, the monitor rebuilds source history from the accepted file, any pending file and up to 60 retained checks. It cannot reconstruct earlier discarded observations. Keep the existing monitor directory. No manual reset is needed. The dashboard can still show a pending version after the first observation has expired, without claiming a detection time.

| Command | Effect |
| --- | --- |
| `npm run monitor:once` | Run one real check. The exit code is 0 for an accepted or unchanged file, 1 for a failure and 2 for a hold. |
| `npm run monitor:status` | Print persisted check history without network access. The running dashboard is the source for the live next-check time. |
| `python -m monitor serve` | Serve retained results without scheduling any network checks. |
| `python -m monitor watch --directory reports/second-monitor --port 5188` | Run an isolated monitor with its own local database. |
| `python -m monitor rebaseline` | Explicitly establish a new reference without comparing it to the old one. This can bridge an expired old calendar after a long interruption. |

Stop the watcher before manual recovery. If a valid candidate was held because the previous calendar no longer covers the selected dates, inspect the files first. The rebaseline command checks the incoming file and records the former reference date without claiming a change across the gap. If a checkpoint fails its checksum, preserve it for inspection and use a new directory. No action here sends a message to riders.

## Verification

Run `python -X utf8 -m validation.endurance --check` for the [extended offline replay](validation/endurance/README.md). Over 113 days and 18 hours of simulated time, the monitor committed 386 checks and produced 112 comparisons. The exercise includes 56 watcher restarts, eight sleep interruptions, 30 duplicate checks prevented and a separate process killed just before commit. All 70 observations requiring a hold withheld the alert preview. The counts come from a synthetic fault schedule. They cannot establish actual uptime or operator reliability.

`npm run releases` reproduces [the seven-file replay](validation/releases/README.md) without a network request. [Recovery tests](engine/tests/test_monitor_recovery.py) cover restarts, invalid validators, older files, repeated hashes, publication gaps and forced downloads.

Run `npm run check`. The [source tests](engine/tests/test_monitor_source.py) simulate HTTP failures, repeated responses, invalid ZIPs and partial files. [Comparison tests](engine/tests/test_monitor_compare.py) include both real December windows. [Transition tests](engine/tests/test_monitor_run.py) cover cached holds, reissues, recovery, corruption, interruption and retention. [Scheduler tests](engine/tests/test_monitor_service.py) use a controlled clock and an actual loopback server. [Browser tests](tests/monitor.spec.mjs) cover publication lag, connection loss, evidence links, stop filters, keyboard navigation and automated accessibility checks. The build replays committed data offline. CI does not poll the live archive or deploy the site.
