# Published evidence for new pairs

The [initial plan](PLAN.md) and [supplemental control](CONTROL.md) use the [holiday service notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) dated 9 December 2026. All three service dates are Saturdays. Read Sunday service for 26 December, ordinary Saturday for 19 December and 2 January. The national archive, checker and predictions played no part in these readings.

| Line and group | Grid pages, first → second | Earlier eligible journeys | Questions | Minute changed | Minute retained |
| --- | --- | ---: | ---: | ---: | ---: |
| [3](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_3_260810_270613.pdf) · holiday | 4–5, 11 → 6, 12 | 58 | 174 | 142 | 32 |
| [6](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_6_260810_270613.pdf) · holiday | 2, 7 → 3, 8 | 53 | 106 | 72 | 34 |
| [682](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_682_260810_270613.pdf) · control | 1, 2 → 1, 2 | 0 | 0 | 0 | 0 |
| **Initial plan** | | **111** | **280** | **214** | **66** |
| [630](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf) · supplement | 2, 4 → 2, 4 | 14 | 14 | 0 | 14 |

Each printed bus contributes up to three distinct questions. The earlier studies used some of these same dates, buses and stops. None of the selected unordered pairs was in an earlier boarding selection on that line. For example, [the previous city study](../forward/PLAN.md) used the adjacent stops within its list. This time the Bastasjö endpoint is paired directly with Lyckeby centrum, and Spandelstorp is paired with Bergåsa station. [The earlier regional study](../independent/PLAN.md) used Kylinge with Jämshög or Pukaviks rondell.

## Reading checks

- **Line 3.** Expand the repeat on page 4 and both separate repeats on page 11. Spandelstorp has departures in opposite directions at nine identical minutes on 19 December. Only the column continuing to Bergåsa station qualifies for the selected direction. Twelve questions have the same boarding minute and a different time at the destination. They count as retained minutes. Page 5's final two departures and the late columns on pages 11 and 12 fall outside the window.
- **Line 6.** Read the lower section of page 2. Verkö and Verkö färjeterminalen are separate rows. The last four Saturday journeys on page 7 end at Verkö, but all four fall outside the window. The restrictions on overnight columns for both city lines do not affect any selected departure.
- **Line 682.** Both Saturday columns show a telephone symbol. Both accessible paragraphs require advance booking. Neither includes a time at Norra Vilboken. No ordinary direct question qualifies. The empty pages remain in the reference with zero columns.
- **Line 630.** Only the upper section on page 2 is Saturday. Exclude 23:31 from Olofströms resecentrum. The 22:38 departure from City Gross on page 4 reaches Kylinge at 23:07, after the window. Exclude this and the night service at 02:30 from Kylinge. Each direction contributes seven control questions. These are reported separately.

No ambiguous labels and no duplicate boarding minutes within a directed pair were found. For each eligible boarding from 05:00 through 22:59, search the later columns for the same minute and ordered stop pair. On 14 December 2026 a fresh download of all eight operator files matched the saved hashes. The two formats agree on all selected calls, including the late journeys removed by the time filter. They originate with the same operator and may share errors.

## Reproduce

[The reference](reference.json) stores links and SHA-256 digests for eight PDFs. Download each source's `url` and `accessible` files into one directory as `unseen-<line>-grid.pdf` and `unseen-<line>-text.pdf`. With Python 3.11 or later, pdfplumber and pypdf, run `python -X utf8 -m validation.unseen.readings <directory>` from the repository root. This optional check reads only the operator documents and saved reference. It expands hourly patterns, cross-checks ordered calls against the journey paragraphs and verifies all eight hashes.

The `pairs` field holds zero-based indices into `stops`. A reverse column follows reversed stop order. A forward pair of indices `a, b` becomes `n - 1 - b, n - 1 - a` in a reverse column with `n` stops. Retained-minute labels describe a published schedule only.
