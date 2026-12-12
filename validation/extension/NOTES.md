# Karlshamn festival to regular service

[The plan](PLAN.md) fixes two Fridays in 2026. **17 July** falls in the 14–19 July Östersjöfestivalen timetable. **11 December** falls in the regular timetable valid 10 August 2026 through 13 June 2027. We moved the proposed October date before replay because the available regular PDFs for lines 1 and 600 carry November and December revisions. The planned archive editions are 20260715 and 20261209, two days before travel in each case.

The labels were set from operator PDFs alone, without inspecting archive departures or comparison results. [labels.json](labels.json) records the six accessible PDF URLs and SHA-256 digests in July then December order. Each pair of one-based page numbers locates the boarding times in those editions. Some journeys continue onto the following page. Verify hashes before reusing a PDF because the operator can revise the same URL.

## Which journeys count

| Line | Ordered stop pair | Directions | July boardings | Same minute in December | Minute absent |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | Svängsta centrum ↔ Karlshamns resecentrum | Both | 12 | 9 | 3 |
| 2 | Mörrum Stationsvägen ↔ Karlshamns resecentrum | Both | 12 | 4 | 8 |
| 600 | Ronneby resecentrum → Kungsplan | Eastbound only | 1 | 0 | 1 |
| **Total** | | | **25** | **13** | **12** |

Karlshamn city lines 1 and 2 have stable printed town stops in both directions. The numbers also occur in other towns, so check both endpoints. Mörrum Stationsvägen remains printed when the other Mörrum timepoint changes from Bygatan to Mörrums kyrka. The festival 600 sheet shows only one direction. Ronneby resecentrum and Kungsplan appear together in both editions.

- For each direction take the first July boarding at or after 07:00, 09:00, 12:00, 15:00, 17:00 and 20:00 local time. Count a minute once per ordered pair, keeping its earliest threshold. Require ordinary boarding and a later call at the destination in the same column. Include express trips when both stops are served. Skip short turns and festival diversions that miss either stop.
- Read Wednesday–Friday and Friday-specific service in July and weekday plus Friday service in December. Check column notes and expand hourly patterns using the surrounding full clocks. The line 1 December start-date exceptions on page 5 of the grid precede 07:00. No selected journey requires a school-day assumption.
- Check every eligible December departure for the exact July minute to set `retained`. The independent `firstAfter` field uses the same threshold in December and implies no replacement. For example, line 1 from Karlshamns resecentrum still leaves at 15:11 even though its arrival changes from 15:36 to 15:37.
- On 600, the Friday service from Hinseberget reaches Ronneby at 23:50 and Kungsplan at 00:20 on Saturday. The Tuesday-only column is ineligible. All six July searches select 23:50. The 07:00 threshold yields 07:08 in December. The repeated 20:00 search has no December departure and adds no distinct July case. There are no disputed labels.

## Independent check of the printed columns

I read the operator's grid PDFs visually and cross-checked the 25 selected clock pairs against the expanded journeys in the accessible editions. Both formats share a publisher and may share errors. These examples test agreement with published schedules on one festival transition. They cannot establish actual operations or accuracy across the network.

| Operator grid | Revision | Relevant PDF pages | SHA-256 |
| --- | --- | --- | --- |
| [Line 1 · July](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/stadsbuss_03karlshamn_1_260714_260719.pdf) | 2026-04-15 | 1–2, 5–7 | `c5457ed9ac4dcd2848169862d4529ae0e9747a108a378dd6281bf3aca97a2564` |
| [Line 1 · December](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_1_260810_270613.pdf) | 2026-11-03 | 1–2, 5–7 | `f5d4d9bd4047554f163e9ddd5afe7617269c91910ca5dafea65d0e0208041eb6` |
| [Line 2 · July](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/stadsbuss_03karlshamn_2_260714_260719.pdf) | 2026-03-24 | 1–3, 7–8 | `db97f5bcb80f87893a591d17e1a9e9daa6e7ce586c11cb20f508e239e27d5995` |
| [Line 2 · December](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613.pdf) | 2026-06-17 | 1–2, 5–6 | `3af6b194fa24a9f25890a10cc6453d654cffe0fc7fc81f0a5e5a708072b822f6` |
| [Line 600 · July](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/kustbussen_600_260714_260719.pdf) | 2026-03-12 | 1 | `b42d22838ebf93e32ec2a04198926ddfe4713143086e699a6ed4db445b676d4f` |
| [Line 600 · December](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_600_260810_270613.pdf) | 2026-12-08 | 1–2 | `e9e54d5e937152c4ba12901ef5e3e6a1d6057f563bbe3a4655979387987eba04` |
