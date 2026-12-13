# Christmas Eve and the three Monday gaps

**Ten additional Christmas Eve questions have evidence for a warning. Three Monday questions remain unanswered.** This is a follow-up to the [first run](result.json). The original results and [two printed readings](READINGS.md) stay unchanged. These observations concern published schedules, without evidence of actual vehicle operation.

## Christmas Eve in Sölvesborg

The [operator’s 9 December notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Saturday service without night buses for 24 December 2026. The comparison uses actual service records for Thursdays 17 and 24 December. Each question below has one verified original boarding, no holiday trip at that minute and no eligible direct departure within two hours either side.

| Cases | From → to | 17 December boarding | 24 December daytime range |
| --- | --- | --- | --- |
| H066–067 | Valjeviken → Nexövägen | 05:32, 06:37 | 08:38–21:12 |
| H086–087 | Hjortakrokskolan → Furulundsgymnasiet | 16:46, 17:46 | 10:00–13:00 |
| H091–092 | Furulundsgymnasiet → Norra Kämpaslätten | 16:50, 17:50 | 10:04–13:04 |
| H096–097 | Norra Kämpaslätten → Furulundsgymnasiet | 18:10, 19:10 | 11:30–14:30 |
| H101–102 | Furulundsgymnasiet → Hjortakrokskolan | 18:23, 19:23 | 11:43–14:43 |

Six cases previously lacked a nearby option. The other four first required a [stop identity check](STOPS.md) distinguishing Norra Kämpaslätten Sölvesborg from Södra Kämpaslätten. The evidence lists **every** direct holiday departure in the requested direction. It leaves the nearby options and replacement trip ID empty.

The [holiday check](../../src/distantBoarding.ts) retains all towns sharing each public number. It verifies the regional counts and checks every trip touching a local stop by ID or name against the complete Sölvesborg schedule. The [line 1 loop](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_1_260810_270613.pdf) contributes 17 of 408 trips and seven of 254 respectively. [Line 3](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_3_260810_270613.pdf) accounts for ten of 132 and eight of 67. Its [return direction](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_3_260810_270613.pdf#page=3) has a different stop sequence and calls at Hästtorget twice. The 10 December line 3 grid postdates both files, so only matching published calls support the retest.

## Why the Monday questions remain open

The [line 2 grid on page 2](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf#page=2) includes Monday departures from Hanöhus at 21:07 and 21:17. [Page 5](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf#page=5) also shows a Monday departure at 17:43 from Mjällby centrum ending at Hanöhus.

**None of these three departure times appears at the corresponding stop in either extract, even before applying service dates.** Both the [25 November](fixtures/blekinge-20261125.zip) and [9 December](fixtures/blekinge-20261209.zip) extracts enable 31 line 2 trips serving Hanöhus on each Monday, 7 and 14 December. There is no archived boarding to anchor these three questions. The reason for the source discrepancy remains unknown.

The [Monday check](../../src/mondayEvidence.ts) shows direct records within two hours on each date for inspection only.

| Cases | Direction | Other scheduled trips on both dates |
| --- | --- | --- |
| H031–032 | Hanöhus → Mjällby centrum | 19:41 → 19:52 |
| H045 | Mjällby centrum → Hanöhus | 16:20 → 16:29, 17:20 → 17:29, 18:20 → 18:29, 19:20 → 19:29 |

The 21:29 Hanöhus call goes the other way. The 17:50 Mjällby centrum departure skips Hanöhus. A dated operator itinerary or corrected feed is needed to reconcile the printed times.

Run `node --experimental-strip-types --test tests/holdoutGaps.test.mjs tests/distantBoarding.test.mjs` to verify these checks and the separate Christmas Day comparison offline.
