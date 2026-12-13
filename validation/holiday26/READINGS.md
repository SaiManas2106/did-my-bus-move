# Readings and agency correction before prediction

All 430 questions and all 144 eligible timetable columns in the [original plan](PLAN.md) remain. Two automated readings of the [six source PDFs](printed.json) agree on the selected times, including the times of arrival. These are two formats from the same publisher. They are not independent human labels.

| Corridor | Original columns | Questions | Changes | Retained | Printed pages |
| --- | ---: | ---: | ---: | ---: | --- |
| Ronneby | 47 | 140 | 60 | 80 | 3, 7 → 4, 8 |
| Karlshamn | 47 | 141 | 42 | 99 | 3, 8 → 4, 9 |
| Regional | 50 | 149 | 145 | 4 | 1–2, 5–6 → 4, 8 |

**Agency correction.** The source catalogue includes the [561 timetable](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613.pdf). Checking the national agency and route tables before prediction showed that neither release assigns 561 to Blekingetrafiken. The operator for the selected corridor is Skånetrafiken (276), route ID `121120000293907096-561`. Other Swedish operators also use 561. A public number is insufficient evidence of identity.

Retain the original Blekingetrafiken-only question on all 430 rows. Keep 149 unavailable regional rows in that denominator. Show the 281 in-scope Blekingetrafiken questions separately. Also check those exact 149 questions under the verified regional agency, with its own separate score. Never let a Skånetrafiken decision answer a Blekingetrafiken query. Use the same frozen checker. Publish the outcomes even if the holiday notice and later service differ. No question has been replaced.

**Reconstruction.** The [reader](read.py) compares printed grid rows and the accessible journey text independently before writing any predictions. Ronneby pages 7 and 8 have a second Fanjunkarevägen row for the F17 trips. Page 7 also has an overnight journey starting beyond Hjorthöjden. On regional page 6 the 14:58 from Bromölla ends at Näsum Genvägen. The blank Jämshög cell must remain blank. The 14:58 journey therefore supplies two questions.

The timetable key has SHA-256 `b19cfd4a2d2e4ad33add3a1ed4b5b318a940b04330a0ba9c8abeb4305ba1d8b2`. To verify it, save the two PDF formats in a local directory as `02Ronneby-1`, `03Karlshamn-1` and `561`, each followed by `-grid.pdf` and `-text.pdf`. Run `python -X utf8 -m validation.holiday26.read DIRECTORY` with pdfplumber 0.11.9 and pypdf 6.21.4. The standard test suite does not require these packages or downloads.
