# What the other 116 questions established

The [retest](README.md) held 209 questions. [Line 8](RECOVERY.md) accounts for 93. This review covers the other 116 and leaves the first score, retest and passenger advice unchanged. Each question concerns a direct, regular boarding on one line at one minute. Several questions can refer to the same trip.

| Source and service | Questions | Changed minute | Same minute | Held |
| --- | ---: | ---: | ---: | ---: |
| Blekingetrafiken, Karlskrona 1 and 2 | 20 | 20 | 0 | 0 |
| Blekingetrafiken, Ronneby 4 and regional 129 and 174 | 36 | 35 | 0 | 1 |
| Blekingetrafiken, regional 370 | 10 | 10 | 0 | 0 |
| Blekingetrafiken, regional 150 | 5 | 0 | 0 | 5 |
| **Original operator** | **71** | **65** | **0** | **6** |
| Länstrafiken Kronoberg 240, separate comparison | 45 | 37 | 5 | 3 |

All 65 original-operator decisions and 42 separate comparisons agree with the recorded schedule readings. The 45 questions on line 240 stay unanswered in the original operator's coverage. The review was designed after observing the holds. Its calendar checks rely in part on the same operator publications that supplied the reference. It provides no independent accuracy estimate or evidence of actual vehicle movements.

## Why the service date and direction matter

**Opposite direction.** On Friday 18 December, line 1 at Karlskrona Amiralen at 15:34 has two trips. Only one goes on to Lyckeby Slottsbacken. On 25 December the sole 15:34 trip has already passed that stop. All 19 line 1 questions compare 18 with 25 December. The other question compares line 2 from Amiralen to Lyckeby centrum at 08:23 on 19 and 26 December. The direct daytime departures on the later dates match both surrounding Sundays. The proof checks every trip with that number across all towns. A short turn or an ambiguous order stops the check.

**Weekday service.** [The operator's holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) assigns Sunday service with night buses to 25 December. The accessible timetables for [Ronneby 4](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_4_260810_270613_Tillganglig.pdf), [129](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_129_260810_270613_Tillganglig.pdf) and [174](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_174_260810_270613_Tillganglig.pdf) explicitly show no Sunday departures. We checked these statements for the Ronneby loop and both directions of each regional route.

The three national editions have the same complete weekday paths and stopping permissions on 18, 23 and 28 December and 8 January. The six Ronneby loops and two trips on each regional line are absent on 19, 20, 25, 26 and 27 December. The two visits to Ronneby Resecentrum must surround the call at Påtorp. Other towns' line 4 services cannot substitute. A missing day alone gives no answer.

**Evening service.** On 18 December, [line 370](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_370_260810_270613.pdf) starts at 07:02 from Tingsryd towards Karlshamn and 06:00 in the reverse direction. Both morning journeys are missing from the Christmas Day schedule. The full timetable for 25 December matches 20 and 27 December. Dated searches on 15 December returned direct trips at 18:05 and 17:02. The four named calls on each of the two trips agree with the archives. The later evening trips provide no practical nearby alternative for the morning journeys.

## Disputes and the separate operator

[S1687](result.json) is a useful check on pickup permissions. The 18 December planner shows the 17:19 trip from Stengöl through N Buggamåla at 17:27 to Ledja. The direct query from N Buggamåla returned no journey. In all three national editions, pickup type 1 prohibits boarding there. A printed time at an intermediate call cannot establish boarding rights. Five [late line 150 questions](LATE.md) remain held because of the service-day note.

The [printed 240 and 840 table](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_240-840_260810_270613.pdf) includes a [Kronoberg corridor](https://lanstrafikenkron.se/a/ny-tidtabell-17-augusti). We restricted the external check to national agency 255 and route `76110000000004220-240`. A number shared by other operators cannot identify it. The two editions must agree on every regular direct boarding minute of the requested pair on both dates. The two adjacent Sundays must also agree on whether the selected minute is present. Christmas Day has additional late service. A route 840 connection cannot supply a missing direct trip.

* **S1727.** At Väckelsång centrum the 07:55 call on 18 December is drop-off only in both files. The planner showed a different direct trip at 07:52. No departure minute was substituted.
* **S1738 and S1740.** The printed 05:50 from Tingsryd on 18 December is missing in both files. The [dated planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) and both files show 05:55 from Tingsryd, 06:16 at Backaryd and 06:42 at Ronneby Resecentrum. The difference prevents validating the original minute. It cannot establish when a change happened.

## Reproduce the review

Run at repository root with Python. The [case file](residual.json) records every question ID and the digests of the frozen results and timetable slices. The [checker](residual.py) receives the earlier query and the prior decision. It compares with the retained-minute labels only after deriving answers. [Tests](residual_test.py) remove reference labels before derivation, reverse source order and challenge permission, direction, time, identity, missing data and operator boundaries.

```powershell
python -X utf8 -m validation.scale.residual --check
python -X utf8 -m unittest validation.scale.residual_test
```

The [national inputs](PLAN.md) were supplemented with the [12 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261212.zip) and [14 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261214.zip) releases. Blekingetrafiken uses 6, 9 and 14 December. Kronoberg uses 12 and 14 December. Each file covers both dates in its comparison. The [rebuild check](residual_rebuild.py) authenticates the two national ZIPs and reconstructs the three additional slices without rewriting them. Separate releases and publications may share data.

For the optional document check install pypdf (verified with 6.21.4). Place the accessible files in `local-notes/scale-urban/02Ronneby-4-text.pdf`, `local-notes/scale-regional/129-text.pdf` and `local-notes/scale-regional/174-text.pdf`. The online switch reruns [seven planner searches](residual_planner.py) and checks dated links, direction, displayed calls, estimate markers, bays and journey notes. It checks the positive observations separately from the unanswered search. The URL may stop supporting historical dates.

```powershell
python -X utf8 -m validation.scale.residual_rebuild sweden-20261212.zip sweden-20261214.zip
python -X utf8 -m validation.scale.residual --check --operator local-notes --online
```
