# Line 561 on 18 and 25 December 2026

**147 of 149 boarding questions have support from the dated planner as well as the timetable files.** Of those, 143 boarding minutes change and four stay the same. Two questions about one short journey remain open. Both refer to times also absent from the Christmas schedule, but we could not corroborate the original journey in the planner.

This review was made on 14 December 2026. It examines an already scored set of questions. The [first test](README.md) still records 149 unanswered regional questions. The [archive-name experiment](ASSISTED.md) is a separate diagnostic. This review issues no alerts and does not establish that a bus ran.

| Directed pair | Changed and corroborated | Retained minute | Held |
| --- | ---: | ---: | ---: |
| Jämshög Bygatan → Näsum Genvägen | 24 | 1 | 0 |
| Näsum Genvägen → Bromölla Axeltorp | 24 | 1 | 0 |
| Bromölla Axeltorp → Bromölla station | 24 | 1 | 0 |
| Bromölla station → Bromölla Axeltorp | 23 | 1 | 1 |
| Bromölla Axeltorp → Näsum Genvägen | 24 | 0 | 1 |
| Näsum Genvägen → Jämshög Bygatan | 24 | 0 | 0 |
| **Total** | **143** | **4** | **2** |

The 149 questions describe adjacent stop pairs on 50 different original trips. Three questions can refer to a single bus. There are 16 distinct target trips. [Open all 149 rows](regional.json).

## What the different boarding codes mean

The [printed grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613.pdf) and [accessible edition](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613_Tillganglig.pdf) are on Blekingetrafiken's website. Both dated national archives and the regional source identify the line as Skånetrafiken. A Blekingetrafiken-only question must stay unanswered.

The national files show scheduled access with code `0`. The [12 December Skåne edition](https://files.mobilitydatabase.org/mdb-3246/mdb-3246-202612130153/mdb-3246-202612130153.zip) supplies more detail. For **all 208 directed segments** on these two dates, the pickup at the origin and drop-off at the destination are code `3`. Both applicable booking-rule fields are empty. All the selected endpoint times have `timepoint=1`.

[Trafiklab's explanation for ordinary buses](https://www.trafiklab.se/docs/using-trafiklab-data/frequently-asked-questions/) and its [support clarification](https://support.trafiklab.se/org/trafiklabse/d/problem-med-pickup_type-och-drop_off_type-i-stop_t/) describe signalling the driver or pressing the stop button. The [field definitions](https://www.trafiklab.se/api/gtfs-datasets/overview/static-data/) distinguish this from arranging the trip by phone. We keep the signal qualification visible. A time comparison cannot promise an automatic stop. No rule here changes access on a different route, feed or date.

## What the evidence can establish

1. **Identify the exact journey.** The [two locked national extracts](PLAN.md) from 3 and 10 December agree with the regional file on the 160 dated segments on Friday 18 December and 48 on Christmas Day. For each, the checks require a unique trip, exact IDs, same calendar day, correct stop order, identical boarding and arrival minutes and the same trip identifier. The four physical stop groups have distinct platform IDs. Trips to Bromölla use B at the first three stops and A at the station. Returning trips use A throughout this sample.
2. **Check the full day.** For each directed pair on Christmas Day, both national files, the regional data and the two printed formats give eight options. The [original reading](READINGS.md) kept 45 within its time range. We checked the final three boarding times separately on [page 8](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613.pdf#page=8) and in the accessible text. The comparison uses the full timetable to check for a retained minute. A short journey search alone cannot demonstrate absence.
3. **Require positive planner evidence.** The [operator's search page](https://www.blekingetrafiken.se/reseinformation/sok-resa/) links to the [advanced planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx). We chose regional buses, fixed both endpoints and examined six directed stop pairs. The 54 grouped result pages and four targeted checks yielded 156 distinct direct segments on 18 December and all 48 on 25 December. The parser checks linked stop identifiers, intermediate sequence, displayed clocks, date, duration, headsign, platform, line and zero changes. It ignores next-day options when the requested date is 18 December. The letter *b* identifies a route via Olofström railway station. All returned direct options agreed with the matched regional records.

The sources can share upstream data. These are consistency checks within published schedules. A new accuracy evaluation needs separate questions.

## Cases to inspect

- **X372 and X397** refer to the same short trip, `121120000391025375`. [Page 6](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613.pdf#page=6) and all three dated files include 14:58 Bromölla station → 15:11 Bromölla Axeltorp → 15:17 Näsum Genvägen. The planner instead shows a 15:00 departure from Bromölla station towards Olofström, calling at Axeltorp at 15:13. That is a different trip. Searches at the exact original minutes and a separate search from Bromölla station to Näsum did not show the short trip. Its absence from a limited result list cannot establish cancellation. Both questions remain held. The same issue affects the 07:32 short trip from Näsum, outside the question set.
- **X306, X331, X356 and X380** keep their boarding minutes. X356 still leaves at 22:43 but reaches Bromölla station at 22:59 instead of 22:56. X380 still leaves at 21:00 but arrives at Axeltorp at 21:17 instead of 21:13. No claim is made that the whole journey is unchanged.
- **X381, X406 and X430** have a first later option after the 23:00 study cutoff. The distinct times 23:01, 23:18 and 23:23 all belong to one service. The review flags them as outside the original window and preserves the initial result. These are timetable comparisons only.

## Reproduce the checks

Run the following from the repository root. No network or third-party Python packages are needed.

```sh
python -X utf8 -m validation.holiday26.regional --check
python -X utf8 -m unittest validation.holiday26.regional_test
```

[regional.py](regional.py) checks the source hashes and joins the original questions to the dates and stops. It calculates the first same-or-later boarding on the complete target day before reading any assisted answer. In [regional.json](regional.json) the fields `original` and `reason` retain the raw archive-name experiment. The first test held all 149 at the name check. The `eligible` field identifies evidence for a schedule-only comparison. The `passengerAlert` field stays false throughout.

Each [regional extract row](regional_extract.json) records day, national origin and destination IDs, departure and arrival, two platform letters, headsign, trip ID, applicable pickup and drop-off codes and their booking-rule IDs. [Planner rows](regional_planner.json) share the first seven fields and end with the route footnote if present. No session state or travel history is included.

Optional checks use the exact [archive](ASSISTED.md#reproduce) and [PDFs](READINGS.md) with their original checksums. The PDF check requires pypdf and the filenames `561-grid.pdf` and `561-text.pdf`. Only the last command contacts the public planner. Requests are paced at least two seconds apart. Results can change or expire. Any difference must be reviewed separately. No source file is overwritten by these commands.

```sh
python -X utf8 -m validation.holiday26.regional --check --regional SKANE.zip
python -X utf8 -m validation.holiday26.regional --check --pdf-dir DIRECTORY
python -X utf8 -m validation.holiday26.regional --check --planner
```
