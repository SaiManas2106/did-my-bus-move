# Two routes the checker had never scored

**The first test answered 9 of 35 questions. The station retest answered 27. Eight changed times still have no decision.** Open **Historical accuracy → 350 & 370** and select **First test** or **Station retest**. The download contains both results and the November control. Each case links back to the operator's two timetable pages.

| Comparison | Changes found | Correctly quiet | False warnings | Wrongly quiet | Held | Unavailable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 July to 13 November, first test | 6 / 28 | 3 / 7 | 0 | 0 | 2 | 24 |
| Same cases, station retest | 20 / 28 | 7 / 7 | 0 | 0 | 5 | 3 |
| 13 to 20 November, first test | — | 11 / 30 | 0 | 0 | 0 | 19 |
| Same control, station retest | — | 30 / 30 | 0 | 0 | 0 | 0 |

All dates are Fridays in 2026. A dash means no times changed in the printed control. The first run alone tests the previous checker on new line numbers. The retest reused the examples after we investigated stop names. The 35 questions come from 17 published journeys. The 30 controls come from 16. A single departure can answer several rider questions. The absence of false warnings in these samples cannot predict a network-wide rate.

- **Line 350** improved from six to 17 detections out of 24 changes. It confirmed six of six retained times after the station check. Its separate control improved from 11 of 26 to 26 of 26.
- **Line 370** initially answered none of the five questions. The retest detected three of four changes, confirmed the one retained departure and kept all four separate controls quiet. Case **W31** is the 07:05 from Tingsryd towards Karlshamn. In November the nearby direct option is 07:02.

## Why the first checker struggled

The first run could not identify the printed stops for 23 of the 35 festival comparisons. A station name changed or the operator used a different spelling. At **W31**, for instance, the timetable says Tingsryd terminal and the archives say Tingsryd busstation. The [station rules](../../src/stopIdentity.ts) now use these narrowly scoped identities.

| Printed name | Names in the national files | Stop ID | July latitude and longitude |
| --- | --- | --- | --- |
| Karlshamns resecentrum | Karlshamn station, Karlshamn Resecentrum | 740000073 | 56.176512, 14.868018 |
| Sölvesborgs resecentrum | Sölvesborg station, Sölvesborg Resecentrum | 740000079 | 56.049941, 14.582737 |
| Tingsryd terminal | Tingsryd busstation | 740000385 | 56.523998, 14.975528 |
| Pukaviks rondell | Pukaviks rondell | 740032600 | 56.167189, 14.680833 |

The [coordinate check](test_study.py) verifies the four areas in all five samples. The browser requires the expected IDs and unambiguous names in both editions. On 350 an alias needs an ordered trip through Norje Bro and Ysane kyrka, plus Pukaviks rondell for the full journey. On 370 it needs Plogvägen, Gäddeviksås vägskäl and Asarum Storgatan in order. The reverse direction needs the reverse order. A conflicting literal name, a new stop ID, a repeated landmark or an absent direction prevents the alias. These names do not apply to other routes or operators.

## Why eight changes remain open

**W25, W02 and W14** describe one morning column in the [festival timetable, page 1](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/regionbuss_350_260714_260719.pdf#page=1). Both operator PDF formats agree. In the 14 July national file, a line 350 journey serves those four stops ten minutes earlier. We checked the following two editions after scoring and found the same discrepancy.

| Stop | Published time | National files dated 14, 15 and 16 July |
| --- | ---: | ---: |
| Karlshamn | 06:42 | 06:32 |
| Pukaviks rondell | 07:09 | 06:59 |
| Ysane kyrka | 07:22 | 07:12 |
| Sölvesborg | 07:32 | 07:22 |

The three editions show trip `22583350000003` on 17 July. The archive does not confirm the requested minute. Neither source establishes what actually ran. The method keeps all three questions unavailable and excludes the follow-up files from the score. W35 also shows a first-departure discrepancy on line 370. The printed festival grid starts the studied direction at 15:10 and the archive includes 06:00. Both support the specific 15:10 question.

For **W02 and W14** the query starts at 07:00 at Pukaviks rondell. The 06:59 in the archive falls one minute before that cutoff. This is why the first eligible archived departure in the comparison table is 08:51.

**W05 and W17** refer to 16:31 at Pukaviks rondell. The later file has a bus at that time heading back towards Karlshamn. The checker holds a lone opposite-direction record in the later file. **W07, W19 and W32** have no suitable November option within the original two-hour window. The study keeps that limit unchanged.

[Desktop example](../../examples/West-en.png) · [Swedish phone example](../../examples/West-sv.png) · [All results](result.json)

## Reproduce the study

The [selection plan](PLAN.md) was recorded at `2a6e022` and the [printed readings](SOURCES.md) at `0be7166`. The [first predictions](first.json) were produced with an isolated copy of the published checker at `41b823b` and committed at `a0d4588` before changing the station rules. Only the line, operator, dates, printed endpoints and old departure enter a prediction. Expected outcomes are joined afterwards. The same weekday control uses November documents on both sides.

Run `npm run west` offline to validate all five distributed samples, compare the pre-update predictions with the saved answers, verify the current predictions and regenerate the two app comparisons. Run `python -X utf8 -m unittest validation.west.test_study` for the label, input, coordinate and discrepancy checks. To recreate every slice, put the original files together under `local-notes/west-archive` and run `python -X utf8 -m validation.west --check --originals local-notes/west-archive`. This extra verification uses a temporary folder. The national files are [GTFS Sverige 2](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).

| National file | SHA-256 | Distributed sample | SHA-256 |
| --- | --- | --- | --- |
| [20260714](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260714.zip) | `64c3d441c268d64d68cf3a7c372d27cb50fb5e90ca6132c700698698c3d8f449` | [350 and 370](fixtures/blekinge-20260714.zip) | `7ae225ae3e0dc7718ea53f287ce7b26aaef089786a4c52bd16a04e610699d5f7` |
| [20260715](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260715.zip) | `f5f581697a899642c159127ef93bfe5f2dd7ff8817183bd633381ef9b92a7707` | [350 and 370](fixtures/blekinge-20260715.zip) | `143c5d2573274974fee147e022c6d68fdcb024fbc3c6f91d74ad20a6575ccc07` |
| [20260716](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260716.zip) | `aacd9ce78555e5da355223b094513cc2ae22921578220e8624efb10d8dffe4f6` | [350 and 370](fixtures/blekinge-20260716.zip) | `a0f6bcf3d6732d29e0c8491a5dc081d0cfd1fbe0b8b8e822a014a0818272edaf` |
| [20261109](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261109.zip) | `056a126ebbb51a1423b3cd9c967483fd3c7a141ae8fa92cfc2ad1e1135f339bf` | [350 and 370](fixtures/blekinge-20261109.zip) | `d3250c84785609d79fdb0c607729679e1d6fb0a5a5665b8abfe3ff6e9bec6275` |
| [20261117](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261117.zip) | `910fe7366a7d300b73606466c1c087d966b02840520fb30071844751e5ce58e0` | [350 and 370](fixtures/blekinge-20261117.zip) | `62b85b1a6efaf61d268792cd48e55c54ef4d3c25c3f332e230cbeaca2dadcf1f` |
