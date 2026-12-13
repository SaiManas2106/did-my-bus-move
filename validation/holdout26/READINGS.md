# Two readings before prediction

The [plan](PLAN.md) defines the eight corridors and dates. The source URLs, PDF hashes, selected calls, grid pages and columns are in [printed.json](printed.json). No archive comparison or checker answers were used to resolve the readings.

Two automated readers separately transcribed the operator material. One worked from columns and the other returned ordered stop pairs with minutes and later options. One difference affected the first option for a City Gross question. The enlarged [printed grid on page 6](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613.pdf#page=6) and accessible version confirm **18:05** for the call on the 17:56 trip. The column reading was corrected from 18:08 before prediction. Both lists now agree on all 388 questions from 205 original columns, including 114 retained minutes, 274 changes and 12 with no later option in scope. These are timetable readings by software, with shared sources and potential shared errors.

- Monday, Sölvesborg 2. Use the weekday footnotes including the Monday columns on pages 2 and 5. The 05:23 departure from Nogersunds hamn applies through 13 December and 05:15 from 14 December. Keep short trips only for the pairs served.
- Christmas Eve. Use Saturday daytime service. Count repeated Sölvesborg grids once. Line 1 is forward only. The line 3 selected pairs allow intervening stops. The printed material includes a 10 December issue, later than both archive dates. Differences can reflect publication lag.
- 6 January. Use Sunday service at Karlshamn. Expand frequency blocks in both directions. Include the 22:50 to 23:04 trip because the time window applies to boarding. Exclude Friday overnight trips.
- Control. Include the ordinary Ronneby line 2 journey at 15:34 combined with line 256. Omit telephone-marked columns on 433, school-only U trips on 434, and feeder times for 600 on the 681 grid.

The key has 65 Monday, 37 Christmas Eve, 235 January and 51 control questions. No earlier scored question shares the same line and unordered stop pair, even ignoring dates and minutes.

| SHA-256 | Value |
| --- | --- |
| Printed key, UTF-8 with LF | `63327feeed009e8151667d3bfafd11c0c39cd65291db88549934609835e1d0ff` |
| Second reading, sorted compact JSON | `8cddb69c89c1e673df38dd5b7c8e41edfacfab73aea8ee565dfd05c30aee8da7` |

For the second digest, sort rows lexicographically in Python as lists of group name, line string, origin, destination, old HH:MM, retained boolean and first later-grid option at or after the old minute (HH:MM or null). Use UTF-8, no ASCII escaping, spaces or trailing newline. The group names are weekday, eve, january and control.
