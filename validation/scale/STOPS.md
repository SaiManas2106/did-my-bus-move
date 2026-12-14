# Stop identity after the larger test

The [first predictions](predictions.json) and [original scores](result.json) stay fixed. In 1,186 questions at least one endpoint could not be identified. Six verified station names let us resubmit **1,104 questions** to the unchanged boarding checker. Translation alone cannot establish that the bus calls, that a minute changed or that a passenger should act.

## Which stations match?

The [operator's city](URBAN_READINGS.md) and [regional](REGIONAL_READINGS.md) readings give the printed labels. Each canonical name below resolves to exactly one national stop ID and the same coordinates in both [dated extracts](PLAN.md). The [regional edition dated 9 December](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) provides an additional check of station groups and platforms. We checked 851 occurrences across the two days of each affected line. Each national trip ID had the same line, active date and one platform in the expected regional group. Several occurrences can refer to the same vehicle or station. The feeds can share errors.

| Printed label | National name | National ID | Latitude, longitude | Regional parent | Lines |
| --- | --- | --- | --- | --- | --- |
| Amiralen | Karlskrona Amiralen | 740031800 | 56.197291, 15.644462 | 9021010001041000 | 1, 2 |
| Kungsplan | Karlskrona Kungsplan | 740020510 | 56.165202, 15.586841 | 9021010001001000 | 1 |
| Sturkövägen | Sturkövägen vägskäl E22 | 740022583 | 56.184353, 15.719820 | 9021010001139000 | 2 |
| Motellet | Karlskrona Mariedal Motellet | 740024915 | 56.196749, 15.611360 | 9021010001022000 | 150 |
| Tingsryd terminal | Tingsryd busstation | 740000385 | 56.523997, 14.975528 | 9021010063400000 | 370 |
| Karlshamns resecentrum | Karlshamn Resecentrum | 740000073 | 56.176512, 14.868018 | 9021010093001000 | 5, 370 |

The regional station names reproduce the first five printed labels. In Karlshamn the regional and national spellings match each other. Their station coordinates differ by roughly 84 metres. The trip and stop checks put line 5 at bay C and 370 at bay E. This is a station-level correspondence only. Matching coordinates or proximity alone would also be unsafe at Sturkövägen, where a different stop group lies about 75 metres away.

## Evidence required before translation

[The lookup](../../src/scaleStops.ts) is limited to the exact Blekingetrafiken lines, directed pairs and service days in this study. Its caller verifies the source files against checksums before forming full line reports. A report's own metadata is insufficient to authenticate an upload. Each day must have the complete number of trips on that line across all towns. A different agency, date pair, edition, duplicate trip, missing stop ID, conflicting name or changed sequence prevents translation. Row order is irrelevant.

The lookup first checks the order of the listed landmarks on **every trip touching an alias**, including the immediate neighbours or a terminal boundary. It verifies all branch counts in both directions. For example, on line 1 Amiralen is between Lyckeby Slottsbacken and Järavägen, while on line 2 it is between Stationsvägen Slottsbacken and Annebo. Line 1 also has three short workings per day with a different call after Kungsplan. On line 150 the adjacent stops at Motellet are Skönstavik and Sunnadal. Neither departure times nor expected answers select the station.

Both days must offer an ordered, permitted daytime journey with exact timed calls on the selected pair. Only one eligible original departure can match the question. Equal-minute after-midnight calls on line 2 contribute to route shape but cannot supply daytime evidence. The lookup returns only the query with canonical names. Another full boarding check is required for every such query.

| Service | Dates | Questions translated |
| --- | --- | ---: |
| Karlskrona 1 | 18 and 25 December | 709 |
| Karlskrona 2 | 19 and 26 December | 208 |
| Karlshamn 5 | 19 December and 2 January | 1 |
| 370 | 18 and 25 December | 16 |
| 150 | 18 and 25 December | 170 |

**82 questions still lack evidence on one of the selected days.** On line 8 the earlier extract includes only two trips, neither serving Sjukhuset huvudentrén. The later one has 28 trips serving that stop. All 70 hospital questions remain unresolved. The six weekday Ronneby line 4 loops call at Påtorp and return to the same station. No journey in the Christmas Day comparison calls at Påtorp. Other towns' line 4 services cannot supply the missing evidence. Neither group is repaired by changing the spelling.

## Reproduce the checks

Run the following command at the repository root. The tests reconstruct the reports from both locked extracts, check the exact national station records and challenge each rule with altered labels, identity, order, access, times and missing calls.

```sh
node --experimental-strip-types --test tests/scaleStops.test.mjs
```

For the additional offline platform check, download the linked regional ZIP and set `SCALE_BLEKINGE_ZIP` to its path before running the same command. The test verifies its SHA-256 digest before reading any trip. No regional data are needed at runtime. This follow-up reuses the failures that motivated the lookup. It supplies no accuracy estimate for another route or day.
