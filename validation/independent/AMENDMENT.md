# Weekend service date amendment before prediction

The [original plan](PLAN.md) paired Saturday 12 December with Sunday 20 December. The [comparison engine](../../engine/report.py) and [report reader](../../src/report.ts) both require matching days of the week. The initial attempt stopped at date validation before the boarding checker ran. No predictions or scores were available.

Use **Saturday 26 December 2026** as the second date for the 94 Ronneby questions. The operator’s [9 December notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on that Saturday. Apply the same Sunday grid pages 4 and 8 already recorded in the [locked readings](printed.json) at `0ff40f4`. Unlike Christmas Day, the 26 December rule states Sunday service without a separate night-bus qualification. The study considers daytime departures only.

Only the target service date changes. Keep the 12 December origin, both archive editions, original printed eligibility, stop pairs, labels, criteria and checker unchanged. Use actual Saturday 26 December records in the national archive. This is a weekend holiday comparison. It cannot establish how an ordinary Sunday operates. The first proposed cross-weekday comparison remains unsupported.
