# A one-minute revision and two files with conflicting dates

A passenger boarding line 150 at **Karlskrona Kungsplan** on Monday 14 December 2026 would see 06:42 in the 3 December edition and 06:41 in the 4 December edition. The bus still leaves Kallinge torg at 05:45 and arrives at Karlskrona centrum at 06:44. The first changed sample is dated ten calendar days before travel. No publication timestamp or actual warning period was measured.

In **Timetable monitor → Archive replay**, expand **Archive checks · Line 150**. It is separate from the interactive three-check demo. The [observations](result.json) preserve the service date, the release's internal date and the reference kept after each check.

![The two date conflicts leave the accepted file at 6 December until the 9 December check](../../examples/December-en.png)

| National filename date | Version in feed_info.txt | Karlskrona Kungsplan | Accepted file after check |
| --- | --- | --- | --- |
| 3 Dec | 3 Dec | 06:42 | 3 Dec |
| 4 Dec | 4 Dec | 06:41 | 4 Dec |
| 6 Dec | 6 Dec | 06:41 | 6 Dec |
| 7 Dec | 6 Dec | Held | 6 Dec |
| 8 Dec | 7 Dec | Held | 6 Dec |
| 9 Dec | 9 Dec | 06:41 | 9 Dec |
| 10 Dec | 10 Dec | 06:41 | 10 Dec |

The [December directory](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/) listed no file for the 5th during collection. Both mismatched files failed version validation before any trip could be considered. We kept the original bytes and names during the audit. No mismatch was silently repaired. The 9 December comparison used the 6 December reference after reopening the database.

## What was tested

The [replay](__main__.py) uses the production date validator, boarding permissions, service calendar, seven-day comparison, coverage checks and SQLite checkpoint. Each observation reopens the store in a private temporary directory. The observation times are simulated at 09:00 UTC on the filename dates. The selected travel window is 14–20 December. An accepted edition is an update even if the tracked stop time stays the same.

For each eligible file the test selects the only exact regular line 150 trip from Kallinge torg at 05:45. It reads the unique pickup at Karlskrona Kungsplan and the permitted alighting time at Karlskrona centrum. The 42-call trip has ID `102150000001000001` in all five accepted files. Every updated monitor report is checked against the selected trip and the two input checksums.

In a separate 11–17 December window, the 3 December file has zero line 600 trips on 11 December and the 4 December file has 44. The monitor flags missing coverage and keeps the original reference. An apparent addition of 44 services is insufficient evidence of an actual timetable expansion.

The replay confirms a real schedule revision and recovery after a metadata conflict. It cannot establish an operator's intent, a late publication, a same-day reissue in the real feed or actual service. [Synthetic recovery tests](../../engine/tests/test_monitor_recovery.py) separately exercise corrected bytes under an unchanged version, stale validators and attempted rollbacks. No alerts were sent.

## Reproduce the checks

Run `npm run releases` from the repository root. Distributed files for the 7th and 8th contain **only the exact feed_info.txt member** from each national ZIP. Other samples include the complete agency lines 1, 150 and 600. All derive from [GTFS Sverige 2](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).

| Original archive | SHA-256 | Local sample | SHA-256 |
| --- | --- | --- | --- |
| [sweden-20261203.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip) | `522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7` | [blekinge-20261203.zip](fixtures/blekinge-20261203.zip) | `b409baff7f3a641d3bbbb6e1f5771dd8d2178176f2d3a3941635a04be898b913` |
| [sweden-20261204.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261204.zip) | `8db03ec132d79cc3f6bf1ee9dad395cc2dedfdf144cc09c0ef2e032092c3b5e8` | [blekinge-20261204.zip](fixtures/blekinge-20261204.zip) | `64a4822466a72f61bc448f7df6014a3392cd7703463c5ac1dce58a2226a24db9` |
| [sweden-20261206.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261206.zip) | `1eb22be876bab90fa00861b902b10610427ebc5305b81d60bbb6b8e4ce9e27d4` | [blekinge-20261206.zip](fixtures/blekinge-20261206.zip) | `f8d859e791452cb710bc9027a9026a932e2a7f6134e98060c5b8382b069d1f90` |
| [sweden-20261207.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261207.zip) | `b4ea56b2e8f0f71e29e2749b3ac42e4158ecc8af87067d54713169a7bf9b6ea6` | [blekinge-20261207.zip](fixtures/blekinge-20261207.zip) | `e048408102b1022bcea05fbf4fdf864dea25c810ffe45505e37bba131bfb97d6` |
| [sweden-20261208.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261208.zip) | `6d28a968079c91df3e6ea1cf9dbc331b9e8bfefd3ee63d4a49437919051fec20` | [blekinge-20261208.zip](fixtures/blekinge-20261208.zip) | `772369f2d641b66145310e733b6e3f5a16af2c95a578f5af50a1957a128f98d4` |
| [sweden-20261209.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261209.zip) | `0cab5142567f86b00976c8fc9bcb3e0abba9e82a1a73447b1a093b71a26b8821` | [blekinge-20261209.zip](fixtures/blekinge-20261209.zip) | `dab73d35134ff223bb32131c3ec93649f4ebdd35c7279d9edb43c5b266ce53f0` |
| [sweden-20261210.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip) | `ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d` | [blekinge-20261210.zip](fixtures/blekinge-20261210.zip) | `ad7f8aba40d5bc16ae38b2f28e8c43747c7a3f3861eb04a7fb65068d53a54e52` |

To repeat the full-file audit, save each original under its filename in `local-notes/history`. Run `python -X utf8 -m validation.releases --originals local-notes/history --check`. The command verifies all [original hashes](sources.json), rebuilds the five timetable samples and verifies the other two metadata members and the reason for rejection. It does not touch the live monitor database.
