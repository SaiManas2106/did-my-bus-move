# Line 8 on Saturday 19 December 2026

**All 93 earlier boarding minutes have positive support in 47 direct itineraries.** On 14 December the [Blekinge journey planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) returned every selected daytime journey for 19 December in 12 grouped city bus searches. The [initial spot checks](HASTO.md) overlap this set. They add no extra questions.

| Search endpoints | First and last departures | Direct journeys | Timed pairs per journey | Earlier questions |
| --- | --- | ---: | ---: | ---: |
| Hästö to Sjukhuset huvudentrén | 07:30–22:30 | 24 | 1 | 24 |
| Karlskrona centrum Parkgatan to Hästö | 08:08–22:08 | 23 | 3 | 69 |

For each outbound journey the planner showed a call at Kyrkogården seven minutes after the centre, then Sjukhuset huvudentrén one minute later and Hästö five minutes after that. The same Kyrkogården ID recurs after the hospital at an estimated nine minutes from the centre. The checker retains both occurrences and uses only the first one for the printed pairs. For example, the 12:08 bus shows 12:15 at Kyrkogården, 12:16 at the hospital and 12:21 at Hästö. Its estimated return to Kyrkogården at 12:17 contributes no additional boarding.

These are planned times for the **earlier date only**. The three pairs on an outbound journey share one itinerary. The planner and print can share upstream data. These checks do not prove operation or test every possible boarding restriction. No missing search result is treated as a cancellation. All 93 original questions remain held, with no change to the score or passenger advice.

## Reproduction

[The observations](daytime.json) retain the search minutes, displayed destinations, timed calls and ordered station paths. Each path entry gives the planner station ID, minutes from the first stop and whether the intermediate time appears in italics. [The checker](daytime.py) matches the saved results to the printed columns and original case IDs, tests for omissions and duplicates, and checks the evidence digest.

```powershell
python -X utf8 -m validation.scale.daytime --check
python -X utf8 -m validation.scale.daytime --check --online
```

The optional live replay uses six searches per direction. It verifies the date, stations, route, direction, times, duration, stop order, endpoint bays, estimate markings and zero transfers. Changed results or unavailable historical dates require review.
