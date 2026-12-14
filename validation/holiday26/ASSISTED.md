# Selecting the archive stop names by hand

**Subsequent line 561 check.** [Trafiklab’s FAQ](https://www.trafiklab.se/docs/using-trafiklab-data/frequently-asked-questions/) clarifies that code 3 can represent ordinary bus stop signalling. The [regional review](REGIONAL.md) verified 147 scheduled minutes and held two questions. The experiment below records its original interpretation and decisions.

**14 December update.** In a [later check](REVIEW.md), all seven disputed airport departures appear in the dated planner. This diagnostic uses the frozen checker. The current checker blocks the unsafe archive-name shortcuts tested here.

**The first score stays unchanged.** This follow-up covers the 196 questions that failed the name check. The same pair of stops appears at several boarding times. We supplied the archive spelling after checking the stop IDs, neighbourhood and direction on both dates in both national releases. The checker received the original dates, public number, agency and time. No production alias or exception was added.

| Corridor | Questions | Raw warnings | Raw quiet | Raw holds | Disagreements with print |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ronneby, Blekingetrafiken 1 | 47 | 18 | 29 | 0 | 7 quiet |
| Bromölla corridor, Skånetrafiken 561 | 149 | 121 | 4 | 24 | 0 |
| **Total** | **196** | **139** | **33** | **24** | **7 quiet** |

None of the 139 raw warnings concerned a retained printed minute. Seven quiet answers conflict with the printed reading. The regional data also introduce timing or access limitations. **All 196 remain withheld.** The [diagnostic output](assisted.json) keeps these raw results and their limitations separate from [the first predictions](first.json). A conflict prompts review. A hold supplies no new passenger advice. The first test still counts each of these questions as unanswered.

## How we matched the stops

| Printed call | National archive name and ID | Independent checks within the corridor |
| --- | --- | --- |
| Fanjunkarevägen | Ronneby Fanjunkarevägen · `740032204` | Next to Kallinge torg · `740000104` and Kallinge kyrka. Branches serve Hangarvägen and Kallinge F17, Ronneby Flygplats, or terminate at the selected stop. |
| Jämshög | Jämshög Bygatan · `740000488` | Between Rosenhill and Sunnavägen. Trips turning at Näsum must not supply a Jämshög call. |
| Axeltorp | Bromölla Axeltorp · `740014612` | Between Näsum Axeltorpsvägen and Allarp Leingarydsvägen. Distinct from the preceding stop and Hjärsås Axeltorp elsewhere in the regional data. |

[Both printed formats](READINGS.md) were checked before the first score. The [diagnostic](assisted.py) independently walks the national ZIP tables, checks the agency and actual service date, and requires unique endpoint IDs, names and coordinates. It checks permitted boarding and alighting, exact displayed minutes and stop order. In both editions it requires the selected Ronneby branches and the complete 561 segment through Näsum Genvägen (`740023393`) to Bromölla station (`740000141`), including the holiday calls at Kulturpunkten and Fågel Fenix väg. Every selected printed pair has a unique archive trip and matching arrival minute.

Two additional 561 records on 18 December supply five adjacent pairs beyond the printed key. One starts at Näsum Genvägen at 07:32. The other starts at Bromölla station at 15:00. Neither was added to the questions. On 25 December there are no additional in-scope 561 pairs. The wrong-operator controls remain held.

## Why the archive names cannot settle the questions

### Ronneby on 12 and 26 December

The regional release lists 51 and 32 trips on these dates. The [Saturday grid](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613.pdf#page=7) and the [Sunday grid used on Boxing Day](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613.pdf#page=8) show a second Fanjunkarevägen row on F17 departures. The [accessible text](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_02Ronneby_1_260810_270613_Tillganglig.pdf#page=36) also distinguishes the airport branch. On 12 December, 25 departures towards Kallinge torg record **two** Fanjunkarevägen platforms, A and D, at the same minute. On 26 December eight record both and eight record only D. The national feed represents each as one stop.

In the return direction seven old Kallinge torg boardings have **no Fanjunkarevägen time in the printed Sunday column**. Both national editions have the call. The regional records show a permitted alighting at platform C on the way to the airport. All selected regional calls on this line have `timepoint=0`, indicating approximate times. The national minute and printed time alone cannot establish precise platform service.

| Case | Boarding at Kallinge torg | Regional alighting time at Fanjunkarevägen C on 26 December |
| --- | --- | --- |
| X126 | 12:44 | 12:45:11 |
| X128 | 13:44 | 13:45:11 |
| X130 | 14:44 | 14:45:11 |
| X132 | 15:44 | 15:45:11 |
| X135 | 17:44 | 17:45:11 |
| X137 | 19:44 | 19:45:11 |
| X139 | 21:44 | 21:45:11 |

An eighth airport trip leaves at 22:53, without a corresponding original question. These seven discrepancies account for every raw quiet disagreement with print. The other 40 answers have the timing limitation. No assumption about which source is correct changes the first test.

### Skånetrafiken 561 on 18 and 25 December

The [printed line 561 journey](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613.pdf) and [accessible tables](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_561_260810_270613_Tillganglig.pdf) are published by Blekingetrafiken. The national and regional archive route belongs to Skånetrafiken. The regional file matches the 54 and 16 trips, including direction, short turns and the selected minutes. Jämshög Bygatan, Näsum Genvägen and Bromölla Axeltorp use platform B towards Bromölla and platform A on the return. The selected Bromölla station calls use A in both directions. These describe the specific archive, without giving current platform directions.

The national files allow ordinary boarding and alighting. All selected regional boardings and alightings have code `3`. [Trafiklab's static data definitions](https://www.trafiklab.se/api/gtfs-datasets/overview/static-data/) describe that as requiring coordination with the driver. This does not establish a telephone reservation requirement. The access difference affects **all 149 questions**, including the 20 raw holds for no nearby departure and four for incomplete journeys. For the other 125 the access difference is the recorded reason for withholding advice.

## Reproduce

After [project setup](../../README.md#try-it-locally), the standard offline check uses the two national extracts, locked readings, first predictions and unmodified checker.

```sh
python -X utf8 -m validation.holiday26.assisted --check
python -X utf8 -m unittest validation.holiday26.assisted_test
```

These two optional [regional GTFS](https://www.trafiklab.se/api/gtfs-datasets/gtfs-regional/) sources come from the same publisher as the national data and may share errors. They add platform-level detail. Both were checked in full during this review. Neither is fetched automatically. The normal offline run reproduces the national diagnostic and retains the documented regional limitations. Rechecking physical stop codes and access directly requires these exact files.

| Edition | Full regional ZIP | SHA-256 |
| --- | --- | --- |
| 9 Dec 2026 | [Blekinge](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) | `a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341` |
| 12 Dec 2026 | [Skåne](https://files.mobilitydatabase.org/mdb-3246/mdb-3246-202612130153/mdb-3246-202612130153.zip) | `7741d11c4dc468d674ceaf70354689678d8190b5ec1b0c84a5b0963433104915` |

```sh
python -X utf8 -m validation.holiday26.assisted --check --ronneby BLEKINGE.zip --regional SKANE.zip
```
