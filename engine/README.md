# Comparing two GTFS schedules

The engine reads two static GTFS ZIPs on your computer. Each result describes a scheduled journey for two explicit service dates. All results are candidates for review. The engine cannot observe whether a bus ran, interpret a passenger's routine, or send an alert.

## Run an example

Use Python 3.11 or newer from the project root. No Python packages or accounts are needed.

```sh
python -m engine validation/archive/fixtures/blekinge-20261210.zip validation/archive/fixtures/blekinge-20261210.zip --pair 2026-12-07 2026-12-14 --route 600 --board "Ronneby Resecentrum" --output reports/ronneby.json
```

Open **Compare schedules** in the [local app](../README.md#try-it-locally), choose **Open report**, then select `reports/ronneby.json`. The two Mondays come from a single snapshot. Expand the 05:30 → 05:28 comparison to inspect the two journeys. Input files remain local. The app renders a report in memory and discards it when you leave the comparison page.

To compare different releases, pass two different ZIPs. Repeat `--pair` for several dates and `--route` for several public line numbers. Select one operator by name or agency ID with `--agency` when using a national file. An operator name is preferable if IDs changed. Use the same weekday on both sides. Equal dates compare revisions to a single service day. Different dates can reflect school terms, weekends, holidays or actual timetable changes. Interpret them with an operator calendar.

```sh
python -m engine validation/archive/fixtures/blekinge-20261203.zip validation/archive/fixtures/blekinge-20261210.zip --agency Blekingetrafiken --pair 2026-12-07 2026-12-14 --pair 2026-12-12 2026-12-19 --route 1 --route 600 --route 150
```

The default target is `reports/comparison.json`. Successful runs replace the selected JSON file atomically. Use a new filename to retain a previous result. A failed comparison exits with an error and leaves the previous report untouched. Use files from known sources with the GTFS tables at the ZIP root. The [archive guide](../validation/archive/SOURCES.md) describes the included CC0 samples.

## What the engine compares

1. **Service dates.** [The reader](gtfs.py) applies weekday flags, then adds or removes service using calendar exceptions. It also accepts exception-only calendars. Service-day seconds preserve times beyond midnight. In the [GTFS convention](https://gtfs.org/documentation/schedule/reference/), 24:10 is 00:10 on the following calendar day.
2. **Candidate journeys.** [The matcher](match.py) groups by public route label. It checks operator, direction when available, and ordered stop names with station coordinates within 250 metres. Names use normalized Unicode, case and whitespace. Without coordinates it also requires equal stop IDs. Trip IDs identify records inside each source and play no role in ranking.
3. **Comparisons.** The same ordered stops are preferred. A changed path requires a shared endpoint, two or more shared calls and an ordered sequence similarity of at least 0.75. The candidate search looks within one hour of the origin time. A matched pair may differ by at most 30 minutes at every comparable shared call. The score averages the median and maximum absolute time differences in seconds, with a three-minute penalty for a different path.
4. **Uncertainty.** Both sides must select each other. A runner-up must be worse by at least three minutes or half the best score, whichever is greater. Paired trips are removed and the remaining options reconsidered. Ties, duplicate endpoint/time groups, suspect coverage and unreliable endpoints go to review. Unpaired identical stop sequences with large shifts also go to review. A public line with over 250,000 candidate pairs in the search window is withheld to bound workload. These are engineering choices, without calibrated probability estimates.
5. **Boarding stops.** With `--board`, the full journeys are paired first. Each side is then compared from the exact selected stop to the end of the journey. A repeated boarding stop, an unavailable or estimated departure, or a stop missing on one side requires review. A missing match on every journey raises an error. Without this option, the displayed shift applies to the origin and may differ at intermediate stops.

## Checking a particular departure

Open an unfiltered comparison in **Compare schedules → Check a departure**. Omit `--board` when generating the report. That option trims the evidence to a single stop. Use the date pair, line, stops and time selectors in the app instead. The full report remains in memory. Filters on the results table have no effect on the check.

The [boarding check](../src/boarding.ts) takes the validated report and looks for a unique old boarding, the destination later in the same journey and ordinary boarding and alighting permissions. It checks stop names and IDs across both dates. Repeated stops, conflicting records, missing coverage and uncertain times can block an answer. A clear same-time departure can still exist when there is no unique pairing of entire trips. If the time is absent, a change requires an unambiguous alternative within two hours. That window limits the search and has no statistical calibration.

The [historical study](../validation/boarding/README.md) uses the original stop rules. The [regional and Karlshamn retests](../validation/extension/README.md) run the checker with additional verified stop identities. The [registry](../src/stopIdentity.ts) requires route, direction and stop evidence from both files before accepting a reviewed name.

For a ride spanning multiple trip records, a full report can carry [explicit in-seat evidence](THROUGH.md) in an optional `through` array. The checker requires a qualifying link at every boundary on the same line. A shared time or a shared vehicle alone cannot confirm a through ride. The dated historical samples contain no qualifying links. Synthetic tests exercise acceptance and refusal. All outcomes describe the supplied schedules only.

## Reading the JSON

Each report contains a version, SHA-256 digests of the two input ZIPs, compared dates, optional boarding filter, category totals and rows. Each row gives the schedule dates, line, classification, reason and the two journey records when available. Stop tuples contain name, arrival seconds, departure seconds, regular pickup, regular drop-off and whether the time is exact. A missing time is null. The parallel `stopIds` array retains the source stop ID at each position. The interface accepts at most 32 MiB, 20,000 rows and 500 stops per trip. Narrow large reports by operator, route or date.

The `quality` section holds the feed versions, declared coverage dates and [grouped cases](../QUALITY.md). Each case references zero-based row indices for one operator, route and date pair. A conflict points to the first differing call within a duplicate departure group. Its index is zero-based in JSON and one-based on screen. Coverage counts are ordered by service date, then file A and file B. A null count means that day was unavailable. The engine groups unresolved trips before applying `--board`, so a filter on Rosenholm retains the competing Silleboda records. Coverage cases retain the selected journeys and full-line counts. Only the separate archive replay attaches curated notice disagreements. Review decisions are stored separately by the browser.

| Category | Meaning |
| --- | --- |
| `earlier`, `later` | Matched journeys with different departure times at the selected origin |
| `changed` | Same departure, other timing or timepoint information changed |
| `stop_pattern` | The stop sequence or boarding conditions changed. This category takes precedence over a simultaneous shift. |
| `added`, `removed` | Only one schedule has a matching record. Check coverage before treating this as a service change. |
| `review` | A confident pairing was withheld. At most five example counterpart IDs are shown. |
| `unchanged` | The matched stops, access and times agree in these files. Later operator corrections may exist. |

The engine handles bus types 3 and 700–799. It rejects active frequency-based schedules and unsupported on-demand windows. It uses parent stations where available, so platform changes can be missed during pairing. Renumbering, operator changes, partially populated feeds and short-turn services can lead to incorrect or missed pairings. A whole day with no selected service is rejected unless overlapping snapshots establish a coverage discrepancy for every affected line. In that case all affected records go to review. The cross-file gap check cannot detect every missing trip.

## Verification

Run `npm run test:engine` for the reader, matcher, CLI and synthetic scoring tests. Run `python -X utf8 -m validation.archive.replay --check` for archived examples. The [historical evaluation](../validation/archive/README.md) lists the disagreements. A green check means the recorded outcomes were reproduced, including known misses.
