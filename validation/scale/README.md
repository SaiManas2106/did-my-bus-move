# How many new boarding questions could the checker answer?

The [first run](result.json) covered **978 of 2,424 questions (40.35%)** across 68 previously unused line and stop pairs. All 978 verifiable decisions agreed with the operator reference. It found 596 of 1,815 missing minutes and confirmed 382 of 604 retained ones. Another 1,441 questions received no answer. Five raw warnings about a single [ambiguous holiday trip](REGIONAL_READINGS.md) cannot be marked correct or incorrect from that reference. They contribute no accuracy credit and stay in the coverage denominator.

**The 95% coverage target failed.** Zero observed errors on scored decisions cannot guarantee future performance. The five ambiguous warnings are a separate safety failure in the first run. Passenger delivery is disabled.

| First run | Questions | Answered | Coverage | Changes detected | Same minute confirmed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Urban | 1,673 | 633 | 37.84% | 450 | 183 |
| Regional | 751 | 345 | 45.94% | 146 | 199 |
| Holiday | 2,209 | 770 | 34.86% | 596 | 174 |
| Saturday control | 215 | 208 | 96.74% | 0 | 208 |

The first two rows split the sample by area. The last two split the same questions by date. They cannot be added together. The test counts directed stop pairs and minutes, so several questions may describe one bus. Two routes account for 1,725 questions. The two operator formats may use the same underlying data. This is a test of timetable comparisons, with no passenger feedback or observations of vehicle movements.

## Retest on the same questions

The [retest](retest.json) answered **2,215 of 2,424 questions (91.38%)**. It detected 1,672 of 1,815 missing minutes and confirmed 543 of 604 retained ones. No scored decision produced a false warning or incorrect confirmation. The retest withheld all five uncertain warnings as well. The 95% target would require 2,303 verified answers. The gap is 88.

The six [verified stop names](STOPS.md) let the checker retry 1,104 questions. Of these, 960 yielded an answer from the ordinary comparison. A [full line check](PROOF.md) resolved 277 more, including 116 after the name check and 161 that already had identified stops. The direct minute must be supported independently of any printed outcome. These are retrospective research rules restricted to authenticated comparisons. They cannot produce saved passenger advice.

| Why 209 questions remain open | Count |
| --- | ---: |
| [Line 8 daytime gap](EIGHT.md) on 19 December | 93 |
| No matching line 240 in the operator files | 45 |
| No later service in the selected file on 129 or 174 | 24 |
| Partial journeys on lines 1 and 2 | 20 |
| Ronneby line 4 endpoint unavailable | 12 |
| Line 370 lacks a corroborating nearby option | 10 |
| [Line 150 holiday footnote](LATE.md) | 5 |

The five last questions concern one journey. The separate advice safeguard covers all downstream pairs along its 41-stop path. The line 8 gap also blocks otherwise decisive daytime advice on 17–20 December. The [dated planner](DAYTIME.md) corroborated all 47 original line 8 journeys. This explains the 93 holds without filling the missing day in either archive. Re-run the checks with `npm run scale` followed by `node --experimental-strip-types validation/scale/audit.mjs`. The latter authenticates all 11 available comparisons and verifies the retest in both row orders. Three groups without comparable service remain in the denominator.

## Follow-up on 15 December

The [review of the 209 unanswered questions](review.json) supports **158 additional comparisons within the original operator**. The [line 8 review](RECOVERY.md) accounts for 93. The [remaining review](RESIDUAL.md) accounts for another 65. In all, 2,373 of 2,424 questions (97.90%) have timetable support, including 1,774 changes and 599 retained minutes. This combines the 2,215 automated retest answers with additional dated evidence. It does not raise the automated score or authorize any passenger advice.

The remaining 51 include **45 outside the selected operator**. Kronoberg's files support 42 of these separately. Nine questions remain unresolved across both operators. They include five tied to a holiday note, two with a boarding restriction and two with an unconfirmed earlier departure time. The [combined check](review.py) requires exactly one record for each hold, rejects errors against the original reference and prevents reassigning Kronoberg answers to Blekingetrafiken. Open **12 timetables** to filter them or download the separate evidence. Run `npm run scale` to reproduce the review offline.

## What was locked

The [plan and urban selection](https://github.com/SaiManas2106/did-my-bus-move/commit/800ca81) and [regional selection](https://github.com/SaiManas2106/did-my-bus-move/commit/538c9c6) preceded their respective departure readings. Separate machine-assisted readers compared 12 timetable documents in two formats. The [urban](URBAN_READINGS.md) and [regional](REGIONAL_READINGS.md) references were saved before generating [unscored predictions](https://github.com/SaiManas2106/did-my-bus-move/commit/af30536). The [first score](https://github.com/SaiManas2106/did-my-bus-move/commit/9a166d2) preceded follow-up changes. The test excluded 49 questions on the previously used Rödeby centrum–Uranvägen pair. Another 17 planned pairs had no eligible original departure. No pairs were substituted.

Of the 1,441 holds, 1,186 lacked a stop match, 143 had uncertain timing or service, 23 lacked a usable endpoint, 18 were partial trips and two lacked nearby options. Lines 129 and 174 lacked service on the selected holiday (24 questions). The Blekingetrafiken files lack line 240 (45 questions). The study keeps that operator boundary even when another operator has the same number.

## Reproduction

Run `python -X utf8 -m validation.scale --check` from the repository root. This verifies the locked files, runs the unchanged checker in both row orders and compares every question with the recorded result. The PDF extraction instructions are in the reading notes. Run `python -X utf8 -m validation.scale.rebuild DIRECTORY` to recreate both slices from checksummed national archives. The [plan](PLAN.md) gives the full-file SHA-256 digests.

| National source | Local timetable slice | Slice SHA-256 |
| --- | --- | --- |
| [6 December 2026](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261206.zip) | blekinge-20261206.zip | 3bc9bf5a83616e561fd9889eb67fb337fd60fb1f7e7a50a68cba763ba3dac8f6 |
| [9 December 2026](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261209.zip) | blekinge-20261209.zip | 3211b8ec43041b3df397a44c22500cd7b17f5c39a3d100d49410a5dd3be17141 |

The 12 synthetic cases in [the boarding suite](../../tests/boarding.test.mjs) test cancellations, changed times, alternative trips, route changes and uncertainty in both row orders. They add no measured timetable answers.
