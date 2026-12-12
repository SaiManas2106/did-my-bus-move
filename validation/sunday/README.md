# Two Sundays with a timetable change and two with the same timetable

**One additional change detected, with no false warnings in the separate control.** The app used the order of the stops to distinguish two opposite-direction buses at Listerby E22. Open **Historical accuracy → Sunday** and search for **U14** to inspect both records and recheck the archived stops.

| Sunday service dates in 2026 | Checks | Original journeys | Earlier matcher | Revised matcher |
| --- | ---: | ---: | --- | --- |
| 12 July → 15 November | 26 changes | 13 | 25 detected, one held | 26 detected |
| 15 → 22 November | 28 retained | 14 | 28 correctly quiet | 28 correctly quiet |

The [printed evidence](SOURCES.md) and [results](result.json) include both directions. Each journey contributes two checks. For the 06:41 at Listerby, trip `22582150000903` reaches Bergåsa at 07:00. Trip `22582150000900` has already served Bergåsa at 06:23. The later timetable has no direct 06:41. Nearby departures are options, with no proof that one replaces the original trip.

[English example](../../examples/Sunday-en.png) · [Swedish phone example](../../examples/Sunday-sv.png)

## What is new

The [plan](PLAN.md) was fixed at `3cb48f6`. The two matching policies were locked in `a33bc9d` before scoring. The independently read [changes](change.json) and [controls](control.json) were committed at `713c60f` before inspecting the Sunday journeys. The comparison receives only the old departure, operator, line, stop pair and two service dates. The printed outcomes are joined afterwards.

All three editions and Sunday service dates are new to this test. The operator publications, towns and line were already familiar. **16 of the 26 July requests**, including U14, repeat a Saturday boarding minute on the same ordered pair. None of the 28 November requests repeats a July Saturday request. Only one selected Sunday case exercises the new direction rule. These are small, related checks. They do not measure other routes, actual bus operation, passenger demand or advance notice.

## Reproduce the result

Run `npm run sunday` to verify every case against the frozen result and regenerate the two local comparison reports. To check the national files, place them in `local-notes/national` and run `python -X utf8 -m validation.sunday --check --originals local-notes/national`. This reconstructs the line 150 slices in an isolated folder and checks their hashes.

| Original [Trafiklab GTFS Sverige 2](https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/) file | National SHA-256 | Line 150 sample | Sample SHA-256 |
| --- | --- | --- | --- |
| [10 Jul](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/07/sweden-20260710.zip) | `f6655774862af9ddc91db05905a5084e13d9509938b780361e09366474bffade` | [blekinge-20260710.zip](fixtures/blekinge-20260710.zip) | `c0ad1f21dc84528db7d3c347cee639a57542f4c553e1d55528e4e11034266888` |
| [10 Nov](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261110.zip) | `85622d1e58f81b366e6c4efb3924b84dec1b2d9d4fd681022d63e16ed580c7b1` | [blekinge-20261110.zip](fixtures/blekinge-20261110.zip) | `3980c0992771b2ae5829a7b98781350040bae39ff8bff77503fceaa0fa15a8c5` |
| [18 Nov](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/11/sweden-20261118.zip) | `414255eac2bf8760272276ff07268a132938e4dd4e488625317da8f4a411979a` | [blekinge-20261118.zip](fixtures/blekinge-20261118.zip) | `a562362ec3e57467156228a2c4139448ba43363a432181149d63def4e1cb669a` |
