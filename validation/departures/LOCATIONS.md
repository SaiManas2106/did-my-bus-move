# Four stop names in the follow-up

[The resolver](locations.mjs) translates names on three archived lines after the first evaluation. It returns a query or declines to translate. It cannot issue a warning, confirm a trip or change a stored prediction. Every translated query still needs the ordinary boarding and conflict checks.

## Physical stops

The [12 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261212.zip) and [14 December](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261214.zip) national extracts each contain one matching record for each national name and identifier below. The coordinates agree across editions.

| Published label | National stop | National ID | Latitude, longitude | Regional parent |
| --- | --- | --- | --- | --- |
| Sturkövägen | Sturkövägen vägskäl E22 | 740022583 | 56.184353, 15.719820 | 9021010001139000 |
| Amiralen | Karlskrona Amiralen | 740031800 | 56.197291, 15.644462 | 9021010001041000 |
| Uranvägen | Uranvägen Torskors | 740031859 | 56.214581, 15.638894 | 9021010001101000 |
| Holmsjö | Holmsjö station | 740000771 | 56.421736, 15.542441 | 9021010001350000 |

Earlier work identified [Sturkövägen and Amiralen](../scale/STOPS.md) on line 2, [Uranvägen](../discrepancies/__main__.py) on line 4 and [Holmsjö station](../north/STOPS.md) on line 172. Each route and service date here requires its own sequence check. The separate stop **Torskors** is 740011646 and comes immediately beside Uranvägen Torskors on these journeys. The Holmsjö station group in the regional archive has slightly different coordinates. The resolver never chooses a stop by distance.

An additional check against the [9 December regional release](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) verified **480 stop occurrences** by active date, trip ID, line, order, platform and unique station group. There were 332 on line 2, 144 on line 4 and four on 175. For 17 trips starting at Varvet, the regional data list consecutive Karlskrona centrum arrival and departure bays D and A. The national call contains both an arrival and a departure time. The cross-check aligns the departure before examining subsequent platforms. These counts describe stop occurrences, including several on the same journey. Both feeds can share errors.

## When a query can be translated

- **2, 17 and 31 December.** Check all 306 and 145 trips across the region. Regular Jämjö–Karlskrona trips have 45 and 29 starts towards the centre and 47 and 30 back. The weekday Varvet branches have six trips towards Varvet and nine back. They skip several intermediate stops and differ from one another. Only the return branch calls at Karlskrona centrum. The allowed pairs are Jämjö Parkvägen ↔ Sturkövägen, Sturkövägen ↔ Amiralen and Amiralen ↔ Karlskrona centrum.
- **4, 18 December and 1 January.** Check all 116 and 33 trips, including seven separate Karlskrona sequences with short turns and the Varvet branches. Rödebyholm ↔ Uranvägen and Uranvägen ↔ Bergåsa station have directed service on both days. No line 4 trip serves Amiralen on 1 January. Its pairs with Rödeby centrum and Karlskrona centrum stay unanswered by this lookup. At 07:30 from Uranvägen towards Bergåsa station and 16:44 in the reverse direction, two earlier records each match the boarding minute. This lookup requires a single original record and leaves both unresolved.
- **175, 16 December and 13 January.** Require Eringsboda, Karlskronavägen, Fundersmåla, Alvarsmåla, Holmsjö station in that exact order and its reverse, once each way on each date. Only the two terminals form the selected printed pair.

For each date the checker requires a complete line, unique trip IDs and matching physical identifiers, names, ordered calls and branch counts. Trips serving a selected endpoint must have regular access and exact whole-minute calls. A qualifying original has to reach the destination strictly later. At least one direct daytime trip with the same ordered pair must also exist on the later date. A boarding minute selects the original trip only after the station and sequence checks. It cannot prove a station identity.

## Reproduce the checks

Run `node --experimental-strip-types --test tests/locations.test.mjs` from the repository root. The [tests](../../tests/locations.test.mjs) authenticate both ZIPs, build whole-line reports directly, and challenge the resolver with altered names, stop order, permissions, timestamps and file metadata. They need no operator answers or first predictions. To repeat the optional platform check, set `DEPARTURES_BLEKINGE_ZIP` to the regional ZIP path before running the same command. Its SHA-256 must be `a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341`.
