# How well did the matcher handle a different timetable?

**The first Saturday test detected 21 of 28 changed boarding times. The direction retest detected 28 of 28 on the same examples.** All seven original holds remain visible. Both perfect retests use data we had already inspected.

Select **Historical accuracy → Ronneby** in the English or Swedish app. Choose **Saturday test** and filter for **Held for review**. In F15, choose **See the retest** for G15. Both pages link to the same timetable pages and to the current boarding check. The original JSON download retains the Friday and Saturday data. **Saturday retest** has its own JSON download with the original case IDs, outcomes and new evidence.

![The two Saturday 06:41 departures at Listerby have different stop orders.](../../examples/Listerby-retest-en.png)

[Swedish phone example](../../examples/Ronneby-sv.png) · [Friday plan](PLAN.md) · [PDF labels and source links](labels.json) · [First predictions](first.json) · [Saturday plan](SATURDAY.md) · [Saturday readings](saturday.json) · [Original results](result.json) · [Direction retest](direction.json)

## Counts, limitations and provenance

| Service dates in 2026 | Evaluation | Changes found | Correctly quiet | No decision | False warnings | Incorrect quiet |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 10 Jul → 20 Nov | First Friday test | 14/33 | — | 19 unavailable | — | 0 |
| Same | Friday retest | 33/33 | — | 0 | — | 0 |
| 13 Nov → 20 Nov | First stability check | — | 28/33 | 5 unavailable | 0 | — |
| Same | Stability retest | — | 33/33 | 0 | 0 | — |
| 11 Jul → 14 Nov | First Saturday test | 21/28 | — | 7 held | — | 0 |
| Same | Saturday direction retest | 28/28 | — | 0 | — | 0 |

A dash means there are no applicable examples. The two changed groups cannot measure false warnings. The Friday control contains no changed minutes. Two stop pairs on line 150 can describe the same bus. The 28 Saturday checks represent 14 July timetable columns. Do not pool retests, count stop pairs as distinct vehicles, or infer network-wide accuracy. Timetables can share an upstream data provider. These checks do not measure actual operation, rider demand or notification delivery.

We fixed the Friday plan in `644f9cf` and the operator labels in `d3e00a1`. The unmodified checker at `ca3cb7c` supplied the predictions recorded in `8109655`. We locked the station rules and Saturday plan in `5ab06fa`, then recorded the Saturday readings in `263a811` before running those dates. The first Saturday test used different service days and two previously unused archive editions on a familiar line. Its predictions were published in `28cd4f0`. The direction rule was developed after inspecting those predictions. The replay verifies the original results before evaluating the revised rule in a separate run.

![Friday retest with both the printed timetable and archived records](../../examples/Ronneby-en.png)

### What the station check verifies

[Ronneby's station map](https://www.blekingetrafiken.se/contentassets/f71e91be52e34dd2a1565683b9b887cd/ronneby-resecentrum_stationskarta_20252.pdf#page=1) identifies lines 150 and 250. [Bräkne Hoby's station map](https://www.blekingetrafiken.se/contentassets/f71e91be52e34dd2a1565683b9b887cd/brakne-hoby-station_-stationskarta_-2024.pdf#page=1) shows 250 toward Ronneby. The station and the school have different identities. The old and regular agency stop lists have the same station coordinates.

| Printed name | Stop ID | Names in the national files | Latitude, longitude |
| --- | --- | --- | --- |
| Ronneby resecentrum | 740000069 | Ronneby station / Ronneby Resecentrum | 56.206976, 15.282938 |
| Bräkne Hoby | 740000368 | Bräkne-Hoby station | 56.230881, 15.115697 |

The [identity rules](../../src/stopIdentity.ts) require the same operator, line and ordered pair. For a substitution the intermediate IDs and names must be unique and appear on one trip in order in each edition. The reverse direction needs the reverse sequence. These are stop areas, without a platform guarantee.

- Line 150 from Ronneby to Karlskrona centrum passes Listerby E22, Nättraby E22 and Bergåsa station.
- Line 250 from Ronneby to Bräkne-Hoby station passes Sörby, Trofta and Sjöarp vägskäl, also published as Sjöarps vsk. Bräkne Hoby grundskola has ID `740032365` and cannot stand in for the station.

The [operator key](labels.json) includes the four accessible and four grid links with checksums. On line 150 the Friday grid pages are 1 and 4–5. Saturday uses pages 2 and 6–7 in July and 2 and 6 in November. On 14 November the 06:22 at Ronneby applies. The 06:14 column starts on 14 December. On line 250 both grids use pages 1–2. The Friday-only midnight departure is outside the daytime sample. The 16:12 school-day extension towards Järnaviks brygga is distinct from the 15:37 to Bräkne Hoby. The accessible page links identify individual boarding times. The two PDF formats come from the same operator.

### Why seven Saturday decisions were held

In [case F15](../../examples/Listerby-en.png), the July 06:41 at Listerby E22 occurs on two line 150 records. Trip `22582150000859` reaches Bergåsa at 07:00. Trip `22582150000858` already passed it at 06:23. The same issue recurs in F16–F21. The original checker treated the opposite trip as a potential short turn. It withheld the decision because November did not confirm a direct 06:41 departure. A separate diagnostic verified the two trip IDs after scoring.

The [revised check](../../src/boarding.ts) uses the stop IDs, order, exact times and boarding permissions on the old service date. In **G15**, only one trip still reaches Bergåsa. The other served it strictly earlier. The November file has nearby direct options at 06:33 and 08:33. Neither is identified as the replacement.

The rule requires a single direct departure and a single competing trip at the same second. It cannot discard a trip that omits the destination, repeats stops, has a conflicting required call or participates in an explicit in-seat link. A second trip starting at the reverse trip’s terminal at the arrival second also prevents this exclusion. A reverse trip alone in the later file still cannot justify a warning. The [regression tests](../../tests/boarding.test.mjs) cover these limits. Direction labels and headsigns do not decide which trip reaches the destination.

### School-day exception outside the score

The [line 250 weekday timetable](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_250_260810_270613_Tillganglig.pdf#page=1) marks the 07:24 from Bräkne Hoby as school days only. Ronneby's [municipal calendar](https://www.ronneby.se/forskola--skola/grundskola-och-anpassad-grundskola/lasarstider--ledighet/lasarstider-grundskola.html) and [Knut Hahn school calendar](https://www.ronneby.se/sidowebbplatser/gymnasieskolan-knut-hahn/var-skola/lasarstider.html) list teacher training on 27 November. Both the 20 and 27 November service dates have one direct record in their respective archives. The operator's school-day interpretation remains unverified. Keep this case separate from both controls and alerts.

## Reproduce the study

Run `npm run ronneby` from the repository root. It verifies the local samples, frozen labels and original predictions, runs the same boarding function as the app and compares every case with the recorded result. Only the dated report, old query fields and policy enter each prediction. For separate copies run `python -X utf8 -m validation.ronneby.replay --output local-notes/replay.json --direction-output local-notes/retest.json` with an existing local output directory. In the retest JSON, `reachesAt` and `passedAt` are seconds since the start of the service day.

Each local ZIP comes from [GTFS Sverige 2](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The 8 July and 11 November samples contain line 150 only. Other editions include 150 and 250. Edition dates do not establish exact publication times.

| Original archive | SHA-256 | Local sample | SHA-256 |
| --- | --- | --- | --- |
| [sweden-20260708.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260708.zip) | `8c667fb0a75740a72ff599555ba007e132536b6a9f3662c46a4961385dbd7b99` | [blekinge-20260708.zip](fixtures/blekinge-20260708.zip) | `189fc2f452c44c520252471fdba48b10bfe2be3eb951104c7445ea9f87b5b194` |
| [sweden-20260709.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260709.zip) | `19c955a69d7fb34521cc18afec8901e6e875085c8a3a5ac7bceae8fadaa7dd70` | [blekinge-20260709.zip](fixtures/blekinge-20260709.zip) | `dfebc31d9be3ed4373c4bc9a685c6bf480787071657f1d34cb71ca8251b82fdf` |
| [sweden-20261111.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261111.zip) | `77b66447c8662efadd87f3b25fa6874b0dd332017556be061df0dad75e7f9a7e` | [blekinge-20261111.zip](fixtures/blekinge-20261111.zip) | `f1a9b7d4f2031f4d8105b11592125082a57e33e40532f689c2ab032c3373a9f5` |
| [sweden-20261112.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261112.zip) | `87c432f3823a1b71da913d3ece47288a394b29778a681b04685cc5e0a4a2a776` | [blekinge-20261112.zip](fixtures/blekinge-20261112.zip) | `f54c56fcf9ee4276d21a494ce541ce69ce4427e49e75a69273d792e62e26dab6` |
| [sweden-20261119.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261119.zip) | `40dab870f25ede0dc77831de6b5b25d9525edfd50d17fcfc8850c87b2dbb01d2` | [blekinge-20261119.zip](fixtures/blekinge-20261119.zip) | `eb24a09d6faf251cb5be44db31f8fd5f1ef0d54989e439b8f453438f85ad5365` |
| [sweden-20261125.zip](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261125.zip) | `1f77e660cbf1ca30f8b17efe5d9cdce5771e0b9d199ae6bd883bceb7089615c6` | [blekinge-20261125.zip](fixtures/blekinge-20261125.zip) | `c24e6da8bac40e8e0726cf886ae626816a5080921f4081c97e2edc817e488672` |

To reconstruct from the original archives, place the named national files in `local-notes/history` and run `python -X utf8 -m validation.ronneby.verify_sources local-notes/history`. This is optional and leaves the distributed samples untouched.
