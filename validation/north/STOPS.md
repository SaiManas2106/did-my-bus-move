# Checking Brömsebro and Holmsjö

The [first comparison](README.md) left 30 of 47 questions open. Two short names accounted for 24 of those gaps. The [retest](retest.json) checks those names only on four ordered pairs after examining the original failures. The same questions now yield 41 decisions. **This is a retest on familiar data.** The 47 questions include multiple stops on some of the same journeys.

| Comparison | Decisions before | Decisions after | Changed departures found | Unchanged departures confirmed | Still open |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fri 31 Jul → Fri 20 Nov 2026 | 6 / 23 | 18 / 23 | 10 / 15 | 8 / 8 | 5 |
| Fri 20 Nov → Fri 4 Dec 2026 | 11 / 24 | 23 / 24 | — | 23 / 24 | 1 |

No decided case disagreed with the printed labels. Five changes in the first comparison still received no decision. The sixth gap concerns a retained time in the control. These figures cannot establish a network-wide false warning rate or what passengers experienced.

## What identifies the stops

The [source record](printed.json) gives the URL and SHA-256 for each timetable and accessible edition. Page 1 of each accessible PDF lists stops in route order. A list can include several patterns. A single archive trip must contain the complete sequence used by the rule. The grid and accessible version share an operator source.

- **120, towards Jämjö only.** Both the [July list](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_120_260729_260801_tillganglig.pdf#page=1) and the [regular list](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_120_260810_270613_Tillganglig.pdf#page=1) place Brömsebro between Björkelycke and Björkedal. The national records place Brömsebro E22 at that position. The rule covers Torsås torg → Brömsebro and Brömsebro → Jämjö Parkvägen. Both require the full 21 calls in order on one record from Torsås torg through Jämjö Parkvägen in each edition. Bröms is a different stop. A journey starting at Brömsebro and ending at Jändelskolan alone cannot establish the match.
- **172, both directions.** The [July list](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_172_260729_260801_tillganglig.pdf#page=1) and [regular list](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_172_260810_270613_Tillganglig.pdf#page=1) repeat Holmsjö and separately name Holmsjö skola. The [operator station guide](https://www.blekingetrafiken.se/reseinformation/stationer/) places the buses towards Karlskrona and Fur west of Holmsjö station. The archive identifies the stop area as Holmsjö station. The bus rule requires the 16 calls from there through Spjutsbygd, or their exact reverse, including Brödlösevägen, Sillhövda kyrka, Nävragöl and Skogsvägen. The junction near Spjutsbygd has its own ID. Its two recorded names are allowed in separate editions.

The full Blekingetrafiken extracts from the three [national files](README.md#reproduce-the-checks) and their public two-line samples give the following IDs and coordinates. Each row has one ID per edition. The extracts contain no separate literal Brömsebro or Holmsjö stop. Coordinates corroborate the locations. The resolver never chooses a stop by distance.

| Stop or junction | ID | 30 July latitude, longitude | 19 November and 3 December latitude, longitude |
| --- | --- | --- | --- |
| Brömsebro E22 | `740000597` | 56.298539, 16.001010 | 56.298540, 16.001013 |
| Holmsjö station | `740000771` | 56.421736, 15.542441 | 56.421736, 15.542441 |
| Spjutsbygd | `740011462` | 56.311550, 15.594017 | 56.311550, 15.594017 |
| Spjutsbygd väg 28, later Spjutsbygds vsk | `740023361` | 56.312226, 15.580166 | 56.312227, 15.580169 |

The [independent calendar and sequence test](test_retest.py) reads the three ZIPs directly. It selects Blekingetrafiken agency 258, vehicle type 700, Friday service including exceptions and numeric stop sequence. These counts describe records with all required calls and unique IDs. They count neither vehicles nor distinct boardings.

| Ordered sequence | 31 July | 20 November | 4 December |
| --- | ---: | ---: | ---: |
| 120 · Torsås torg → Jämjö Parkvägen via Brömsebro | 1 | 1 | 1 |
| 172 · Holmsjö → Spjutsbygd | 5 | 5 | 5 |
| 172 · Spjutsbygd → Holmsjö | 8 | 5 | 5 |

## Limits and regression checks

The [resolver](../../src/stopIdentity.ts) requires the operator, public line, pair, expected names and IDs, direction and a complete consecutive sequence on each side. Missing, conflicting or reused identifiers prevent an inferred match. No general suffix removal, clock comparison or substitution of a nearby service is involved. Once the stop areas are established the [boarding check](../../src/boarding.ts) independently assesses departure, access, journey continuity and timetable quality.

Cases N13, N14, N15, N17, N18 and Z18 retain their exact original findings. The five July minutes in [the Friday timetable](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_172_260729_260801.pdf#page=4) precede the direct archive departures by one minute. Z18 still has a seven-minute discrepancy in November. None of the six qualifies for a change decision.

Run these checks offline after the [project setup](../../README.md#try-it-locally).

```sh
python -X utf8 -m validation.north.retest --check
python -X utf8 -m unittest validation.north.test_study validation.north.test_retest
node --experimental-strip-types --test tests/northernStops.test.mjs
```

The [replay](retest.py) verifies the frozen [first output](first.json), [printed inputs](printed.json) and [scores](result.json). It runs both policies with identical queries and excludes expected outcomes from the checker. It rejects a changed question, different case count or any change to an unrelated case. The [negative tests](../../tests/northernStops.test.mjs) cover wrong routes, reversed trips, split evidence, name or ID conflicts, missing calls and the older policies. The first run remains reproducible with the `pre-north` policy.
