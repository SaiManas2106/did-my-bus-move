# Why 89 boarding questions stayed open

**50 changed and 39 retained minutes went unanswered.** The [first run](result.json) recorded 50 missing answers and 39 holds.

| First obstacle | Questions | Changed | Retained |
| --- | ---: | ---: | ---: |
| Unresolved name | 47 | 11 | 36 |
| Original minute unavailable | 3 | 0 | 3 |
| Partial trip or competing direction | 33 | 33 | 0 |
| No direct option within two hours | 6 | 6 | 0 |

The [25 November](fixtures/blekinge-20261125.zip) and [9 December](fixtures/blekinge-20261209.zip) extracts confirm all 224 warnings. Each had one eligible original boarding, none at the same later minute and a direct option within two hours. All 75 quiet decisions retained the exact minute. This [timetable check](READINGS.md) leaves the scores unchanged.

## Three names worth checking first

These candidate IDs agree across both extracts and yield one direct trip per original minute. Verify unique stop IDs and ordered calls in both directions. Line 2 covers **five route IDs and 306 trips on 7 December** across Sölvesborg, Karlshamn, Ronneby and Karlskrona.

| Questions | Printed name → archive candidate | Evidence and possible confusion |
| --- | --- | --- |
| H001–015, H050–065 | [Nogersunds hamn](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf) → Nogersund hamn `740001257` | Check Rökerivägen and Bygdegården towards Hanöhus. Two late trips double back here. The first departure moves from 05:23 to 05:15. |
| H088–097 | [Norra Kämpaslätten](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_3_260810_270613.pdf) → Norra Kämpaslätten Sölvesborg `740078425` | Södra Kämpaslätten `740078426` is a separate adjacent stop. The 10 December grid postdates both extracts. |
| H355–360 | [Ljungaviken](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_433_260810_270613.pdf) → Sölvesborg Ljungaviken `740059489` | Between Siretorp and Sölve. Mjällby Ljunga vsk `740026078` is elsewhere on the same line. |

## Other obstacles

**Three Monday departures.** H031–032 from [Hanöhus at 21:07 and 21:17](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf#page=2) and H045 from [Mjällby centrum at 17:43](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf#page=5) have Monday headings. Neither 7 nor 14 December has the corresponding direct trip. Check a dated operator itinerary before interpreting this discrepancy.

**Karlshamn line 2.** For H306–337 the [printed journey](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613.pdf#page=5) from Asarum kyrka to Mörrum Stationsvägen spans two records. All 32 weekday and 16 holiday arrivals at Mörrums kyrka coincide with one onward departure. It reaches Stationsvägen four or five minutes later, then revisits the church. Neither extract contains an [explicit stay-aboard link](../../engine/THROUGH.md). Require that evidence or dated operator confirmation.

H226 has two boardings at City Gross at 07:35. One reaches Sjukhuset Länsmansvägen at 07:41. The other passed a different stop, Sjukhuset, at 07:32 en route to Karlshamn Resecentrum. Verify both complete directions before dismissing the competing record.

**Christmas Eve.** For H066–067 the first [line 1](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_1_260810_270613.pdf) trip from Valjeviken is 08:38. For H086–087 and H101–102 the final line 3 departures on the selected pairs are 13:00 and 14:43 respectively. Four name cases, H091–092 and H096–097, also exceed the two-hour window. Verify complete [holiday service](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) in both directions before reporting these gaps. A distant departure cannot establish a replacement bus.
