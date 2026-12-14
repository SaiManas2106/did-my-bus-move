# Regional timetable readings

The [selection](REGIONAL.md) preceded minute extraction. The two formats of each of the five [operator timetables](https://www.blekingetrafiken.se/tidtabeller/) agreed on every selected column, time, blank call and journey flag. These readings were produced without consulting archive schedules, app results or stop aliases. Both publications can share errors. This is a comparison of planned service, and says nothing about whether a particular bus ran.

| Line and comparison | Pairs planned, unordered | Directed pairs with eligible boardings | Earlier minutes | Absent later | Same minute | Uncertain |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 129, 18–25 Dec | 6 | 12 | 12 | 12 | 0 | 0 |
| 174, 18–25 Dec | 10 | 12 | 12 | 12 | 0 | 0 |
| 240, 18–25 Dec | 15 | 9 | 45 | 40 | 5 | 0 |
| 370, 18–25 Dec | 5 | 10 | 20 | 20 | 0 | 0 |
| 150, 18–25 Dec | 13 | 26 | 442 | 442 | 0 | 0 |
| 150, 19–26 Dec | 5 | 10 | 100 | 5 | 90 | 5 |
| 150, 19 Dec–2 Jan | 6 | 12 | 120 | 0 | 120 | 0 |
| **Total** | **60** | **91** | **751** | **531** | **215** | **5** |

Each question concerns one earlier boarding minute and directed pair. Arrival time may change. None of these questions repeated. Of the 120 directed pairs, 29 provided no earlier boarding on the selected number. They remain in the selection and yield no invented departure. Line 150 contributes 662 questions. A single journey serves several pairs, and the two Saturday groups share the earlier timetable. The counts measure the size of this reference set before scoring.

## Reading decisions

- Line 129, pages 1–2. The 2 and 6 columns are separate journeys. Alighting restrictions at Strågeryd and Sälleryd are outside the chosen stops. Both directions explicitly say “Inga avgångar” for Sunday in the accessible edition. The grid only lists weekdays.
- Line 174, pages 1–2. The line 4 column serves Rödeby centrum, with the reverse journey continuing as 172 to Stengöl. The separate 174 journey starts at Stengöl at 17:19. Both 174 columns leave Rödeby centrum blank. Both Sunday sections are explicitly empty in the accessible edition and absent from the grid.
- Line 240, pages 1–4. Read the red 240 badges only. The 17:08 from Växjö continues as 840 after Tingsryd. The Sunday arrival at Tingsryd at 14:55 and another column departing there at 14:55 are separate journeys. Backaryd and Backaryd v.27 are separate rows.
- Line 370, pages 1–2. The note limiting stops to named calls covers the selected stops. Ignore connecting 240/840 rows. Omit the unselected Väggaskolan row without breaking a direct journey.
- Line 150, pages 1–6. Keep both weekday blocks on page 4. On pages 2–3, drop the 06:08 departure marked d through 13 December and keep the 06:00 departure marked o from 14 December. Ignore columns entirely outside boarding hours. A 22:56 boarding with a 23:01 arrival still counts.
- On [line 150, page 6](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_150_260810_270613.pdf), the 22:15 from Karlskrona centrum carries the same S note as the two overnight departures. **“S) Går även natt efter Alla helgons dag, Juldag, Långfredag och Valborgsmässoafton.”** The [holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service with night buses on 25 December and Sunday service on 26 December. The note says “also” and does not establish how the late trip is treated on 26 December. Retain the printed column and withhold the five affected comparisons to Stadshuset Maxi at 22:15, 22:21, 22:31, 22:39 and 22:51. The `uncertain` triples record zero-based origin and destination indices and the earlier boarding minute. These five questions earn no accuracy credit.

## Reproduction

[regional.json](regional.json) records both URLs and SHA-256 digests per line. Each block gives the grid page number and its columns in travel order. A dash means no advertised call on this numbered journey. [regional.py](regional.py) checks the selected pairs, time order, counts, uncertainty markers and a digest over the complete fixture. The first command needs only Python.

```powershell
python -X utf8 -m validation.scale.regional --check
python -X utf8 -m validation.scale.regional --check --pdf-dir local-notes/scale-regional
```

The second command also reads the original PDFs using pdfplumber 0.11.9 and pypdf 6.21.4. Store the five original grid PDFs as `129-grid.pdf`, `174-grid.pdf`, `240-840-grid.pdf`, `370-grid.pdf` and `150-grid.pdf` in the specified directory. Store the corresponding accessible PDFs with `-text.pdf` instead of `-grid.pdf`. The URLs can change in place. A revised publication will fail the digest check. For each selected service day and direction, compare the grid cells under each numbered badge against the independently parsed accessible journeys before filtering dates and times. Omitting `--check` with that directory prints the verified JSON without updating the fixture.
