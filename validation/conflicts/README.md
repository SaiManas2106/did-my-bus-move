# Eight unanswered boarding questions

Seven national editions agree about the morning departures in all eight cases. A regional timetable supports the same pattern. **All eight questions remain open.** The printed timetables do not specify the date restrictions needed to reconcile them with the archive calendars. The [seven-line retest](../independent/RETEST.md) still has 266 decisions in 274 questions. This review changes no scores, boarding rules, warnings or suggested alternatives.

[Case evidence](result.json) · [Regional observations](regional.json) · [Original printed readings and PDF checksums](../independent/printed.json) · [Stop identification](../independent/STOPS.md)

## Line 630 towards Olofström

The [weekday grid, page 3](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=3) and [accessible timetable, page 8](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613_Tillganglig.pdf#page=8) show two columns from City Gross. The 3 November edition gives no separate start or end date for either one. The [14 December change notice](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/) describes a different departure from Norra Vilboken towards Karlshamn. Its date alone cannot establish the return timetable.

| Stop or question | Friday 11 Dec | Monday 14 Dec | Friday 18 Dec |
| --- | ---: | ---: | ---: |
| City Gross | 05:58 | 05:56 | 05:56 |
| Pukaviks rondell · L019, L020 | 06:22 | 06:20 | 06:20 |
| Kylinge · L026, L027 | 06:27 | 06:25 | 06:25 |
| Jämshög · L033, L034 | 06:35 | 06:33 | 06:33 |
| Norra Vilboken arrival | 06:49 | 06:47 | 06:47 |

These are archive times. The first column's trip ID is `100630000002000001`. Its last active date in the review window is 11 December. The other column, `100630000102000001`, starts on 14 December. They have 42 calls each and never overlap in this window. These six questions concern the same two timetable columns. Kylinge and S Kylinge are separate stops in both feeds.

**L201** compares 18 and 25 December. On 18 December the archives list 06:20 and 07:03 in the morning from Pukaviks rondell towards Jämshög. The printed 06:22 is already absent. The [Christmas notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service with additional night buses. The [Sunday grid, page 5](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=5) and all seven archives agree on 09:02 as the only direct boarding in the morning window. Its trip ID differs between November and December releases. The unresolved part is the **original Friday**.

## Line 682 from Kyrkhult

**L045** asks whether 07:32 remains available on 11 and 18 December. The [weekday grid, page 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_682_260810_270613.pdf#page=1) and [accessible edition, page 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_682_260810_270613_Tillganglig.pdf#page=1) put the school-day conditions on the 07:10 trip from Ryd. The separate 07:32 start from Kyrkhult has no printed qualification. Both Fridays have 06:11, 07:28, 08:37 and 09:20 in the archives towards Biskopsmåla.

| Dated trip | Kyrkhult | Biskopsmåla | Activation observed in the window |
| --- | ---: | ---: | --- |
| `100682000003000001` from Ryd terminal, 35 calls | 07:28 | 07:37 | Weekdays 7–18 December, then 11 January |
| `100682000005000001` from Kyrkhult, 20 calls | 07:32 | 07:41 | 21–23 and 28–30 December, 4–5 and 7–8 January |

The [municipal school calendar](https://olofstrom.se/download/18.2d42f23319b3549eecc18d52/1769080355126/L%C3%A4s%C3%A5rstider%20f%C3%B6r%202026_2027.pdf#page=1) ends the autumn term on 18 December and starts the spring term on 11 January. The published trips align with that break. There is a counterexample to using the school calendar alone. On 27 November, a municipal study day, the two November archives still list 07:28 and omit 07:32. The calendar cannot determine the missing qualification, and 07:28 cannot stand in for 07:32.

## How to verify

The [review](evidence.py) checks 36 consecutive dates from 7 December 2026 through 11 January 2027. On each date, it scans all active journeys on the requested line for direct service along the five ordered pairs in the eight questions. The scan requires unique stop IDs, matching names, ordered calls and ordinary pickup and drop-off permissions. It compares all departures from 05:00 through 09:59 local service time without rounding or matching by proximity. Separately, it verifies the four column IDs, call positions, times, visit counts and active dates. The [tests](test_review.py) also reconstruct the four service calendars directly from the raw ZIP rows.

The [regional copy](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) is a 9 December Blekinge edition captured on 10 December by [Mobility Database](https://mobilitydatabase.org/feeds/gtfs/mdb-3245). It agrees on the four trip IDs, active dates, corresponding checkpoint positions and the morning minutes for all five pairs. Its relevant calls use [timepoint 0](https://gtfs.org/documentation/schedule/reference/#stop_timestxt), indicating estimated or interpolated times. The national sources omit this field. In the case evidence, `exact` means the archive lists that precise printed minute. Neither feed establishes actual bus movements. Samtrafiken supplies both formats, so agreement across releases and formats is a consistency check with a shared source.

For an offline check, run the following from the repository root.

```sh
python -X utf8 -m validation.conflicts --check
python -X utf8 -m unittest validation.conflicts.test_review
```

The check verifies the frozen retest, printed readings, five small [route samples](fixtures), two [reused samples](../independent/fixtures) and regional observations by SHA-256. It recomputes the full report. The regional observations include a digest of every morning in date and pair order, including empty services. Each line contains the ISO date, line, two national stop IDs and sorted boarding times separated by pipes and terminated by a newline. Trip numbers are compared separately.

For a complete source rebuild, save the original Samtrafiken [GTFS Sverige 2](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) CC0 ZIPs with their original filenames under `local-notes/history`. Use the archived editions for [11 Nov](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261111.zip), [25 Nov](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261125.zip), [3 Dec](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261203.zip), [4 Dec](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261204.zip), [6 Dec](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261206.zip), [9 Dec](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261209.zip) and [10 Dec](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261210.zip). Save the regional copy as `local-notes/extension/region-20261209.zip`. These selected editions are dated before the two Fridays. No claim concerns intermediate releases or the time at which a file was available.

```sh
python -X utf8 -m validation.conflicts.rebuild local-notes/history
python -X utf8 -m validation.conflicts --check --regional local-notes/extension/region-20261209.zip
```

The [builder](rebuild.py) checks the source hashes before extraction and compares all rebuilt samples byte for byte. The optional regional check re-extracts the observations from the complete ZIP. Operator PDFs can change at the same URLs. Resolving these questions would require evidence that dates both line 630 columns and explicitly states when the 07:32 line 682 departure applies.

| Distributed file | SHA-256 of extract | SHA-256 of national ZIP |
| --- | --- | --- |
| [`blekinge-20261111.zip`](fixtures/blekinge-20261111.zip) | `b6e3c623934df87c3d30e74f2ba89cecfd824481a6ad39878f3e13cadbadd200` | `77b66447c8662efadd87f3b25fa6874b0dd332017556be061df0dad75e7f9a7e` |
| [`blekinge-20261125.zip`](fixtures/blekinge-20261125.zip) | `66c9d48b941be93239bba5512d7e187a807d719e29cd73096509dc6672f4e22b` | `1f77e660cbf1ca30f8b17efe5d9cdce5771e0b9d199ae6bd883bceb7089615c6` |
| [`blekinge-20261204.zip`](fixtures/blekinge-20261204.zip) | `aa1e0017f7c165f5a0771680f5d37b987d0c6bbb39dc1eb3432b098362a88c57` | `8db03ec132d79cc3f6bf1ee9dad395cc2dedfdf144cc09c0ef2e032092c3b5e8` |
| [`blekinge-20261206.zip`](fixtures/blekinge-20261206.zip) | `886538530973a45b3e37816e1593a721706777c471001aede054b54088c32277` | `1eb22be876bab90fa00861b902b10610427ebc5305b81d60bbb6b8e4ce9e27d4` |
| [`blekinge-20261209.zip`](fixtures/blekinge-20261209.zip) | `213b82f45df2bbae7500b7e6565bb1a8732b352bcda47d8f944963ce2680c32a` | `0cab5142567f86b00976c8fc9bcb3e0abba9e82a1a73447b1a093b71a26b8821` |
