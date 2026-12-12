# Historical evaluation plan

This key and scoring plan precede the first replay of these cases. The question is whether a passenger can still board at the **old scheduled minute** and reach the named destination on the same line. A new earlier option can appear while the old departure remains. The printed first option in August is never used to pick a counterpart.

## Two separate comparisons

1. **Timetable change.** Compare Friday 31 July 2026 during Skärgårdsfesten with Friday 14 August in the regular timetable. Use the 24 July and 7 August GTFS Sverige 2 editions for Blekingetrafiken. Lines 1, 2, 3, 4, 5 and 6 have two directions each. Earlier work examined the first departures on 1, 5 and 6. The additional lines and these daytime queries were labelled from operator publications independently of this replay. The publications and the feeds may share upstream scheduling data.
2. **Stability check.** Use the August first options in the key on lines 2, 3 and 4 as old departures on 14 August. Compare with Friday 11 December using the 10 December file. Both dates fall under the same weekday listings, effective 10 August 2026 to 13 June 2027. Use the same August PDF pages for both dates. All 36 control labels are retained by construction. A revision absent from that publication could still occur. Report these results separately. Never pool them into the first comparison or use them to estimate the frequency of changes.

## Selection before replay

- Use the first printed qualifying boarding at or after 07:00, 09:00, 12:00, 15:00, 17:00 and 20:00 local time. Each direction keeps one fixed stop pair. Include express and intermediate boardings only if the listing reaches the destination. Check weekday restrictions. Deduplicate identical minutes. Use the earliest clock even when print order differs.
- Record the old minute, first new option after the same threshold (inclusive), the two one-based page numbers and whether **any** eligible listing keeps the old minute. Check the full weekday block for absence. A page points to a first result and cannot prove absence alone. The key records PDF links, file hashes and exceptions. No times were selected using GTFS.
- There are 72 daytime cases, 64 absent and eight retained. On line 3 the 07:20 from Karlskrona centrum survives even though the first new option is 07:00.
- Two additional probes represent **one disputed group**. The July weekday listings from Karlskrona centrum at 02:20 show both 02:34 and 02:36 at Uranvägen on page 40. They do not resolve which applies after this Friday. Record both hypotheses, preserving service-day hours 26:34 and 26:36. Page 28 in August supplies the next option after the threshold. Neither probe belongs in any success or error rate. Show the raw decisions, including any warning, without treating either interpretation as an answer.

## Decisions fixed in advance

Run the existing comparison engine on complete lines for the two service dates. Locate the old boarding using its line, operator, exact minute, and ordered stop names with Unicode, case and whitespace normalization. Require permitted pickup and a later permitted drop-off with exact times on one journey. No inferred transfers, fuzzy stop aliases, rounding, nearest-time fallback or trip IDs shared across files.

- No supported old boarding is **unavailable**. Multiple eligible records, repeated stops, engine review, missing or ambiguous paired segments and changed stop identifiers are **held**. Preserve both outcomes separately.
- A unique removed record is a **change candidate**. For a unique pair with both stable endpoints, compare the actual boarding time. A different time is a change candidate, even if the engine classifies the entire path as a stop pattern change. The same time is **quiet**, even if another stop changed. Also check for the original minute anywhere in the new feed as a separate diagnostic. It cannot change the prediction.
- A candidate against an absent minute is a hit. A candidate against a retained minute is a false warning. Quiet against absence is a miss. Quiet against retention is a correct quiet decision. These are potential warnings from a projection of engine decisions, never delivered alerts.
- Report all labelled departures by outcome, including holds and unavailable records by truth class. Show coverage, false warnings, misses, and hits divided by **all** changed labels. Abstentions reduce coverage and that last measure. Never turn an empty denominator into a perfect score.
- Separately compare the earliest qualifying GTFS departure at or after each threshold to each printed first option. This answers a different passenger question. It does not validate the proposed replacement or identify the vehicle.

No sampling weights, operational punctuality, statistical independence, passenger feedback, alert timing or network-wide performance are implied. Keep disagreements in the regression baseline. Changes to the key or scoring rules require a documented version and fresh validation before making performance claims.
