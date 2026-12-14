# Karlshamn line 1 · What happens at Stora vägen?

**The operator’s dated planner shows a journey with zero changes in all 23 cases.** On 19 December 2026 every requested departure is listed. On 26 December it lists **16 at the original minute**. For the other **seven** the first listed departure at or after the requested time is 30 minutes later. This resolves the published journey question for X259–X281. It gives no general permission to merge bus records elsewhere.

On 14 December we searched [Blekingetrafiken’s journey planner](https://www.blekingetrafiken.se/reseinformation/sok-resa/) in [advanced search](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx). We requested a departure at each original minute on each date. We selected city buses, disabled walking to another stop and checked the exact stops. The [holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on 26 December.

| Passenger question | 19 December | 26 December |
| --- | --- | --- |
| X259 · 07:19 | 07:19 → 07:29 → 07:33 | 07:19 → 07:29 → 07:33 |
| X262 · 09:49 | 09:49 → 09:59 → 10:03 | 10:19 → 10:29 → 10:33 |
| X274 · 15:49 | 15:49 → 15:59 → 16:03 | 16:19 → 16:29 → 16:33 |
| X281 · 22:19 | 22:19 → 22:29 → 22:33 | 22:19 → 22:29 → 22:33 |

The three clocks show boarding at **Asarum Storgatan**, the call at **Stora vägen**, then arrival at **Svängsta centrum**. The planner calls the origin *Storgatan Asarum*. All times are local to Sweden. The omitted boardings are 09:49, 10:49, 11:49, 12:49, 13:49, 14:49 and 15:49. Each sits between two hourly departures at 19 minutes past the hour on Boxing Day. The next option provides a comparison. It does not establish that one particular vehicle replaced another.

## What connects the two trip records

1. **The passenger itinerary.** Each search returned four options. All 184 displayed options, including overlaps and neighbouring services, show line 1 towards Svängsta, platforms B to A, 13 calls and zero changes. There are only 39 distinct selected journeys across the two dates. We require both the departure immediately before the requested minute and the first one at or after it. We check the date, departure search mode, line, station IDs, platforms, sign, transfer count, duration and every stop in order. The first 07:19 request also shows a 02:39 option before the study window. The seven 09:49–15:49 omissions are each bracketed within the study window.

2. **The printed journey.** The [Saturday grid on page 8](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_1_260810_270613.pdf#page=8) and the [Sunday grid on page 9](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_1_260810_270613.pdf#page=9) group seven times in each selected column. The [Saturday accessible text on pages 43–48](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_1_260810_270613_Tillganglig.pdf#page=43) and [Sunday text on pages 49–53](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_1_260810_270613_Tillganglig.pdf#page=49) give each journey one heading from City Gross. The timetable groups Asarum Storgatan and the arrival in Svängsta under that heading.

3. **The two national editions.** In both [3 and 10 December extracts](README.md#reproduce) line 1 in Karlshamn uses route `100000000031000001-1` for Blekingetrafiken. Each edition contains 52 active records on 19 December and 33 on 26 December. The validator checks the complete paths, including three out-of-window journeys from City Gross on the 19th. For each of the 39 selected journeys it finds one arrival and one departure at Stora vägen in the relevant minute. Both match at the recorded second. The second record calls at Recordvägen, then Svängsta centrum, and later returns to Asarum Storgatan. That second Asarum visit occurs 27 minutes after the passenger boarded.

4. **The regional edition.** The [9 December Blekinge archive](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) matches the selected trip IDs, calls and seven timetable times. Both records meet at Stora vägen A. The route direction switches from 0 to 1. The regional stop sign changes from Svängsta to Centrum via Korpadalen. The [regional data definitions](https://www.trafiklab.se/api/gtfs-datasets/overview/static-data/) mark `timepoint=0` calls as approximate. Intermediate clocks can differ by a minute. For example, on X259 the planner shows 07:31 at Recordvägen, the regional archive has 07:30:36 and the national archive has 07:30. This study compares scheduled boarding minutes. It cannot certify exact operating seconds.

| Stop | Planner ID | National ID | Regional physical stop |
| --- | --- | --- | --- |
| Asarum Storgatan, outbound | 10003014 | 740000583 | B · 9022010003014002 |
| Stora vägen | 10003032 | 740032468 | A · 9022010003032001 |
| Recordvägen | 10003036 | 740032471 | B · 9022010003036001 |
| Svängsta centrum | 10003026 | 740000197 | A · 9022010003026001 |
| Asarum Storgatan, return | Outside the selected itinerary | 740000583 | A · 9022010003014001 |

None of these archive records explicitly authorizes an [in-seat transfer](https://gtfs.org/documentation/schedule/reference/#transferstxt). They contain no shared block IDs or relevant transfer records. Platform and time agreement alone could not resolve the ambiguity. The dated passenger planner provides the zero-change instruction. Its data may share errors with the printed material and the feeds. A direct itinerary does not establish the identity of the physical bus, actual service, or future arrangements. This is a separate follow-up. The [original predictions](first.json) and [first score](result.json) keep all 23 holds.

## Reproduce the review

The [validator](split.py) uses [46 compact observations](split_observations.txt) and the pinned printed key. Each observation contains the travel date, requested boarding time, preceding option, number of changes, then the 13 times on the first qualifying journey. The stop order is in `STATIONS`. Only normalized facts are published. Raw result pages, cookies and session details stay out of the repository. The [review](split.json) links every question to both records, the accessible pages and the printed grids.

```sh
python -X utf8 -m validation.holiday26.split --check
python -X utf8 -m unittest validation.holiday26.split_test
```

These commands run offline. They verify the recorded planner facts, frozen study, two national extracts, reconstructed paths and all 23 reviewed pairs. The [negative tests](split_test.py) reject platform swaps, duplicate segments, altered query dates, other operators, changed transfer counts, changed access, missing options and mismatched calls.

Optional checks independently re-read the original sources. Use the [file names, publisher hashes and PDF dependencies](READINGS.md) for the two Karlshamn line 1 PDFs. The regional ZIP has SHA-256 `a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341`. All three optional sources and all saved responses were verified on 14 December 2026.

```sh
python -X utf8 -m validation.holiday26.split --check --pdf-dir PDF_DIRECTORY --regional BLEKINGE.zip
python -X utf8 -m validation.holiday26.split --check --planner-dir RESPONSE_DIRECTORY
python -X utf8 -m validation.holiday26.split --check --live
```

The response directory must contain the original Windows-1252 HTML for each dated request named `YYYY-MM-DD-HHMM.html`, for example `2026-12-26-0949.html`. Only `--live` contacts the public planner. It repeats 46 paced searches and fails on changed answers or an unrecognised format. The dates must still be searchable. A failed refresh never substitutes missing service or overwrites the original observation.
