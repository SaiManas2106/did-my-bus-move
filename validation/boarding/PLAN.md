# Boarding check evaluation plan

This check asks if an exact scheduled boarding still serves the chosen destination on one record. It uses the two **complete** dated line schedules in the comparison report. The existing matcher still decides whether two journeys correspond. We never convert uncertainty about a vehicle into evidence of a particular retiming.

## Rules before scoring the additional lines

- Scope to one agency, line and pair of service dates. Require exact boarding and alighting in the right order with ordinary access. Keep service-day seconds, including after midnight. Use stable source stop IDs and unambiguous normalized names. Reject partial boarding-filtered reports and coverage gaps.
- A stop name can have an explicit, independently documented local mapping with corroborating stop sequence and identifiers on both dates. No suffix or nearest-time matching. The line 5 mapping is the only one in this iteration.
- Require a unique supported old minute. A clear same-time journey in the later schedule means the minute remains, including when a different trip now serves it. If the minute is absent, require a direct alternative within two hours on that service day before flagging a change. The two-hour bound is an engineering choice to limit extrapolation across large gaps. Show surrounding times separately from any proposed pairing.
- Withhold a decision on conflicting evidence, duplicate or repeated visits at the query time, uncertain timing, ambiguous identity or a suspected split journey. An onward departure from the same terminal at the same second is a lead to inspect, never a through ticket or an automatic join.
- The production function receives the two dates, agency, line, ordered stops and old departure. It cannot see the printed new time, retained label, case ID or sampling threshold.

## Keep the samples separate

1. Replay the [original](../accuracy/PROTOCOL.md) 72 labelled cases, two disputed probes and 36 stability controls against the original inputs. These are development and regression data. Preserve the prior engine and all its results.
2. Freeze the independently transcribed weekday entries for lines 7, 8 and 123 before their first comparison. Use the same two service dates as the original transition with different GTFS editions, 30 July and 13 August 2026. These additional lines check generalization within this timetable change, not across different seasons. Run both methods on the same records. Keep inconclusive or adverse results.
3. For each sample and line report detected changes divided by all changed labels, wrong quiet decisions, false warnings on retained minutes, abstentions by truth class, and decisions divided by all labels. Exclude only disputed labels. A zero denominator has no rate. No measured result establishes vehicle identity, delivery, demand or safe automatic notification.

The original earliest-departure diagnostic remains separate. It uses literal printed names. The new decision measures the continued availability of the old departure, even when the first option differs.
