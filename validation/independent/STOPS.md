# Resolving three printed stop names

The [first run](README.md) left 70 boarding questions open because their printed stops were missing by name. The current [resolver](../../src/stopIdentity.ts) identifies both ends of those 70 questions in both source files. This is a follow-up on known examples. A stop match alone says nothing about whether a particular departure is present.

| Line | Printed label | Archive name | Stop ID | Allowed other end in either direction |
| --- | --- | --- | --- | --- |
| 630 | Jämshög | Jämshög Bygatan | `740000488` | Norra Vilboken, Kylinge or Pukaviks rondell |
| 630 | Kylinge | Kylinge väg 121 | `740010864` | Norra Vilboken, Jämshög or Pukaviks rondell |
| 320 | Åryds kyrka | Åryd kyrka | `740011894` | Hällaryd skola or Skogsborg |

These are local readings for Blekingetrafiken. They do not change unrelated lines, rewrite names across the network or imply a particular platform.

## Why Kylinge is a separate stop from S Kylinge

The [630 grid towards Karlshamn](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=1) and [return grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=3) use Jämshög and Kylinge. The [accessible edition](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613_Tillganglig.pdf) lists timed calls. It does not give a complete stop inventory. The extra Jämshög row with a dash on page 1 supplies no second timed call.

Three observations distinguish the candidates without comparing minutes.

1. The operator’s [Sölvesborg map](https://www.blekingetrafiken.se/contentassets/75694b65f0cc4dd185e7a394b0ffd534/linjekarta_solvesborg_260302.pdf) separately labels Kylinge, Kylinge vsk and Södra Kylinge. The [Olofström map](https://www.blekingetrafiken.se/contentassets/75694b65f0cc4dd185e7a394b0ffd534/olofstrom-linjekarta.pdf) shows Bygatan in Jämshög. The maps supply geographic context. The dated archives supply the IDs.
2. The operator’s line 600 timetable lists Jämshög, Kylinge and Pukaviks rondell [towards Karlshamn](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_600_260810_270613_Tillganglig.pdf#page=4) and [in reverse](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_600_260810_270613_Tillganglig.pdf#page=13). On this shared section every corresponding express record has just one Kylinge call, `740010864`. Every one uses Jämshög Bygatan between Kyrkovägen and Höjdaliden. Line 434 instead calls at Kylinge vsk (`740023349`) and S Kylinge (`740032687`).
3. Line 630 has the same Jämshög neighbours. Its additional calls include **both** Kylinge väg 121 and S Kylinge. Towards Pukavik, the order is Värhult → Kylinge väg 121 → S Kylinge → Målen. The return requires the reverse order. A common boarding minute cannot distinguish these stops.

For the cross-check, use the full [3 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip) and [10 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip) national files with the [recorded hashes](rebuild.py). Filter agency `258` and route short names 600, 630 and 434. Join routes, trips, stop times and stops by ID, then order each trip by numeric stop sequence. Count distinct trip records containing the two endpoints below, without filtering service dates. Each file also has five line 434 records serving the two other Kylinge stops. The distributed samples omit lines 434 and 600. Those lines establish context only and never supply a line 630 journey.

| Olofström Resecentrum (`740011176`) ↔ Pukaviks rondell (`740032600`) | 3 Dec towards Pukavik / return | 10 Dec towards Pukavik / return |
| --- | ---: | ---: |
| 600, 13 consecutive calls | 47 / 51 | 51 / 57 |
| 630, 22 consecutive calls | 38 / 41 | 37 / 40 |

## Why line 320 has two different sequences

The operator’s [outbound inventory](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_320_260810_270613_Tillganglig.pdf#page=1) places Åryds kyrka between Genvägen and Idrottsplatsen. The [return inventory](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_320_260810_270613_Tillganglig.pdf#page=6) reverses those neighbours. Both archives put Åryd kyrka at that precise position.

Towards Åryd the bus passes Hällaryd vägskäl (`740010649`), Hällaryd skola (`740010648`), Åldersdomshemmet and the same junction again before Trensum. On return the bus goes directly from Trensum to the school, then Åldersdomshemmet and the junction. The resolver checks both patterns separately. Merely reversing one pattern fails.

The additional Skogsborg ↔ Åryds kyrka check extends these patterns by eight consecutive calls between Skogsborg (`740032561`) and Kopprarp. They run via Kolleviksvägen, Stockholmsledet, Västra Dala, Östra Dala, Tokaryd and Aplakärr, in reverse order on return. Although the operator’s return inventory lists Skogsborg twice, each dated return trip contains that ID once. The [07:27 return column](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_320_260810_270613.pdf#page=2) omits its Skogsborg time. The archive cannot supply a missing printed reference. The 17 Skogsborg ↔ Åryds kyrka and 13 Norra Vilboken ↔ Kylinge comparisons are additional checks on the same corridors, separate from the 70 original questions.

## Checks on the travel dates

In the [three distributed samples](fixtures), select active services from `calendar.txt` and apply `calendar_dates.txt` additions and removals. For the six combinations below, all 89 active records matched the generated reports by trip ID, ordered stop IDs, names and pickup and drop-off flags. These counts include overnight records and repeat one travel date under two editions. They describe the files, not a count of eligible printed questions.

| Line | Edition → travel date, 2026 | Towards Pukavik or Åryd | Return |
| --- | --- | ---: | ---: |
| 630 | 3 Dec → 11 Dec | 6 | 6 |
| 630 | 10 Dec → 18 Dec | 6 | 6 |
| 630 | 3 Dec → 18 Dec | 6 | 6 |
| 630 | 10 Dec → 25 Dec | 7 | 8 |
| 320 | 19 Nov → 20 Nov | 10 | 9 |
| 320 | 3 Dec → 4 Dec | 10 | 9 |

Each file must independently contain an eligible journey in the requested direction with exact pickup and alighting flags at the endpoints. Every trip containing both endpoints must have the complete consecutive sequence in its direction. Questions involving Norra Vilboken (`740032879`) require all 28 calls through Pukaviks rondell. Other 630 questions require the 22 calls starting or ending at Olofström Resecentrum. The checker separately tests the requested boarding minute, service restrictions and availability.

The [negative tests](../../tests/sevenStops.test.mjs) cover missing evidence, case changes in archived labels, repeated and competing IDs, literal shorthand collisions, split journeys, access restrictions, incorrect direction, the asymmetric school route and the two nearby Kylinge alternatives. Run them from the repository root.

```sh
node --experimental-strip-types --test tests/sevenStops.test.mjs
```
