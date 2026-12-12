# Additional Karlskrona boarding checks

The [operator key](holdout.json) records printed evidence for Friday 31 July 2026 during Skärgårdsfesten and Friday 14 August 2026 under the regular timetable. The labels were collected from Blekingetrafiken PDFs before replay, without consulting the new feed extracts, comparison code or results.

The assessment uses GTFS Sverige 2 editions **20260730** and **20260813**, each dated one day before the corresponding service date. These differ from the editions in the [original evaluation](../accuracy/PROTOCOL.md). The July line 123 PDF and the first archive edition both carry the date 30 July. Their dates cannot establish which appeared first or whether that edition included the revision.

## Selection

Start with Karlskrona city lines 7 and 8, the next two numbered city lines outside the original six. For a regional example, inspect lines 122 and 123 for a direct, comparable segment in both weekday timetables. Line 122 has sparse departures and many listings combine it with line 2. Line 123 offers a regularly printed pair of stops on the same line in both directions. Use **Sanda and Kvarnen** so the comparison requires neither a connection to line 2 nor a ferry.

| Line | Fixed pair, both directions | July PDF updated | August PDF updated | Distinct July departures | Minute retained | Minute absent |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 7 | Långö ↔ Karlskrona centrum | 24 April | 17 June | 12 | 11 | 1 |
| 8 | Hästö ↔ Karlskrona centrum | 24 April | 17 June | 12 | 11 | 1 |
| 123 | Sanda ↔ Kvarnen | 30 July | 25 June | 11 | 1 | 10 |
| Total | | | | 35 | 23 | 12 |

These are counts from the printed schedules. Each timetable pair covers 29 July–1 August 2026 and 10 August 2026–13 June 2027 respectively. All update dates in the table are in 2026.

## Reproducible reading rules

1. Use the Monday–Friday block for each direction. Within a single journey on the specified line, require a printed departure from the origin and a later printed call at the destination. A departure time printed at an intermediate destination establishes a call there. Do not join separate journeys.
2. Select the earliest qualifying July departure at or after 07:00, 09:00, 12:00, 15:00, 17:00 and 20:00 local time. Treat post-midnight continuations as the following morning. Find the first August option at or after each same threshold separately. The one-based pages in the key point to these two listings.
3. Check the **whole August weekday block** for the original boarding minute on the same ordered pair. Record presence as true, absence as false and unresolved eligibility as null. A shifted arrival alone does not affect the label. The first August option need not be the same journey as the July departure. No unresolved case was found in the selected pairs.
4. Count each July boarding once, keeping the earliest threshold. The 36 searches yielded 35 distinct departures. From Kvarnen to Sanda, 07:00 and 09:00 both select 10:42 on July page 10. The August first options are 08:15 on page 14 and 11:14 on page 15. The case note preserves the second search.

## Restrictions and cross-checks

- Both dates are Fridays. No school-day or school-holiday restriction appears on the selected journeys. Friday-only notes elsewhere in the weekday blocks were checked. No separate school calendar was assumed.
- On line 7 a continuation as line 8 is beyond Karlskrona centrum. On line 8 the short service marked *Kortbuss* still serves both selected stops. Its hospital connection on line 9 is irrelevant to this pair. The 17:08 and 20:08 departures from Karlskrona centrum keep their boarding minutes despite different printed arrival times.
- On line 123 include only journeys marked line 123. Booking-only Trummenäs Camping journeys do not serve this pair. The 10–16 August exceptions on page 17 refer to ferry connections. The 15:12 bus call at Kvarnen and 15:25 call at Sanda are on the same journey. The July 11:46 call at Kvarnen on page 10 ends at Sturkö kyrka without reaching Sanda.
- The key stores the six operator URLs and SHA-256 digests of the downloaded PDF bytes. Two extraction passes using pypdf and pdfplumber agreed on the eligible departure clocks and page numbers for each direction. Rendered pages were spot-checked for the two city-line shifts, the repeated regional search, late service and ferry notes. These checks use the same publications and do not provide independent evidence of actual operation.

Absent means the old minute was absent from the printed listings for that pair. The sample covers three deliberately selected lines and one timetable transition. The operator publications and archives may share upstream data. Treat differences as evidence to inspect before drawing conclusions about rider experience or performance elsewhere.
