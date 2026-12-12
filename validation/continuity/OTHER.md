# Why the other seven journeys still need review

The [station retest](../extension/README.md) made 7 full decisions in 25 cases. Of the 18 held cases, [11 start in Karlshamn and span two records on one line](README.md). Six more go toward Karlshamn and involve two different line numbers in the December file. The last case raises a question about boarding a festival bus in Ronneby.

These are follow-up observations on previously inspected failures. All original labels and scores stay unchanged. Read [the seven observations and trip IDs](other.json) or open **Historical accuracy → New tests → Karlshamn · Retest** and search for **City Gross** or **S25**.

## How can line 2 end in the middle of the printed journey?

On Friday 11 December 2026 the [line 2 timetable](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_03Karlshamn_2_260810_270613_Tillganglig.pdf#page=3) shows a single journey from Mörrum Stationsvägen to Karlshamns resecentrum via City Gross. The archive splits each of the following six examples between lines 2 and 1. The times in the last three columns match the printed journey exactly.

| Case | Printed page | July departure | December line 2 departure | Both records at City Gross | Line 1 reaches Karlshamn |
| --- | ---: | --- | --- | --- | --- |
| S13 | 3 | 07:04 | 07:04 | 07:27 | 07:37 |
| S14 | 4 | 09:04 | 09:04 | 09:27 | 09:37 |
| S15 | 7 | 12:04 | 12:04 | 12:27 | 12:37 |
| S16 | 9 | 15:04 | 15:04 | 15:27 | 15:37 |
| S17 | 11 | 17:04 | 17:03 | 17:26 | 17:37 |
| S18 | 12 | 20:05 | 20:04 | 20:26 | 20:37 |

The paired December time is the first printed departure from the original threshold. Four times remain and two are a minute earlier. The original engine found a partial trip in four cases and no clear direct alternative in two. The [supplementary check](other.py) starts with the printed departure, locates the last call of line 2 and requires exactly one record on the two lines starting there at the same second. Only then does it read the line number and destination clock. It never uses the printed arrival to choose a candidate.

At City Gross the national archives dated 9 and 10 December require **300 seconds** for an ordinary transfer at stop `740032450`. Each example allows **zero seconds**. The December regional file shows the same platform `9022010003007001` on both sides and marks the times approximate. No specific transfer rule in those files confirms that a rider can stay on board. Neither a guaranteed connection nor a required bus change follows from these records. A dated operator rule for the paired trips would resolve this question.

The [later transfer review](CONNECTIONS.md) found an onward line 1 departure with time to change in all six cases. In S16 the five-minute gap exactly matches the minimum. The regional file marks the times approximate, so the connection remains uncertain.

## Does the 23:50 stop in Ronneby allow boarding?

On Friday 17 July the [festival timetable for line 600, page 1](https://www.blekingetrafiken.se/contentassets/3d52029846a546a0a67a99e4b84b3519/kustbussen_600_260714_260719_tillganglig.pdf#page=1) lists departure from Ronneby at 23:50 and arrival at Kungsplan at 00:20 on Saturday. The equivalent service-day time in the archive is 24:20.

On trip `22583600000817` the 15 July national archive has `pickup_type=1` and `drop_off_type=0` at Ronneby station `740000069`. [The GTFS stop-time rules](https://gtfs.org/documentation/schedule/reference/#stop_timestxt) allow alighting but exclude boarding on this call. The printed time alone cannot establish that the rider could start the trip there. The original printed label is preserved as an observation of the PDF. An operator clarification of the stop restriction would be needed to treat this example as evidence of lost boarding access.

## Reproduce the review

Run `npm run continuity` to check the six pairs in both published December samples and the festival rule in the original July sample. This checks service dates, stop order, permissions, midnight rollover and agreement with [other.json](other.json). For the six City Gross cases only, the optional [source audit](city_sources.py) additionally verifies original file hashes, the transfer minima, regional platforms, permissions, clocks and trip IDs.

Use the [national and regional files described in the main review](README.md#reproduce-the-result) and run the following command.

```powershell
python -m validation.continuity.city_sources --history local-notes/history --region local-notes/extension/region-20261209.zip
```

The [source log](../extension/NOTES.md) and [original PDF labels](../extension/labels.json) identify both printed formats, dates and checksums. The grid and accessible versions share a publisher. The national and regional data share an upstream supplier. Agreement across these sources cannot measure what happened on the road.
