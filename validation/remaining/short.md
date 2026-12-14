# Which 14:58 serves the journey?

**X372 and X397 remain held.** A search by line, boarding time and bay would find a convincing but incorrect match. On 14 December 2026 we followed [Blekingetrafiken's public travel search](https://www.blekingetrafiken.se/reseinformation/sok-resa/) to its [advanced planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx), the dated station boards and their linked line timetables.

## Friday 18 December 2026, Skånetrafiken line 561

| Source and direction | Calls in travel order |
| --- | --- |
| Printed and archived short trip to Näsum | Bromölla station 14:58 → Bromölla Axeltorp 15:11 → Näsum Genvägen 15:17 |
| Station board's 14:58 to Sölvesborg | Näsum Genvägen 14:39 → Bromölla Axeltorp 14:45 → Bromölla station 14:58 → Sölvesborg 15:14 |
| Station board's 15:00 to Olofström | Bromölla station 15:00 → Bromölla Axeltorp 15:13 → Näsum Genvägen 15:19 → Olofström 15:39 |

The two national editions both contain **two departures from Bromölla station at 14:58**. The [regional edition](../holiday26/ASSISTED.md#reproduce) places both at bay A. The 12-stop short journey and the 33-stop service in the opposite direction have separate trip IDs. The 24-stop 15:00 from the same bay is a third trip. The short and later northbound services have the same signal-to-stop conditions and no applicable booking-rule IDs at the selected endpoints.

The 14:58 linked from the public station board has **already passed both requested destinations** by the time it reaches Bromölla. The station boards for Axeltorp and Näsum show 15:13 and 15:19 on the Olofström journey. Neither supplies the missing 15:11 or 15:17 call. Searching by the intended arrivals of 15:11 and 15:17 and checking an intermediate stop, Allarp Leingarydsvägen, gave no additional support for the short trip.

[Page 6 of the grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613.pdf#page=6) and [the regional review](../holiday26/REGIONAL.md) retain the original evidence. The station board is another view of the same planner and can omit options. It cannot prove the trip was cancelled. A positive dated confirmation of the short working from Skånetrafiken could settle the question. The planner and the archives cannot establish actual operation.

## Reproduce

[Normalized observations](short.json) contain the station boards, the two linked routes and the three archive trip references. The trip IDs in the audit come from matching the archived calls in order. The planner link keys are transient and are never saved. The [audit](short.py) keeps both questions out of passenger advice and leaves all previous scores unchanged.

```sh
python -X utf8 -m validation.remaining.short --check
python -X utf8 -m unittest validation.remaining.short_test
```

The optional first command below reopens the two public timetable links and three dated station boards. Dates can expire or listings can change. A different result requires review. The second command reads the [locked 12 December Skåne ZIP](../holiday26/ASSISTED.md#reproduce) locally to check platforms, signal requirements and boarding permissions.

```sh
python -X utf8 -m validation.remaining.short --check --online
python -X utf8 -m validation.remaining.short --check --regional SKANE.zip
```
