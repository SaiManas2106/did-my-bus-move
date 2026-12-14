# Five late line 150 comparisons

**One evening bus accounts for five first-run warnings.** The dated evidence supports a difference in advertised service on 26 December. The original ambiguity stays visible in the score and no passenger alert follows from this review.

The [Sunday grid, page 6](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_150_260810_270613.pdf) marks the 22:15 from Karlskrona with S. The [operator holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service with night buses on Christmas Day and Sunday service on Boxing Day. The original [reading](REGIONAL_READINGS.md) left five comparisons uncertain before seeing any predictions.

## Dated observations on 14 December 2026

For each origin, search the [public Blekinge planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) for a regional bus to Ronneby Stadshuset/Maxi on 19 and 26 December at the earlier boarding time. All times are local. Each 19 December departure arrived at 22:56 on bay B. On 26 December the planner showed a direct bus an hour earlier, arriving at 21:56, then the first listed next-day bus arriving at 06:59. The earlier journey is evidence of service that evening. Its practicality for a passenger is unknown.

| Case | Boarding stop | Bay | 19 Dec | 26 Dec evening | 27 Dec morning |
| --- | --- | --- | --- | --- | --- |
| S2304 | Karlskrona centrum Parkgatan | A | 22:15 | 21:15 | 06:18 |
| S2284 | Bergåsa station | B | 22:21 | 21:21 | 06:25 |
| S2264 | Nättraby E22 | B | 22:31 | 21:31 | 06:35 |
| S2244 | Listerby E22 | A | 22:39 | 21:39 | 06:43 |
| S2224 | Ronneby Resecentrum | B | 22:51 | 21:51 | 06:54 |

The Christmas Day control returned 22:15–22:56 with the same S note as the print. The subsequent 00:15 and 02:15 belong to the **morning** of 26 December. Searches use the full displayed stop sequence, direction, linked dates and times, route, headsign and bays. Intermediate times in italics are estimates. All six selected planner times on the late bus were printed without emphasis.

For each date, check the departure board at Karlskrona from 22:10 and the arrival board at Stadshuset Maxi from 22:55. Both show the late trip on 19 December, repeat the S row three times on 25 December, and explicitly return “Ingen resa hittad!” on 26 December. The query forms retain the requested stop, date, time and direction even when the visible board is empty.

Both pinned national files and the 9 December regional file agree about these minutes. Among all line 150 variants they list one 22:15 trip ID on 19 December, four on 25 December and none on 26 December. They list a 21:15 trip on all three dates. Repeated rows and IDs do not establish how many buses operated. The planner and feeds may share upstream data. A journey search can omit options. This review covers direct line 150 timetable entries only and cannot establish cancellations or actual journeys.

## Reproduce

[late.json](late.json) records the dated search windows, case IDs, planner stop codes, national IDs, physical platform IDs, board results and archive hashes. [late.py](late.py) checks the first-run cases against the two pinned national files and the saved observations offline. The optional switches verify the original regional file and reissue the 11 dated searches and six board queries. A live recheck depends on planner availability, timetable coverage and unchanged results.

```powershell
python -X utf8 -m validation.scale.late --check
python -X utf8 -m validation.scale.late --check --regional local-notes/airport9/dec9.zip --online
```
