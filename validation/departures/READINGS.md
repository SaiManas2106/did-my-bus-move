# Printed timetable readings and dated cross-checks

**The original label set contains 2,011 boarding questions. Four share a disputed departure.** The 1 January 2027 conflict below emerged after the first score. Preserve the printed reading and first score. Withhold advice on the affected trip.

The [selection](PLAN.md) was [committed before extraction](https://github.com/SaiManas2106/did-my-bus-move/commit/d1d101a). A separate machine-assisted reader used the operator's two PDF formats and [holiday calendar](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) without inspecting the new feeds or predictions. The [reference](reference.json) was [committed before prediction](https://github.com/SaiManas2106/did-my-bus-move/commit/28a1190). The timetable formats and journey planner can share data. These findings concern planned times only.

## Original readings

Each route links to its printed grid. Both URLs and both SHA-256 digests per route are in the reference. The grid reader used cell positions and expanded repeat blocks. The accessible reader independently read individual journeys. They agreed on the order and times of **5,434 calls across 840 columns** of the selected numbers, including school and out-of-window journeys. The count includes the separate Thursday/Sunday columns where reproduced in both day groups. The controls use the weekday section once. Agreement on clocks does not settle holiday eligibility.

| Line | Grid pages checked | Earlier columns used | Unique questions | Minutes retained in print |
| --- | --- | ---: | ---: | ---: |
| [1](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_1_260810_270613.pdf) | 1–3, 5–8 | 178 | 887 | 293 |
| [2](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_2_260810_270613.pdf) | 1–4 | 100 | 491 | 14 |
| [4](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_4_260810_270613.pdf) | 1–6 | 102 | 197 | 14 |
| [5](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_5_260810_270613.pdf) | 1–11 | 108 | 361 | 5 |
| [121](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_121_260810_270613.pdf) | 1, 3 | 0 | 0 | 0 |
| [175](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_175_260810_270613.pdf) | 1–2 | 2 | 2 | 2 |
| [211](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_211_260810_270613.pdf) | 1–2 | 0 | 0 | 0 |
| [362](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_362_260810_270613.pdf) | 1 | 1 | 4 | 4 |
| [562](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_562_260810_270613.pdf) | 1, 3 | 18 | 69 | 69 |
| **Total** | | **509** | **2,011** | **401** |

### Interpreting repeated or empty pairs

- A dash denotes an absent timed call. The printed stop sequence keeps the original positions. Selection uses the endpoints only when both occur in order on one direct column. Each boarding minute at 05:00–22:59 counts once per directed pair. One journey can serve several questions. No previously assessed unordered pair on the same number recurred.
- **1 and 2.** Thursday 17 December uses the weekday grid and 31 December uses Saturday. Friday-only extensions fall outside these questions. Christmas Eve exclusions do not apply. The expanded heading on 1 is Kungsmarken B-huset. On 2 the express calls at Varvet and the calls at Bergåsa station do not coincide on one qualifying column in either direction. A change to line 122 beyond Jämjö Parkvägen adds no eligible segment.
- **4 and 5.** Friday 18 December uses the weekday grid and 1 January uses Sunday. On 4, Bergåsa station ↔ Varvet has no qualifying column. On Sunday the pairs involving Amiralen also have no qualifying columns. On 5 the school-only 07:35 from Karlskrona centrum was excluded. The return section still serves Dalby → Roslundavägen → Nättraby hörnet in that order. Its zero-based order is `[7,6,5,4,1,2,3,0]`. Both directions print the Dalby → Nättraby hörnet segment. The earlier reading has 45 repeated minutes and the Sunday reading 14, each counted once. No earlier column serves Roslundavägen → Skillingenäs or Nättraby hörnet → Dalby. Sunday adds no eligible reverse of either pair, or journeys between Varvet and Bergåsa station.
- **Regional controls.** Use 16 December and 13 January, both Wednesdays. Every line 121 weekday column is marked T and every 211 column R, both school-only. Retain the five printed stops and four empty pairs for each. Only Eringsboda ↔ Holmsjö belongs to 175. Remaining columns are line 172 or a train. The single 362 column has no return. On 562 the 19:50 return sits under the Friday-only heading on page 3 even though the accessible PDF groups it with weekday departures. Exclude it and the 23:17 return, which is too late. Keep ordinary weekday 562 questions despite potential operator boundaries. No connecting line 635 calls, Saturday reservation services or replacement routes enter the test.

## Dated review of line changes

The [line 4 accessible table](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_4_260810_270613_Tillganglig.pdf#page=19) mentions continuing as 172 after Rödeby centrum on five services also timed to Rödebyholm. See pages 19, 20, 21 and 25. The [172 listing](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_172_260810_270613_Tillganglig.pdf#page=8) records the same departures and a continuation, without separate Rödebyholm times. On 15 December the [operator planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) showed each as a direct line 4 journey with zero changes, Uranvägen Torskors B → Rödebyholm B on 18 December. The matched boarding minutes are 08:13, 09:13, 12:13, 16:53 and 18:13. Planner arrivals are one minute earlier than print for the first four, two minutes earlier for the fifth. At 16:53 the planner also shows Rödeby centrum at 17:10 versus 17:03 in print. The check concerns boarding and through travel to the selected destination only.

The [line 5 notes](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_5_260810_270613_Tillganglig.pdf#page=32) on pages 32 and 34 mention continuing as 154. The planner showed direct line 5 from Bergåsa station B to Nättraby hörnet A at 15:46 and 17:28 on 18 December. The [seven planner observations](reference_direct.py) preserve the signs, times, estimate markings, stop order, date and bays. No new boarding labels were introduced.

## The 22:25 on 1 January requires operator clarification

The [line 5 grid, page 5](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_5_260810_270613.pdf#page=5) prints a Monday–Friday 22:25 from Karlskrona centrum and a second 22:25 under **Torsdag,Söndag** with note S. That note specifies additional nights after All Saints’ Day, Christmas Day, Good Friday and Walpurgis Eve. New Year’s Day is absent from that list. The [accessible Sunday section on page 44](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_5_260810_270613_Tillganglig.pdf#page=44) starts with 22:25. The separate regular Sunday grid on page 11 ends at 21:44. The initial reading included the 22:25 on 1 January under the announced Sunday service. On the earlier Friday it included only the ordinary weekday copy.

A subsequent [dated planner check](reference_late.json) requested city buses at 22:24 on ten dates, independently to NKT Arena Karlskrona Rosenholm and Nättraby hörnet. Across 20 searches the reader checked 80 detailed results, some describing the same trip.

| Dates searched | Results to both destinations |
| --- | --- |
| 17, 18, 25 and 31 December 2026 | Direct 22:25, arriving at NKT 22:41 and Nättraby hörnet 22:54. Only Christmas Day shows the S note. |
| 20, 26 and 27 December 2026, 1, 3 and 6 January 2027 | 21:44 followed by the next morning. On New Year's Day the next displayed departure was 07:36 on 2 January. |

Four initial questions share the disputed trip on 1 January. D1921 is Karlskrona centrum → NKT Arena Karlskrona at 22:25. D1829 is Bergåsa station → Nättraby hörnet at 22:32. D1721 is NKT Arena Karlskrona → Roslundavägen at 22:41. D1629 is Dalby → Nättraby hörnet at 22:48.

These searches corroborate the earlier boarding and reveal a source conflict for the holiday. An omitted search result cannot establish cancellation. Keep all four original labels and the initial score visible, withhold advice and ask the operator how note S applies on these dates. The observed 26-stop path includes estimated intermediate calls. Its use is limited to identifying potentially affected journeys.

## Reproduction

The saved readings, tests and checks below use the Python standard library. The optional online check repeats dated searches with `--online` on either planner command. A changed result or expired travel date requires review.

```powershell
python -X utf8 -m unittest validation.departures.reference_test
python -X utf8 -m validation.departures.reference_direct
python -X utf8 -m validation.departures.reference_late --check
```

For extraction, place the 18 PDF files linked under `source` in [reference.json](reference.json) in a single directory with their published filenames. The [reader](reference.py) verifies the archive fingerprints before comparing every selected clock and stop. Reproduced with pdfplumber 0.11.9 and pypdf 6.21.4.

```powershell
python -X utf8 -m validation.departures.reference --pdf-dir DIRECTORY --check
```
