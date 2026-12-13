# Christmas departures outside the two-hour window

**On the 18 → 25 December 2026 comparison, 18 additional questions have enough evidence to warn that a boarding minute is absent.** Fourteen are on line 500 and four are on 630. Each has a confirmed original boarding, a complete published holiday pattern and direct travel later in the day. All nearby suggestion fields and the replacement trip ID stay empty. The dated departures are evidence of service on the corridor. The checker makes no claim that any of these buses replaces the original.

This is a retest developed after inspecting the [original results](result.json). The [predictions](first.json) and [original scores](README.md) remain frozen. These improvements do not establish how the rule will perform on another holiday, another feed or live vehicles.

## What changes for a rider

| Line and direction | Original boarding times on Friday 18 December | First printed boarding on Friday 25 December |
| --- | --- | --- |
| 500 · Bergkvara busstation → Fågelmara | 06:37, 08:42, 09:42, 12:42 | 14:47 |
| 500 · Fågelmara → Jämjö centrum | 06:52, 08:57, 09:57, 12:57 | 15:02 |
| 500 · Jämjö centrum → Fågelmara | 06:22, 07:22, 08:22 | 11:22 |
| 500 · Fågelmara → Bergkvara busstation | 06:29, 07:31, 08:31 | 11:31 |
| 630 · Jämshög → Pukaviks rondell | 05:24, 06:42, 07:09 | 09:39 |
| 630 · Pukaviks rondell → Jämshög | 06:20 | 09:02 |

For example, the earliest daytime service from Bergkvara towards Fågelmara moves from 06:37 to 14:47. The eight-hour gap makes a nearby suggestion inappropriate. The evidence includes all three verified daytime trips in that direction at 14:47, 16:47 and 20:47. The existing nearby rule still applies at Pukaviks rondell for the 07:03 boarding because 09:02 is 119 minutes later.

## How to verify the timetable

The [operator’s 9 December Christmas notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service **with night buses** for Christmas Day. The checker uses actual Friday records from both dates. The printed Sunday sections supply a separate check on the daytime schedule.

- The [line 500 grid](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_500_260810_270613.pdf) dated 12 August 2026 has weekday departures on pages 1–2 and 5–6 and Sunday departures on [page 4](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_500_260810_270613.pdf#page=4) and [page 8](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_500_260810_270613.pdf#page=8). Exclude feeder line 121. The [accessible text](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_500_260810_270613_Tillganglig.pdf) lists individual clocks. Each of the 20 Friday and six Christmas trips serves all three tested stops. The comparison retains the pickup-only and drop-off-only restrictions outside them.
- The [line 630 grid](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf) dated 3 November 2026 has weekday service on pages 1 and 3 and Sunday service on [page 2](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=2) and [page 5](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=5). The [night-service note on page 4](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=4) and [accessible text](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613_Tillganglig.pdf) include the 02:02 from City Gross the night after Christmas. It appears at 26:02 on the 25 December service day. This trip is required to verify completeness and is excluded from daytime suggestions. The comparison covers 12 regular trips and 15 Christmas trips, including that night run.
- Page 3 shows both the 05:56 and 05:58 from City Gross without a date distinction. Both archives enable the 05:56 trip, reaching Pukaviks rondell at 06:20, for 18 December. The 05:58 trip serving that stop at 06:22 is active on 11 December and absent on 18 December. **The 06:22 question remains unresolved** because the original boarding cannot be confirmed on the requested date. The new warning requires positive evidence at the exact original minute.

The operator reuses PDF links. Verify the update dates and the four SHA-256 values in the [locked readings](printed.json) before comparing pages. Earlier editions can have different pagination and times.

## Why a missing row cannot prove a change

The [rule](../../src/distantBoarding.ts) is limited to these two line calendars in the [3 December](fixtures/blekinge-20261203.zip) and [10 December](fixtures/blekinge-20261210.zip) archive editions. The files have no feed-wide start or end bounds. Each active trip is backed by a dated service addition in `calendar_dates.txt`. The [tests](../../tests/distantBoarding.test.mjs) independently enumerate those additions and compare them to the complete set of dated records produced by the engine. The [source rebuild](rebuild.py) checks the nationwide file digests.

1. Require an unfiltered archive report for the exact date pair, both edition dates, a single operator and a valid holiday exception. Refuse missing evidence, coverage conflicts, continuations and uncertain calls. The archive label alone cannot establish provenance.
2. Check both directions of the requested line on each date against terminal departures, complete stop sequences, elapsed minutes at each call and pickup and drop-off permissions. The reference patterns combine the operator’s published columns with intermediate stops from the two source extracts. A duplicate cannot stand in for an omitted departure. Changing an unrelated call or losing the opposite direction also invalidates the line evidence.
3. Require matching names and stable stop identifiers, one eligible direct trip at the exact old minute and none at that minute in the holiday file. Whole-trip matching can remain ambiguous when all individual calls are independently certain. Review references must resolve within the same case. No assignment between the two files is used.
4. Defer to the ordinary check for any direct option within 120 minutes, including the boundary. Otherwise return all distinct verified daytime departures on the same ordered pair, sorted by time. Times outside 05:00–22:59 stay out of this list. No trip identifier, question ID, file hash or precomputed decision selects an answer.

Run `node --experimental-strip-types --test tests/distantBoarding.test.mjs` from the repository root. This works offline using the two bundled archive extracts. It covers both directions, a stop pair outside the original study, reordered records, changed trip identifiers, duplicate and incomplete reports, service restrictions, the night run and the unresolved 06:22 printed exception.
