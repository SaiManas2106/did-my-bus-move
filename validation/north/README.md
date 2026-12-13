# A first test on lines 120 and 172

**The published checker answered six of 23 questions in the change comparison and 11 of 24 in the control.** The checker recognized too few stops to support a general alert service. The low coverage is the central finding. The two routes had no earlier boarding scores in the pilot. The July festival and some of the archive editions were familiar.

Open **Historical accuracy → 120 & 172**. Try **N13** for the difference between the two times at Rödeby, **N12** for a confirmed change and **Z18** for a question the checker could not answer even when the printed times remained the same.

[English example](../../examples/North-en.png) · [Swedish phone](../../examples/North-sv.png) · [Full result](result.json)

**Separate [stop identification retest](STOPS.md).** Checking the ordered stop IDs in both editions raised coverage from 6 to 18 of 23 and from 11 to 23 of 24. The six remaining gaps involve printed and archived minutes. The original figures below stay frozen. The [retest](retest.json) uses the same questions after seeing the gaps.

| Friday comparison | Line | Changes found | Correctly quiet | No answer | False warning | Wrongly quiet |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 31 July → 20 November | 120 | — | 0 / 2 | 2 | 0 | 0 |
| 31 July → 20 November | 172 | 3 / 15 | 3 / 6 | 15 | 0 | 0 |
| 20 November → 4 December | 120 | — | 0 / 2 | 2 | 0 | 0 |
| 20 November → 4 December | 172 | — | 11 / 22 | 11 | 0 | 0 |

All dates are in 2026. A dash means there were no printed changes on that row. Twelve of the 15 changed departures remained unanswered. The absence of observed false warnings across the decided cases does not establish a low network-wide rate. Several stop pairs refer to the same bus. The two comparisons share the November timetable.

## What prevented a decision?

- **Names.** Twelve questions in each comparison used Brömsebro or Holmsjö. The national files list Brömsebro E22 (740000597) and Holmsjö station (740000771). The app shows these possible matches for investigation. The original decisions stay unavailable. Neither name is automatically substituted.
- **Rödeby in July.** [The operator's Friday grid, page 4](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_172_260729_260801.pdf#page=4) shows 08:25, 12:27, 15:27, 18:25 and 22:50 from Rödeby centrum. Each has a direct 172 record one minute later in the national archive. Both sources agree on the 16:28 boarding. A line 4 continuation at a change of line is particularly sensitive to the distinction between arrival and departure.
- **Rödeby in November.** [The regular grid, page 3](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_172_260810_270613.pdf#page=3) gives 17:03 towards Spjutsbygd. The earlier national file in the control lists a direct departure at 17:10 instead.

The review shows an exact archive name at a candidate ID, or eligible direct trips within ten minutes of the printed time in the original file. This happens after scoring. It neither links trips nor changes the matching rules. A nearby record cannot establish what ran. The separate first-departure diagnostic starts at each question's original minute.

## Reproduce the checks

1. The [selection plan](PLAN.md) was committed at `6a3dcc5`. The [operator readings](printed.json) and [exclusions](READINGS.md) were committed at `329a888`. Each edition has links and hashes for the grid and accessible PDF.
2. The checker at `a25ea7c` received only operator, route, printed endpoints, old minute and travel dates. The [raw decisions](first.json) were committed at `fb514b0` before scoring. The baseline uses no route-specific tuning for these lines.
3. Run `npm run north` offline to rebuild the comparisons, verify the input hashes and compare every prediction and scored case with the frozen records. Run `python -X utf8 -m unittest validation.north.test_study` for the selection, negative and denominator checks. Preserve these files if a later method is tested.
4. To recreate the slices from the [CC0 national archive](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/), place the three original ZIPs under `local-notes/history`. Run `python -X utf8 -m validation.north.rebuild local-notes/history`. The script uses a temporary folder and checks the regenerated files against the hashes below.

| National file | SHA-256 | Regional sample | SHA-256 |
| --- | --- | --- | --- |
| [30 July](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260730.zip) | `e2574bb16203419b1b97f440f787c8f639b3c04aad0ed37cd14c259ed769df8d` | [120 and 172](fixtures/blekinge-20260730.zip) | `538544a0a8beb1d45584177ce6d409efe16c035cde479a72f3662fe006521305` |
| [19 November](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261119.zip) | `40dab870f25ede0dc77831de6b5b25d9525edfd50d17fcfc8850c87b2dbb01d2` | [120 and 172](fixtures/blekinge-20261119.zip) | `731fc14604b653d4cb9fbe8835e04eecd7f03b48a2e2e4ba83edf5007dc630cb` |
| [3 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip) | `522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7` | [120 and 172](fixtures/blekinge-20261203.zip) | `6fa64952fcd0c81d1753ae66b34ba601d1f9e2c35791c7e1ab9be6e19aef6837` |
