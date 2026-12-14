# Cross-checking the December timetable

The nine [pilot journeys](transition.py) cover 14–20 December 2026 in Stockholm. Two questions need separate answers.

1. Does a second reader find the exact scheduled times in the currently retained GTFS file?
2. Did the monitor record that agreement on the travel date, before the passenger would board, using a file aligned with the published edition?

Neither answer confirms that the vehicle ran. Both readers use the same Samtrafiken data. They can detect implementation differences but can share a source error. This report never triggers an alert, changes a rider decision or adds to the historical accuracy sample.

## Inspect a local monitor

Run these commands from the project root against an existing local database. Use the same interval as the watcher if it differs from 360 minutes.

```sh
npm run monitor:verify -- --text
python -X utf8 -m monitor.verification --directory reports/monitor --interval-minutes 360
```

The first command prints a table. The second prints JSON with a Stockholm timestamp, source state, estimated next check, observation IDs and the hashes of the files behind the readings. Neither command starts the watcher or fetches a timetable. The next check is an estimate based on the last poll and interval. A stopped process or sleeping computer can miss that slot.

The ZIP column describes the last accepted archive. For example, a row can show **verified** in the ZIP and **pending** for the service day. An edition behind the published date can contain all nine trips and still fail the freshness requirement. No later read can create evidence for an earlier check.

To see which departures could fit the regular polling interval, use the [local opportunities report](../MONITOR.md#find-the-next-chance-to-check-before-boarding). It keeps the same verified travel-day results separate from estimates and never changes the watcher.

## How to read the evidence

[The second reader](verification_gtfs.py) inspects the route-filtered ZIP directly. It applies the weekly calendar, service additions and removals, coverage dates, operator, timezone and route number. It sorts calls by sequence, keeps child stop IDs distinct, checks exact boarding and arrival seconds and requires permitted pickup and drop-off. A second call within the displayed minute, uncertain timing, an unexpected platform with the same name or a conflicting arrival can withhold confirmation. Several trip IDs may support the same times. For line 150 the 10 December test fixture contains three agreeing records per weekend day. The check requires the full set of trip IDs and never selects a single replacement bus.

[The verifier](verification.py) attaches a compact result to new checks. It binds that result to the filtered archive hash, edition and SHA-256 of the original evidence. The monitor stores the result with the event, whose ID covers the recorded fields. The national source digest and filtered ZIP digest identify different files. The JSON `references` object records file provenance for the most recent attempt on each side of the cutoff. Only successful cross-checks supply matching trip IDs. The current baseline is read again independently, with one cached parse per edition and payload. Earlier editions may have rotated out. Their retained observations cannot be used to reconstruct lost files. Hashes protect consistency and do not authenticate the publisher.

**Before** and **Later** count only verified observations on that Stockholm travel date. A check completing exactly at departure is later. Cross-midnight work must start and finish within the service day. A matching check needs an accepted file at most seven Stockholm calendar days old, with its version equal to the advertised edition at that check. A missing signal, lag or an archive newer than the advertisement cannot earn credit. This is stricter than the [original assessment](assessment.py), whose existing rules and totals stay available.

| Service-day state | Meaning |
| --- | --- |
| `pending`, `provisional` | No conclusion yet, or a match while the window is still open. |
| `verified` | The last pre-departure check met the requirements. The CLI uses this final label once the window closes. |
| `late`, `missed` | Only a later match exists, or there was no check before departure. |
| `partialHistory` | Retention could have removed a relevant check. |
| `unavailable`, `unverifiedSource` | The check was ineligible or its publication evidence failed. |
| `unmeasured`, `invalid` | A required capture is absent or the stored evidence cannot be validated. |
| `outside`, `unconfirmed`, `uncertain` | The day falls outside coverage, the times lack confirmation or the records are ambiguous. |
| `disagrees`, `mixed` | The two readers disagree, or a confirmed reading coexists with conflicting evidence. |

If a later attempt before departure fails, its reason remains visible even when the earlier count is positive. Contradictions later that day can still change a row to `mixed`. If the first attempt that day finishes at or after departure and fails, its timestamp establishes a missed window in the retained history and downloaded summary. The failed attempt earns no credit. For example, a failed first check at 05:30 on Saturday misses line 1 at 05:16 and remains a pre-departure attempt for line 150 at 06:00. The live dashboard and command-line review additionally use the current clock so they can identify a missed window even if the watcher has not checked again.

## Repeat the offline tests

```sh
python -X utf8 -m unittest engine.tests.test_transition_live engine.tests.test_monitor_transition engine.tests.test_monitor_transition_assessment engine.tests.test_monitor_transition_review
```

[The tests](../engine/tests/test_transition_live.py) use a [dated fixture](../validation/archive/fixtures/blekinge-20261210.zip), private temporary databases, synthetic services and controlled observation times. These checks cover separate weekend cutoffs, midnight, altered records, unavailable evidence, source lag, file rotation limits and read-only access. Simulated readings do not establish any real December observation.
