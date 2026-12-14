# Two line 3 buses at the same minute

**At all nine disputed boarding times on 19 December 2026, the bus from bay B at Spandelstorp is scheduled towards Bastasjö. The bus from bay A is heading towards central Karlskrona.** On 26 December, neither direction has a boarding at those nine minutes in the two national archives.

This follow-up uses the [amended dates](AMENDMENT.md). All nine questions remain held in the [first result](result.json) and the separate stop-name retest. The follow-up gives no additional answers to the automatic checker and sends no warnings. It does not evaluate the original January dates or actual bus movements.

## What the sources show

The [operator timetable](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_3_260810_270613.pdf) shows the two directions on pages 4–5 and 11 for Saturday, and pages 6 and 12 for [holiday Sunday service](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) on 26 December. We checked the [public planner](https://www.blekingetrafiken.se/reseinformation/sok-resa/) on 14 December. It displays the selected journeys with zero transfers.

| Case | Both bays on 19 Dec | Bay B reaches Bastasjö | Bay A bus left Bastasjö | Surrounding departures to Bastasjö on 26 Dec |
| --- | --- | --- | --- | --- |
| Y209 | 10:51 | 10:57 | 10:45 | 10:49 and 11:50 |
| Y210 | 11:21 | 11:27 | 11:15 | 10:49 and 11:50 |
| Y211 | 11:51 | 11:57 | 11:45 | 11:50 and 12:50 |
| Y212 | 12:21 | 12:27 | 12:15 | 11:50 and 12:50 |
| Y213 | 12:51 | 12:57 | 12:45 | 12:50 and 13:50 |
| Y214 | 13:21 | 13:27 | 13:15 | 12:50 and 13:50 |
| Y215 | 13:51 | 13:57 | 13:45 | 13:50 and 14:50 |
| Y216 | 14:21 | 14:27 | 14:15 | 13:50 and 14:50 |
| Y217 | 14:51 | 14:57 | 14:45 | 14:50 and 15:50 |

The [case records](spandel.json) preserve full trip IDs, terminal times and both sets of intermediate minutes. At 10:51 the Bastasjö bus is trip `100003000132000001`. It serves Spandelstorp at call 21 of 27 and reaches Bastasjö six minutes later at call 27. The opposing trip `100003000123000001` started at Bastasjö six minutes earlier, serves Spandelstorp at call 7 of 28 and ends at Karlskrona centrum at 11:15. It never visits Bastasjö again. Its next six segments take five minutes to Lyckeby centrum.

**Why the checker held these questions.** The [original direction check](https://github.com/SaiManas2106/did-my-bus-move/blob/ae9eb79cc79adfff3a0b8d54d2fd671eab9af40a/src/boarding.ts) requires both pickup and drop-off at the previously served destination on the reverse trip. Bastasjö is that trip’s first stop. The archive allows pickup there and marks drop-off unavailable. The checker therefore retains a partial record alongside the direct journey and withholds the warning.

**Where the sources differ.** The planner and archive agree at both ends of each reviewed segment. Some intermediate minutes differ by one. For example, the 10:51 towards Bastasjö shows 10:52 at Spandelstorpskolan in the planner and 10:51 in the archives. The platform and direction observations apply to these dated searches only. Sources can share upstream errors. The surrounding services are shown for comparison only.

## Reproduce the review

The [offline checker](spandel.py) verifies both [national archive extracts](READINGS.md), the printed reference and the first result. On each date it checks all five Blekingetrafiken route IDs numbered 3. It reads all 65 and 35 active paths on the relevant route and excludes eight additional journeys per day serving neither endpoint. It checks ordered calls, access, endpoint times and the entire set of daytime printed pairs. This full search supplies the evidence for missing minutes. A short planner result list alone cannot do so.

All 24 selected trip IDs match across editions. Three evening records outside this review have differing trip IDs. The nine pairs of opposing trips and six holiday options count each journey once even where searches overlap.

```sh
python -X utf8 -m validation.forward.spandel --check
python -X utf8 -m unittest validation.forward.spandel_test
```

Only the optional command below contacts the [advanced planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx). It repeats nine paced searches and verifies dates, city bus line, all seven linked station codes and timestamps per segment, platforms, direction and transfer count. The planner can change or stop returning historical dates. A failed repeat leaves the recorded evidence intact.

```sh
python -X utf8 -m validation.forward.spandel --check --planner
```
