# Synthetic timetable challenge

This offline check compares two fictional GTFS schedules for Thursday 17 December and Thursday 24 December 2026 in Stockholm local time. No passenger or operator data went into these fixtures. This is a regression test. It cannot establish real network accuracy, publication lead time or passenger demand.

Run these commands from the repository root with Python 3.11 or newer.

```sh
python -m validation.challenge
python -m unittest validation.challenge.test_scoring
python -m validation.challenge --output local-notes/challenge.json
```

The last command writes the comparison for a local demonstration after a passing run. It labels the source as synthetic. The two GTFS archives exist only in a temporary directory.

## What the cases test

The schedules use different trip, route and stop identifiers. Each journey calls at three stops seven minutes apart. The feeds include quoted Swedish names and reverse the order of many trips.

| Line | Situation | Expected result |
| --- | --- | --- |
| 21 | A 06:10 trip moves to 06:04 and a 06:29 trip appears | One earlier trip and one addition |
| 22 | The 07:46 trip disappears | One removal |
| 23 | A new line offers an 08:12 trip | One addition |
| 24 | The 09:01 time survives the identifier changes | One unchanged trip |
| 25 | 10:00 and 10:10 become a single 10:05 departure | Withhold all three candidates for review |
| 26 | The 11:08 outbound moves to 11:15 while the return already leaves at 11:15 | One later and one unchanged trip |
| 27 | A calendar exception removes the Thursday 12:02 and activates a Saturday 12:13 | One later departure on this date |
| 28 | The 24:09 moves to 23:59 on the service clock | Ten minutes earlier, crossing midnight |
| 29 | Two towns use the same public line number | Solås stays at 13:20 and Månås moves from 13:35 to 13:30 |

## How scoring works

The [answer key](expected.json) was recorded before running the engine. Its columns are public line, classification, prior trip ID, next trip ID, prior departure and next departure. A missing side is explicitly null. The [fixture writer](fixtures.py) does not import the answer key or matching code. The comparison receives only the two archives and the date pair. These examples are public and can be studied during development, so they cannot substitute for a separate evaluation on untouched historical data.

The scorer checks both IDs, both departures and both arrivals at second precision, along with line and classification. Every arrival is 14 minutes after departure. Order is irrelevant and duplicate rows count as extras. Any missing or unexpected record fails the command.

The 14 expected records comprise eight changes, three unchanged controls and three candidates for review. A wrong warning counts as an incorrect warning and any expected change it failed to identify also counts as a miss. Withholding a confirmed change counts as a miss. Withholding an ambiguous candidate earns no credit in the correct warning count.
