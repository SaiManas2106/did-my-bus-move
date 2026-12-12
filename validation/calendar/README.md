# When a bus at 25:05 needs three different answers

Line 150 from Kallinge torg to Karlskrona centrum has a **25:05** boarding in both the 3 and 10 December 2026 files for the service dates below. That time is **01:05 on the following calendar day**. The app preserves the original service weekday and shows the passenger's boarding date separately.

In **Compare schedules**, select **Holiday service**. Choose each 25:05 example, then expand **Direct records at 25:05** to see the trip IDs.

| Service date | Stockholm boarding date | Matching records in each file | Result |
| --- | --- | ---: | --- |
| 24 Dec 2026 | 25 Dec at 01:05 | 1 | Held. The operator excludes night buses that service day. Check whether the restriction covers this trip. |
| 25 Dec 2026 | 26 Dec at 01:05 | 4 | Held. Four records share the boarding minute and destination. The files cannot identify a unique trip. |
| 31 Dec 2026 | 1 Jan 2027 at 01:05 | 1 | Same scheduled time in both files. The next calendar year does not change the service date. |

All these records show arrival at 25:52. The 24 and 31 December records share ID `107150000057000001`. The 25 December IDs are `100150000079000001`, `101150000079000001`, `102150000079000001` and `107150000079000001`. Counts describe scheduled records. They cannot establish actual vehicle movements or an operator cancellation.

## Dated holiday rules

Blekingetrafiken's [9 December 2026 notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) describes the bus schedules for six dates. These are annotations on an exact service date. The app never copies journeys from a nearby Saturday or Sunday.

| Service date | Operator's bus pattern | Line 1 records | Line 150 records | Line 600 records |
| --- | --- | ---: | ---: | ---: |
| 23 Dec 2026 | Ordinary Wednesday comparison | 408 | 34 | 44 |
| 24 Dec | Saturday without night buses | 254 | 25 | 0 |
| 25 Dec | Sunday with night buses | 192 | 37 | 0 |
| 26 Dec | Sunday | 174 | 21 | 0 |
| 31 Dec | Saturday | 268 | 25 | 0 |
| 1 Jan 2027 | Sunday | 174 | 21 | 0 |
| 6 Jan | Sunday | 174 | 21 | 0 |

Counts agree across the two [December editions](../releases/README.md). Each count covers all trips of the operator with the given line number, including different towns on line 1. On 23 December, line 600 lists Ronneby Resecentrum to Karlskrona Kungsplan at 05:28–05:59. Both editions lack line 600 service on 24 December. Line 1 from Lyckeby Slottsbacken to Saltö has no 05:16 trip on the 23rd and a 05:16–05:48 trip on the 25th. These four observations agree with the [dated planner checks](../README.md#checking-the-risk-of-extrapolating-beyond-the-pilot).

The 24 December notice does not define the individual overnight services it covers. An ordinary daytime bus may continue past midnight. The app holds departures at or after 24:00 on this service date and removes questionable alternatives. For example, the confirmed 22:15 from Karlskrona centrum to Kallinge torg remains visible with the earlier 21:15, while the nearby 24:15 is withheld. If no reliable alternatives remain for a change, the app holds the warning.

## The school-day exception

In **Compare schedules**, open the **School** comparison and select the 07:24 example. The [line 250 PDF, page 1](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_250_260810_270613_Tillganglig.pdf#page=1) limits this trip to school days. The [Ronneby municipal calendar](https://www.ronneby.se/forskola--skola/grundskola-och-anpassad-grundskola/lasarstider--ledighet/lasarstider-grundskola.html) lists 27 November 2026 as a teacher training day. The [19 and 25 November files](../ronneby/README.md) each list one direct trip, ID `100250000003000001`, for the corresponding Friday on 20 and 27 November.

The checker holds the specific 07:24 Bräkne-Hoby station (`740000368`) to Ronneby Resecentrum (`740000069`) case when either service date is 27 November. It also checks nearby alternatives against the same restriction. This does not establish how the operator classifies that day. The municipal calendar cannot change other lines, directions, stops or dates. The original November investigation remains outside the historical scores.

## Clock changes, missing evidence and limitations

The [calendar resolver](../../engine/gtfs.py) evaluates weekly service dates and applies explicit additions and removals. The [local time conversion](../../src/serviceCalendar.ts) uses the [GTFS convention](https://gtfs.org/documentation/schedule/reference/#field-types) of elapsed seconds from local noon minus twelve hours. It uses Europe/Stockholm for Blekingetrafiken independently of the browser's timezone. It retains seconds and handles service times up to 99:59:59. A missing, repeated or shifted local clock reading around a daylight-saving transition withholds the result. A previous service date can remain eligible after midnight only when the selected report and latest check both cover it.

This review covers one school-day conflict and the six named holiday dates. It does not infer a holiday calendar for other years. An archived listing cannot confirm operation, and an unavailable departure cannot establish a cancellation. Saved journeys remain subject to the [monitor's scope and freshness checks](../../MONITOR.md).

## Reproduce

Run `npm run calendar` offline to rebuild `school.json` and `holiday.json` in the generated comparison directory. The [Python replay](__main__.py) verifies four source ZIP checksums, feed versions, exact dates, counts, stop order and permissions. The [app checks](check.mjs) exercise 19 dated queries and verify that held examples cannot be saved. Run `node --experimental-strip-types --test tests/calendar.test.mjs` for invalid dates, DST, overnight and saved-journey cases. The [browser checks](../../tests/calendar.spec.mjs) cover English, Swedish, linked service dates, keyboard navigation and automated accessibility scans.
