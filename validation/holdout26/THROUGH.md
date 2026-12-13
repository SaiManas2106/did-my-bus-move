# Karlshamn line 2 · Two directions and a return loop

**One of the 33 partial cases can be decided.** H226 has two boardings at the same time that serve different destinations. H306–H337 still need evidence that passengers may stay aboard. The [first run](result.json) keeps all 33 holds. This investigation followed scoring and reuses the same schedules. It measures published service only.

## H226 · Two stops with similar names

On Wednesday 16 December 2026 two records leave City Gross at 07:35. The [operator timetable, page 5](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613.pdf#page=5) and the [national file from 25 November](fixtures/blekinge-20261125.zip) support the boarding towards Sjukhuset Länsmansvägen. The regional file provides additional direction and platform evidence.

| Evidence | Towards Mörrums kyrka | Towards Karlshamn Resecentrum |
| --- | --- | --- |
| National trip | 100032000010000002 | 100032000705000002 |
| Regional trip | 100032000010000002 | 100032000705000001 |
| Regional `direction_id` | 0 | 1 |
| City Gross platform, regional | 9022010003007002 | 9022010003007001 |
| City Gross departure | 07:35:00 | 07:35:00 |
| Sjukhuset Länsmansvägen · 740032538 | 07:41:00 | No call |
| Sjukhuset · 740010755 | 07:41:19 | 07:32:04 |

The hospital seconds in this table come from the regional source. The national records give 07:41 and 07:32 at Sjukhuset. The two files use different stop identifiers and sometimes different names, including Centrum väst and Karlshamn centrum väst. Trip IDs can also differ between sources. A shared text fragment in two hospital names cannot decide which stop a bus serves.

The first bus leaves Karlshamn Resecentrum and passes Centrum öst, Österslättskolan, Väggaskolan, Campus Östra Piren, Karlshamn centrum väst and Nya Stan before City Gross. The other bus serves all eight stops in reverse order starting at City Gross. It terminates at Karlshamn Resecentrum at 07:44. The checker verifies both complete paths, including the E22 branch and station terminal, regular access, exact calls, a unique old boarding towards the requested stop and the absence of a simultaneous onward departure at the station.

The [9 December national file](fixtures/blekinge-20261209.zip) applies the [Sunday service specified for 6 January 2027](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) on the actual Wednesday. The checker requires the dated corridor to have 112 old trips, including 32 complete outward journeys via Asarum and three returns via the E22, and 33 later trips. All 16 later outward journeys and 17 returns must follow the verified stop orders and hourly patterns. The last return continues to the station. A review issue on those records, an explicit through link touching them, incomplete service or a missing option on either side prevents the direction exception.

The [direction check](../../src/throughReview.ts) is limited to this operator, line, ordered endpoints and the two travel dates. It does not read a case number, printed answer, expected boarding minute or report hash. The [ordinary boarding scan](../../src/boarding.ts) finds no 07:35 towards Sjukhuset Länsmansvägen on 6 January. It finds **07:09 and 08:09**. These are separate options. No bus was identified as a replacement.

## H306–H337 · Two records meet at Mörrums kyrka

For the first question, H306, the incoming record `100032000002000002` leaves Asarum kyrka at 06:17 and ends at Mörrums kyrka at 06:28. A separate record `100032000007000003` begins there at 06:28. It reaches Mörrum Stationsvägen at 06:33, visits the church again at 06:34 and returns to Asarum kyrka at 06:44.

| Dated service | Unique time coincidences at the church | Stationsvägen four minutes later | Stationsvägen five minutes later |
| --- | ---: | ---: | ---: |
| 16 December 2026 | 32 | 7 | 25 |
| 6 January 2027 | 16 | 0 | 16 |

All 48 have the same regional platform `9022010003064002` at the boundary. The return visits platform `9022010003064001`. Trip numbers differ across each boundary and direction changes from 0 to 1. The seven evening visits four minutes after the boundary share the displayed minute of the return to the church. Only the stop order distinguishes those two calls. The 16 holiday observations provide context for the 32 weekday questions.

The added detail requires a single incoming and outgoing record at the same time and the complete named stop sequences. It records both trip IDs and the times of the boundary, destination, church revisit and return to the origin. It supplies **no permission to stay aboard, warning or suggested connection**. A competing boundary or an explicit link on either record disables this diagnostic. Only the separate [verified through-link checks](../../engine/THROUGH.md) may establish a through ride. A dated operator clarification would also merit separate review.

## Sources and reproduction

The two [original national ZIPs](rebuild.py) contain 129,985 type 2 transfer rows on 25 November and 136,603 on 9 December. The [regional SE-bt archive from Mobility Database](https://files.mobilitydatabase.org/mdb-3245/mdb-3245-202612100118/mdb-3245-202612100118.zip) carries the 9 December 2026 edition. Its SHA-256 is `a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341`. It has 189 type 1 transfer rows. None of these three archives has a `block_id` column or an explicit type 4 stay-aboard declaration. Even a shared vehicle block would not establish permission. Both data products come from Samtrafiken and may share underlying errors.

Run `node --experimental-strip-types --test tests/holdoutThrough.test.mjs` from the repository root. The [tests](../../tests/holdoutThrough.test.mjs) rebuild the full public line number on both travel dates from the committed extracts. They check all 235 January questions and exercise altered paths, access, times, dates, links and row order.

To cross-check the regional evidence, set `HOLDOUT26_REGIONAL_ZIP` to an existing local copy of the regional file and run the same command. The additional test verifies the digest before opening the ZIP, selects route ID `9011010003200000` using the actual dated calendars and compares directions, platforms, trip numbers and all 48 sets of displayed minutes. The test makes no network requests. The browser uses only the national comparison.
