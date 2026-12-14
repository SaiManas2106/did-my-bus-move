# Christmas service · new boarding questions

**Follow-up on 14 December.** The [dated review](REVIEW.md) accounts for all 70 unanswered city journeys, including seven airport disagreements with print. The [regional follow-up](REGIONAL.md) checks all 149 line 561 questions. The separate [scheduled-minute retest](TIMETABLE.md) answered 421/430. The original test below retains its first reference and score.

**211 of 430 questions answered (49.07%).** All 70 warnings and 141 confirmations agreed with the printed reading. Coverage fell short of the 95% target. The two Blekingetrafiken city groups alone reached 211 of 281 (75.09%). The checker kept 219 questions open across all three corridors. An open question counts neither as a confirmation nor as a successful warning.

| Route and December 2026 service dates | Answered | Changes detected | Retained minutes confirmed | Open |
| --- | ---: | ---: | ---: | ---: |
| Ronneby 1 · 12 → 26 | 93 / 140 | 35 / 60 | 58 / 80 | 47 |
| Karlshamn 1 · 19 → 26 | 118 / 141 | 35 / 42 | 83 / 99 | 23 |
| Blekingetrafiken city total | 211 / 281 | 70 / 102 | 141 / 179 | 70 |
| Regional 561 · 18 → 25 | 0 / 149 | 0 / 145 | 0 / 4 | 149 |
| **Original selection** | **211 / 430** | **70 / 247** | **141 / 183** | **219** |

Of 183 retained minutes, 141 were confirmed, 42 were unanswered and zero received a false warning. Of 247 changes, 177 went unanswered. None received an incorrect confirmation. At least 410 answers would be needed for 95% coverage across all questions, or 267 within the city subset. The [operator holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on both holiday dates. These are scheduled journeys. The test cannot establish which buses ran.

## What was measured

The [plan](PLAN.md) selected nine new line and stop pairs across 144 original timetable columns, including both directions. The [printed key](printed.json) compares accessible and visual timetable readings. The study uses separate Git commits for the [plan](https://github.com/SaiManas2106/did-my-bus-move/commit/d3947779e361c277ca8d7eaf6033983e84056b16), [readings](https://github.com/SaiManas2106/did-my-bus-move/commit/03c9d128a19d38fc36bf48e7ce7abe260005308a) and [predictions](https://github.com/SaiManas2106/did-my-bus-move/commit/5f9eb50265d6e0e44e1fd3913fe188885ec6c670) before scoring. The checker came from [15c9e1f](https://github.com/SaiManas2106/did-my-bus-move/tree/15c9e1f52371b98f852b44b48d5bf6a22fc3ae5f). A [second overlap check](assisted_test.py) compares both directions against earlier names and available stop IDs, including manually selected archive spellings. All nine pairs remain distinct. Several questions can share one bus. The two PDF formats and the archives can share errors. The test supplies fresh questions without independent human or passenger validation.

The [agency correction](READINGS.md) preserves all 149 Blekingetrafiken 561 queries as wrong-operator controls. Both national archives assign this corridor to Skånetrafiken. All 149 control queries stayed held. Repeating the same 149 questions under Skånetrafiken produced 149 unavailable results because of the printed stop names. The [results](result.json) preserve both scopes. Each regional question contributes once to the total.

## What to inspect

Open the [local review](http://127.0.0.1:5187/?view=accuracy&lang=en&study=holiday26) after starting the monitor. Each replay checks the comparison file digest and re-runs the boarding decision. You can download all 430 results even with a filter active.

- Compare X025 (a detected change) with X026 (the original minute still exists).
- Review X259. In 23 Karlshamn cases, records meet at Stora vägen. Continuing on the same vehicle needs separate evidence.
- Compare X001 and X126. Trying the archive names separately for the 47 Ronneby cases found seven airport discrepancies. The regional data mark times as approximate.
- Compare X282, X344 and X430. On this route the regional code means signalling the driver. In the original diagnostic some journeys also lacked a nearby option or a complete trip.

The [separate name experiment](ASSISTED.md) yielded 139 raw warnings, 26 matching quiet answers, seven quiet disagreements and 24 holds. It adds zero passenger decisions. The [previous 35 cases](../holdout26/RETEST.md) belong to a separate study.

## Reproduce

After [project setup](../../README.md#try-it-locally), run these commands from the repository root.

```sh
npm run holiday26
python -X utf8 -m unittest validation.holiday26.test_study validation.holiday26.assisted_test
node --experimental-strip-types validation/holiday26/audit.mjs
```

[The audit](audit.mjs) compares the original and reversed row orders for all 430 questions and 149 wrong-agency controls. Restoring each of the 70 warned departures exactly must clear the warning. Shifting that restored trip by one second must withhold a decision. A change to a frozen answer, an incorrect warning or an incorrect confirmation fails the checks.

[Readings](READINGS.md) explains how to rebuild the printed key. To regenerate the distributed extracts, save the two national archives linked in the [plan](PLAN.md) as `sweden-20261203.zip` and `sweden-20261210.zip`. Run `python -X utf8 -m validation.holiday26.rebuild DIRECTORY TEMP_OUTPUT` with that directory and a separate output directory. The [builder](rebuild.py) checks the source hashes and keeps all five Blekingetrafiken line 1 routes and the identified Skånetrafiken 561. Compare both resulting hashes with the table.

| Distributed file | SHA-256 of extract | SHA-256 of national ZIP |
| --- | --- | --- |
| [`blekinge-20261203.zip`](fixtures/blekinge-20261203.zip) | `df9239f5113af9dd3d58c4361e9eeaa7f0f3fdab81dc7e02a91a10c584c1dc48` | `522fe58684c4916a9ac03a1641afa3f3e7e8dfc561647ce9e68fa7ad21c699f7` |
| [`blekinge-20261210.zip`](fixtures/blekinge-20261210.zip) | `dafc89ea21f7957f6304a73f5b2905ad4e591ccdef041455b60143a64aca5295` | `ba6f49a115dec6ffd271af72c6e013905d9de06d9be4fb81b953f884c377a80d` |
