# Which published changes could the files show?

**The timetable files support some advance comparisons and leave others unresolved.** A useful review tool needs to make that distinction visible. These tests measure agreement with selected published examples. They do not measure passenger demand or overall network accuracy.

| Test | Result |
| --- | --- |
| [October 2024 notice](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/bussnyheter-21-oktober/) · 9 and 17 October files | 6 of 12 matched. Six previously scheduled times remained in the later file. |
| Secondary check · 9 and 21 October files | 6 of 12 matched. The version dated 21 October was archived after the change. |
| [December 2026 notice](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/) · 3 and 10 December files | 4 of 7 matched, 2 withheld for review and 1 unconfirmed. |
| Secondary check · both dates from the 10 December file | 5 of 7 matched, 1 withheld for review and 1 unconfirmed. |
| [Three manually checked cards](../README.md) · passenger times against the 10 December file | All 9 dated departures and arrivals agreed. Two dates had multiple records with the same times. |

## Reproduce the results

Use Python 3.11+ from the repository root. Five [small archive extracts](SOURCES.md) are included for offline replay under the [GTFS Sverige 2 data terms](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/). No account or network is needed for the replay.

```sh
python -X utf8 -m validation.archive.replay --check --output reports/archive
npm run benchmark
```

The Python command compares all journeys on the selected lines, prints the result for each notice example and saves four reports. The optional `--check` flag fails if any observed example changes category, including known misses. The second command checks the pilot against the recorded planner observations and independently looks for its departure and arrival times in the archived schedule.

Run `npm run dev` and select **Compare schedules**. The build prepares the same four reports from the ZIPs. Use **All records** to investigate specific departures, including those with no detected change. Each candidate is a journey record. A review involving three possible matches and one earlier record can produce four rows. Counts across the two file choices overlap.

Open **[Quality review](../../QUALITY.md)** for the same selected comparison. The 3 and 10 December files yield 52 withheld records grouped into three cases plus a separate unconfirmed notice for Kallinge F17. Each October report includes six notice disagreements. The added cases leave the original matching scores unchanged.

## October 2024

The [answer key](holdout.json) records the twelve examples with explicit clock times in the operator notice, before the first October comparison. The line 150 paragraph had no precise time pair and is excluded. We compared Monday 14 with Monday 21 October. This is a separate historical timetable release from the one used to design the rider pilot.

| Line and notice boarding location | Expected change | Result in both comparisons |
| --- | --- | --- |
| 6 · Verkö färjeterminal | 23:35 → 23:20 | 23:35 still shown |
| 7 · Karlskrona centrum | 07:44 → 07:39 | 07:44 still shown |
| 8 · Hästö | 07:30 → 07:25 | 07:30 still shown |
| 154 · Hasslö Horn | 07:10 → 07:01 | 07:10 still shown |
| 172 · Fur | 09:45 → 09:34 | 09:45 still shown |
| 172 · Holmsjö | 16:45 → 16:55 | 16:45 still shown |
| 250 · Ronneby resecentrum | 06:42 → 06:50 | Matched |
| 256 · Listerby E22 | New 16:12 | Matched |
| 320 · Karlshamns resecentrum | New 15:40 | Matched |
| 320 · Bräkne-Hoby | New 16:23 | Matched |
| 2 · Sölvesborgs resecentrum | 06:23 → 06:21 | Matched |
| 2 · Hörviks hamn | 06:50 → 06:48 | Matched |

The first run recognized one example using the initial stop names. We reviewed the archive labels and added explicit display-name mappings in the [scorer](replay.py), including Ronneby station and Hörvik hamn. Six examples then matched. Those mappings and the launch-date replay are post-inspection analysis. The engine itself receives no expected times or stop aliases. The six remaining discrepancies may reflect differences in coverage, revisions or published plans. These files cannot establish which times passengers actually experienced.

## December 2026

The [seven selected expectations](expected.json) cover Monday 7 versus Monday 14 and Saturday 12 versus Saturday 19. The operator timetable starts on the 14th. The first affected weekend follows five days later.

| Line and boarding location | Expected change | 3 → 10 December files | 10 December file alone |
| --- | --- | --- | --- |
| 150 · Kallinge torg | 06:08 → 06:00 | Withheld | Withheld |
| 600 · Ronneby Resecentrum | 05:30 → 05:28 | Withheld | Matched |
| 1 · Lyckeby Slottsbacken | New 05:16 | Matched | Matched |
| 682 · Ryd bussterminal | 17:00 → 17:05 | Matched | Matched |
| 630 · Norra Vilboken | 06:55 → 06:52 | Matched | Matched |
| 5 · Karlshamn Resecentrum | New 16:00 | Matched | Matched |
| 1 · Kallinge F17 | 07:36 → 07:43 | Unconfirmed | Unconfirmed |

**Line 150.** Three active trip IDs show 06:00 at Kallinge torg and 06:43 at Bergåsa station on the 19th. The passenger-facing times agree with the planner. The records cannot establish a unique successor for the earlier 06:08 journey. The engine leaves the pairing open.

**Line 600.** The 3 December file has no active line 600 service on 7 December. The 10 December file shows 44 trips on that same Monday. A first pass produced 44 apparent additions. The coverage check now withholds them. Comparing the two Mondays within the latter file shows the two-minute shift at Ronneby. This example informed development of the guard.

**Line 1 at Kallinge F17.** A 07:36 → 07:43 pair appears under Ronneby Flygplats. Kallinge F17 is separately named in the file. The times alone do not justify substituting one boarding stop for the other. The line 1 addition from Lyckeby is a different journey.

## Scoring and limits

A match requires the correct line, date pair, boarding location, regular pickup, exact time and the appropriate matched or added record. The scorer also checks onward calls for the destinations listed in its mapping. A path change can still contain the correct change at a shared stop. The scorer measures the published boarding change, without certifying the entire trip. An uncertain relevant record is withheld. Other misses remain unconfirmed. The [nine passenger checks](pilot.py) ask a separate question about stop-to-stop times, without requiring unique trip IDs.

An announcement is a selection of changes. It does not label every unchanged trip or every altered stop. Consequently, these ratios cannot be used to calculate network precision, false-positive rates or overall recall. The [synthetic challenge](../challenge/README.md) supplies controlled negatives and ambiguity tests. The built-in comparisons have no subscription or notification path.

The next useful experiment is to preserve dated versions through a future release and independently label a sample of changed, unchanged and disputed departures before running the engine. Record when each change first appears. A download date by itself cannot support a warning lead-time promise.
