# City bus readings · 14 December 2026

The [urban selection](URBAN.md) was frozen at [800ca81](https://github.com/SaiManas2106/did-my-bus-move/commit/800ca81) before departure extraction. The reader used the operator's two PDF formats and the [holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) without inspecting the timetable feeds or predictions. Across the selected day sections, **3,578 timed calls on 607 printed journeys** agreed in both formats, including out-of-window entries. The counts include each ordinary Saturday section once. Both publications can share errors.

## Scope of the reference

| Area and route | Grid pages | Accessible sections, pages | Earlier columns | Questions | Retained minutes |
| --- | --- | --- | ---: | ---: | ---: |
| [Karlskrona 1](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_1_260810_270613.pdf) | 1–2, 4–6, 9–10 | 1–24, 43–80, 100–112 | 178 | 1,063 | 94 |
| [Karlskrona 2](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_2_260810_270613.pdf) | 2, 4–5 | 13–24, 40–51 | 52 | 312 | 109 |
| [Karlskrona 4](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_4_260810_270613.pdf) | 2–3, 5–6 | 10–17, 28–35 | 49 | 147 | 54 |
| [Karlskrona 7](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_7_260810_270613.pdf) | 1–2 | 4–7, 13–16 | 47 | 94 | 94 |
| [Karlskrona 8](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_8_260810_270613.pdf) | 1–2, 4–5 | 4–9, 14–20 | 47 | 93 | 56 |
| [Ronneby 4](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_4_260810_270613.pdf) | 1 | 1–2 | 12 | 12 | 0 |
| [Karlshamn 5](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_5_260810_270613.pdf) | 1–2 | 1–4 | 1 | 1 | 1 |
| **Before overlap exclusions** | | | **386** | **1,722** | **408** |

These are label counts. They say nothing about how many questions the checker answers. A single column can contribute several adjacent pairs. Each of six Ronneby loop columns contributes two directional records. There are 380 earlier printed journeys with at least one usable segment. No duplicate boarding minutes occurred within a selected directed pair on either date. The reference keeps all preselected sequences. Exclude the earlier Karlskrona line 4 pair Rödeby centrum ↔ Uranvägen at scoring time, removing 49 questions including 19 retained minutes. That leaves 1,673 urban questions, 389 retained and 1,284 changed. The sample is concentrated on line 1.

## Reading decisions

- We used the Stockholm service day and Sunday daytime tables on both 25 and 26 December. Night extensions and Christmas Eve qualifications do not change any selected boarding at 05:00–22:59. An arrival after 23:00 is allowed. No school-only, reservation or restricted calls entered the selected pairs. Each Saturday control uses one printed section for both dates.
- The [extractor](urban.py) places cells by row and column coordinates, preserving omissions. It expands each compact repeat between the two explicit departures bracketing the block. The repeated starts on line 1 page 1 run from 09:43 through 16:33. The following explicit departure is 16:43. The accessible reader independently verifies every journey's chronological list of timed stops. A changed call fails the check. The compact record uses a dash for any untimed or absent selected stop.
- The heading abbreviated to Kungsmarken B in the selection is printed **Kungsmarken B-huset**. The preselection heading filter stopped at the hyphen. The note about calling at C-huset does not shift B-huset. On return trips we compare only the selected stops, retaining intermediate calls when verifying the full column.
- Varvet has no timed trips in the selected weekend sections on lines 2 and 4. Amiralen has none on line 4. No pair bridges a missing stop. Line 7's continuation as line 8 begins beyond the selected journey. Line 8 lists Kyrkogården only towards Hästö in the selected daytime columns. A transfer on another line cannot supply a missing call.
- The Ronneby loop serves resecentrum twice around Påtorp. Preserve both times, splitting each printed trip at Påtorp. The accessible book explicitly lists no Sunday departures. In Karlshamn the outward Saturday column shows the ferry stop at 15:11 after leaving resecentrum at 15:00. Return columns time Campus Östra Piren instead of the ferry stop. Neither supplies a timed return pair, including the service introduced on 14 December.

## Reproduction

[The reference](urban.json) stores each pair of source URLs and SHA-256 hashes. Download both files per entry from the operator. Replace each filename prefix through `Stadsbuss_` with an empty string. Save the area code, area and line as for example `01Karlskrona-1-grid.pdf` and `01Karlskrona-1-text.pdf`, using `02Ronneby` and `03Karlshamn` for the other towns. Run from the repository root with Python and pypdf (verified with 6.21.4).

```sh
python -X utf8 -m validation.scale.urban --pdf-dir DIRECTORY --check
```

The check reads only local PDFs and the reference. It makes no prediction or network request.
