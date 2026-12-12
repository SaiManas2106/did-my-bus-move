# Station names in the Karlshamn comparison

**Finding after the first replay.** The three printed names below have strong, route-specific matches in these two Blekingetrafiken files. Keep the [first evaluation](PLAN.md) and its [PDF labels](labels.json) frozen. Any replay after adding these names is a **retest**. This evidence concerns stop identity only. It cannot establish a direct ride, a particular platform or a retained boarding.

## Evidence independent of clocks

The comparison used the 15 July and 9 December 2026 agency extracts and the [July](fixtures/blekinge-20260715.zip) and [December](fixtures/blekinge-20261209.zip) fixtures. The selection covered agency 258 (Blekingetrafiken), bus type 700, public lines 1, 2 and 600, with Friday service and calendar exceptions on 17 July and 11 December. The checks compared trip IDs, public lines and stop IDs in numeric stop sequence order **within each edition**, then the names and coordinates of the stops used. All 775 July and 782 December active trip records agreed between the agency files and their respective fixtures. No departure or arrival times informed the identity checks.

| Printed name | GTFS ID | July name | December name | Latitude, longitude in both |
| --- | --- | --- | --- | --- |
| Karlshamns resecentrum | `740000073` | Karlshamn station | Karlshamn Resecentrum | 56.176512, 14.868018 |
| Ronneby resecentrum | `740000069` | Ronneby station | Ronneby Resecentrum | 56.206976, 15.282938 |
| Kungsplan | `740020510` | Karlskrona Kungsplan | Karlskrona Kungsplan | 56.165202, 15.586841 |

For each row, searching all three names case-insensitively in the full agency stop list returned one ID in each edition. The same coordinates corroborate the renames. The [operator's station guide](https://www.blekingetrafiken.se/reseinformation/stationer/) uses both *Karlshamn resecentrum* and *Karlshamns resecentrum*, describes local and regional buses at Ronneby resecentrum, and identifies Kungsplan as the Karlskrona stop for line 600. The [operator map](https://www.blekingetrafiken.se/contentassets/f71e91be52e34dd2a1565683b9b887cd/karlskrona-centralstation_stationskarta_2026.pdf) distinguishes Kungsplan from the rail station. Keep Karlskrona Centralstation (`740000230`) separate. The guide also places Mörrum Stationsvägen about 500 metres north of the railway station.

## Ordered calls on the selected lines

The [printed grids](NOTES.md#independent-check-of-the-printed-columns) show selected timepoints. The feeds include additional stops. Each sequence below appears on a single active record containing both endpoints. Arrows mark consecutive calls and an ellipsis allows intervening calls. For reverse trips on city lines, read the sequence backwards.

| Ordered pair | July records | December records |
| --- | ---: | ---: |
| 1 · Svängsta centrum → Karlshamn | 33 | 37 |
| 1 · Karlshamn → Svängsta centrum | 6 | 10 |
| 2 · Mörrum Stationsvägen → Karlshamn | 33 | 5 |
| 2 · Karlshamn → Mörrum Stationsvägen | 5 | 4 |
| 600 · Ronneby → Karlskrona Kungsplan | 22 | 18 |

These counts describe records with both stops in order. A journey split across records contributes none. The counts measure neither service frequency nor boarding eligibility.

**Line 1.** Svängsta centrum `740000197` … Asarum Storgatan `740000583` … Sjukhuset `740010755` → Baldersvägen `740032452` → Gustavsborg `740032451` → Erik Dahlbergsvägen `740032590` → Karlshamn `740000073`. Both directions support this sequence in both editions.

**Line 2.** Toward Karlshamn the sequence starts Mörrum Stationsvägen `740011108` → Mörrum kyrka (December *Mörrums kyrka*) `740011106`. In the opposite direction the church precedes Mörrum Bygatan `740017979` → Mörrum Kungsvägen `740011107` → Mörrum Stationsvägen. On all five December records toward Karlshamn the church also occurs **before** Stationsvägen. Check the church inside the segment between unique endpoints.

The station approach differs by edition. In July the final two calls are Erik Dahlbergsvägen `740032590` → Karlshamn `740000073`. In December they follow the longer stretch City Gross `740032450` → Nya Stan `740032449` → Karlshamn centrum väst `740040991` → Campus Östra Piren `740032587` → Väggaskolan `740032547` → Österslättskolan `740032558` → Centrum öst `740040918` → Karlshamn `740000073`. Both editions also contain express records in each direction connecting the church and the respective station approach via Lindegårdsvägen `740032510` → Jössarinken `740032509` → Viadukten E22 `740032508` → Sjukhuset `740010755` → Baldersvägen `740032452` → Gustavsborg `740032451`.

**Line 600.** Scope the printed pair to eastbound service. Ronneby `740000069` → Gamla Hulta `740032277` → Listerby E22 `740024393` → Nättraby E22 `740023351` → Silleboda `740032087` → Karlskrona Mariedal Motellet `740024915` → Bergåsa station `740001537` → Karlskrona Kungsplan `740020510`. The festival grid shows only the two E22 stops between the endpoints. Its single sampled boarding cannot support a broader conclusion about the line.

## Recommended limits

Require the exact operator, line, allowed name variants, stable endpoint IDs and at least one ordered record in the requested direction in **each** edition. Require the printed and accepted GTFS spellings present on the line to resolve only to their expected ID. In December *Ronneby resecentrum* is already a literal match ignoring case. Treat a literal match to a different ID as a conflict. Withhold a decision on missing or contradictory evidence.

Keep the city and endpoint restrictions because public numbers 1 and 2 also occur elsewhere. Do not generalize by stripping place names or replacing *station* with *resecentrum*. The original departure, access permissions and any explicit in-seat link still need independent verification.
