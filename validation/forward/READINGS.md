# New year · reference before prediction

All 18 selected line and stop pairs remain. The unordered names on their respective lines do not overlap the 72 pairs found in earlier tests and diagnostic files. The same two city stops, Lyckeby centrum and Amiralen, are tested on both 3 and 6. Neither control line appeared in prior boarding scores. The four lines supply 116 eligible original journeys across 36 directions and **467 distinct boarding questions**. These measurements share vehicles, timetables and dates.

| Line | Grid pages, old → later | Original columns | Questions | Changed | Retained |
| --- | --- | ---: | ---: | ---: | ---: |
| 3 | 4–5, 11 → 6, 12 | 58 | 232 | 196 | 36 |
| 6 | 2, 7 → 3, 8 | 53 | 212 | 144 | 68 |
| 153 | 1, 2 on both days | 3 | 17 | 0 | 17 |
| 171 | 1, 2 on both days | 2 | 6 | 0 | 6 |
| Total | | 116 | 467 | 340 | 127 |

The [plan](PLAN.md) fixes the dates, selected calls, time window and exclusions. The [operator's notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on New Year's Day. Weekend headings and the separate Tuesday controls come from the line timetables.

## Cross-checks

[Two automated readings](read.py) agreed on every selected call and minute from both formats. These are two publications from one source. The grid reader expands both hourly patterns on page 11 of line 3. Page 2 of line 6 also contains weekday journeys above Saturday's timetable. Four late returns on page 7 end before the ferry terminal and are outside the boarding window. On lines 153 and 171 we removed the connecting columns for lines 5 and 4. The first 153 starts at Allatorp norra, so only three pairs from that column enter the sample. No selected pair was replaced.

The [reference](printed.json) includes the four public PDF links, their accessible alternatives and eight SHA-256 values. Its SHA-256 is `8428783eb1ccf6d75ae09135f77a556889b0511e5e116663813583377198adcb`. To verify it, save the two formats for each line as `forward-3-grid.pdf` and `forward-3-text.pdf`, changing the number for lines 6, 153 and 171. Run `python -X utf8 -m validation.forward.read DIRECTORY` with pdfplumber and pypdf. Only this optional step needs PDF tools.

The two national extracts keep all routes with these public numbers for agency 258. [Rebuild the extracts](rebuild.py) from the two [original archives](PLAN.md) using `python -X utf8 -m validation.forward.rebuild DIRECTORY OUTPUT` and the existing [archive hashes](../holiday26/rebuild.py). The [checker manifest](checker.sha256.json) records the source files used for the first predictions.
