# Tving Bygatan and Tving are separate stops

The [first test](README.md) left 25 questions unanswered because the grid used Bygatan Tving. The separate [retest](retest.json) resolves the stop area in all 25 and adds 24 decisions. In the remaining question, **P25**, the earlier boarding minute is still unconfirmed.

| Same questions in both runs | First decisions | Retest decisions | Unanswered after retest |
| --- | ---: | ---: | ---: |
| 173 · 31 July → 20 November 2026 | 12 / 26 | 24 / 26 | 2 |
| 173 · 20 November → 4 December 2026 | 12 / 24 | 24 / 24 | 0 |
| 255 · same two control dates | 4 / 4 | 4 / 4 | 0 |
| 256 · same two control dates | 5 / 5 | 5 / 5 | 0 |

The checker detected 24 of 26 changed boarding minutes and correctly stayed quiet on all 33 controls. These are familiar examples and include several questions about the same bus. Only the first run measures performance before inspecting this sample.

## Evidence independent of departure times

On page 1 of both the [July timetable](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_173_260729_260801_tillganglig.pdf#page=1) and the [regular timetable](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_173_260810_270613_Tillganglig.pdf#page=1), Bygatan Tving immediately precedes Tving in the stop list. The regular list also contains Tving skola. The list includes several journey patterns. See the [operator files and checksums](printed.json).

The comparison covered service calendars, exceptions and stop sequences for all 41 active Blekingetrafiken line 173 records on the three Fridays. Trip IDs and ordered stop IDs matched between each full agency extract and the corresponding [distributed sample](README.md#how-to-reproduce-it). All three versions distinguish the following stops. Coordinates support the comparison and never select a boarding stop.

| Printed stop | Archive stop | ID | 30 July latitude, longitude | 19 November and 3 December latitude, longitude |
| --- | --- | --- | --- | --- |
| Bygatan Tving | Tving Bygatan | `740024914` | 56.311495, 15.458196 | 56.311486, 15.458199 |
| Tving | Tving | `740011676` | 56.306290, 15.466062 | 56.306290, 15.466065 |
| Fridlevstad | Fridlevstad | `740010377` | 56.270911, 15.542011 | 56.270911, 15.542014 |

The [stop rule](../../src/stopIdentity.ts) applies only to Blekingetrafiken line 173 between Bygatan Tving and Fridlevstad. Each edition must contain a complete sequence of nine consecutive, unique IDs on one trip in the requested direction. The sequence towards Fridlevstad runs via Tving, Byasjövägen, Berg, Bråstorp, Bröstorp, Höryda and Smedjetorpsvägen in that order. The reverse requires the exact opposite order.

| Active records | 31 July | 20 November | 4 December |
| --- | ---: | ---: | ---: |
| Tving Bygatan → Fridlevstad via Tving | 7 | 5 | 5 |
| Fridlevstad → Tving Bygatan via Tving | 8 | 7 | 7 |
| Towards Fridlevstad via Tving skola instead | 0 | 1 | 1 |

The last row cannot establish the match. Tving skola (`740032130`) and Tving retain their own identities. The resolver rejects competing names or IDs and never reorders words on arbitrary stops. The boarding checker separately handles eligibility and the exact minute. A route pattern establishes stop identity only.

## Two questions still need review

The [Friday grid on page 4](https://www.blekingetrafiken.se/contentassets/6d6ced89643c4e1ebe231cd0810e7eb3/regionbuss_173_260729_260801.pdf#page=4) gives 17:38 at Rödeby centrum and 17:45 at Fridlevstad. The same archived record `22587173010013` shows 17:37 and 17:44 respectively. **P19** and **P25** remain unavailable. A nearby time cannot confirm the printed boarding or establish what actually ran.

## Reproduce the comparison

The [replay](retest.py) verifies the [original scores](result.json) from commit `7fc02dd`, reruns the frozen checker and gives both versions identical queries. It refuses to change unrelated answers. The [independent calendar test](test_retest.py) counts stop sequences directly from the archives without boarding times. The [negative tests](../../tests/northernStops.test.mjs) cover wrong operators, reversed or split patterns, competing IDs, a missing neighbour, similar names and the school variant.

```sh
python -X utf8 -m validation.fresh.retest --check
python -X utf8 -m unittest validation.fresh.test_study validation.fresh.test_retest
node --experimental-strip-types --test tests/northernStops.test.mjs
```
