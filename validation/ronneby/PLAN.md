# Ronneby timetable test plan

Freeze the production checker at `ca3cb7c2667ee8a5c7b3fc44faa49e192baaf378`. The selection uses operator timetables only. Record the printed labels and this plan in Git before querying or inspecting archive journeys. Derive and record the original predictions before changing the matcher. The study covers unseen dates and stop-pair questions. The project already uses these public line numbers in other work.

| Group | Swedish service dates in 2026 | National editions | Printed schedules |
| --- | --- | --- | --- |
| Transition | Fri 10 July → Fri 20 November | 9 July → 19 November | Tosia → regular |
| Stability control | Fri 13 November → Fri 20 November | 12 November → 19 November | regular → regular |
| Calendar investigation, unscored | Fri 20 November → Fri 27 November | 19 November → 25 November | regular, school-day exception |

The control moved from 20–27 November to 13–20 November **before replay**. Ronneby's [school calendar](https://www.ronneby.se/forskola--skola/grundskola-och-anpassad-grundskola/lasarstider--ledighet/lasarstider-grundskola.html) lists 27 November as a teacher training day. Inspect the 07:24 school-day departure on line 250 separately. A municipal closure alone does not determine the operator's service calendar.

For line 150 take Ronneby resecentrum ↔ Karlskrona centrum and Listerby E22 ↔ Bergåsa station. For 250 take Bräkne Hoby ↔ Ronneby resecentrum. Use both directions, on each baseline. Take the first qualifying printed departure at or after 06:00, 07:00, 09:00, 12:00, 15:00, 17:00 and 20:00 local time. Limit to departures before 23:00. Require the destination later in the same advertised journey, with regular access and service on the chosen Friday. Deduplicate the same boarding within each ordered pair, keeping its earliest threshold. Do not invent a departure for an empty search. Keep uncertain eligibility explicit. Verify the whole later day for the exact departure minute for the pair. Record the first later-edition option for the threshold separately. It need not be a replacement.

Report changes found out of all confirmed changes, false warnings out of all confirmed retained minutes, incorrect quiet decisions, total decisions, holds, unavailable cases and disputes. Keep the two groups separate. Multiple stop pairs can describe the same vehicle. Do not count retests as independent observations. Neither repeated timetable readings nor technical tests establish rider demand or actual operations.

The initial matcher must receive only the line, agency, dates, printed endpoints and original departure time. Use the same two-hour alternative rule and explicit in-seat evidence as the earlier evaluation. Any new aliases must have stable IDs, independently checked stop locations and route-specific ordered evidence in both editions. Do not use the target minute to infer a stop or a through ride. Verify earlier study results remain reproducible.
