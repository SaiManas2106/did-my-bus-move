# What the original service dates show

The [first plan](PLAN.md) contained two comparisons across different weekdays. The engine rejected those dates before prediction. This separate audit reads the raw timetables on the exact four dates without using the boarding checker.

Both national releases agree with the [printed reference](READINGS.md) on the complete set of qualifying **direct** journeys for the selected pairs. Each archive contains 444 original and 260 later scheduled segments, including the displayed departure and arrival minutes. Several segments can belong to one bus.

| Line | Original travel dates | Original questions | Same boarding minute | Changed minute | Later segments |
| --- | --- | ---: | ---: | ---: | ---: |
| 3 | 2 → 3 January 2027 | 232 | 36 | 196 | 136 |
| 6 | 19 December 2026 → 1 January 2027 | 212 | 68 | 144 | 124 |
| Total | | **444** | **104** | **340** | **260** |

A changed minute means that the direct scheduled trip between those two stops is absent at the original minute. It does not imply cancellation. An earlier or later service can still exist. The 260 later segments include other times as well as the 104 exact matches. The [operator holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Sunday service on New Year's Day.

## How to verify

[All 444 records](original_dates.json) include the original question ID, directed stop pair, boarding minute and the trip IDs in each archive. The [reader](original_dates.py) checks authority 258 and every route with the selected public number. It verifies all eight stop names, IDs and coordinates, including Karlskrona Amiralen for the printed Amiralen. The [national releases](PLAN.md) use explicit service additions. The reader selects active trips for each date and checks unique endpoints, stop order, ordinary boarding and alighting, exact displayed minutes and the 05:00–22:59 boarding window. It rejects duplicate or unaccounted segments. Opposite-direction trips cannot satisfy the selected journey, even when they visit the boarding stop at exactly the same minute.

Run from the repository root with the distributed extracts. No downloads are required.

```sh
python -X utf8 -m validation.forward.original_dates --check
python -X utf8 -m unittest validation.forward.original_dates_test
```

This retrospective check uses the operator grids and the same two timetable releases as the [study](README.md). Those sources may share upstream data. The result cannot establish actual vehicle movements, whether a passenger can stay aboard across trip records or performance on new questions. The original automated score remains 19/467 with 444 date refusals. The [amended date comparison](AMENDMENT.md) and its retest remain separate. This audit enabled no passenger warnings.
