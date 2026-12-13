# Evidence for staying aboard

A timetable may split one advertised ride into several trip records. The engine
can preserve an explicit in-seat continuation between two records. It never
combines their stop lists or changes the existing comparison rows.

The [GTFS Schedule reference for linked trips](https://gtfs.org/documentation/schedule/reference/#linked-trips)
defines `transfers.txt` type `4` as staying aboard and type `5` as requiring
passengers to leave and board again. A shared `block_id`, a matching vehicle
headsign, identical clocks, or the absence of a prohibition cannot establish
permission to stay aboard.

## What appears in a report

An unfiltered `did-my-bus-move/1` report may include a top-level `through` array.
Each entry identifies one boundary. This example uses synthetic IDs.

```json
{
  "side": "before",
  "oldDate": "2026-12-14",
  "newDate": "2026-12-21",
  "agency": "Blekingetrafiken",
  "route": "5",
  "incoming": "a",
  "outgoing": "b",
  "stopId": "x"
}
```

Look up both trip IDs on the indicated side of rows with the same date pair,
line and operator. The `before` side uses the old file on `oldDate`. The
`after` side uses the new file on `newDate`. A link applies only on that side.
The [boarding checker](../src/boarding.ts) follows consecutive links in
travel order. For three trip records A, B and C, both A → B and B → C
must qualify. An absent edge, an ambiguous destination or a return to the
boarding stop or an earlier junction prevents confirmation across the chain.
An intermediate change of trip ID does not require boarding again. A passenger
starting at the junction must still be allowed to board the outgoing trip.
The result shows each verified boundary and both trip IDs. Evidence for
another departure, service day, line or edition cannot fill a gap.

When no links qualify, the key is absent. A comparison narrowed by `--board`
also omits the key because the original trip endpoints might have been cut.
An absent link leaves the question open.

## Conservative checks

These are the pilot's limits. GTFS can express more complex service.

- Both named trips must operate on the same service day after calendar
  exceptions. The trips must be distinct and share a nonempty operator, public
  line and raw route ID. Their service IDs may differ.
- The incoming last call and outgoing first call must use the same raw stop
  or platform ID. The incoming trip must visit it once. Two platforms sharing
  a station do not qualify. Supplied route and stop references must agree with
  the trips. The outgoing trip normally visits the boundary once. A verified
  returning loop has the additional requirements below.
- The last arrival and first departure must be exact and zero to 30 minutes
  apart, inclusive. Supplied dwell times cannot overlap. Any declared minimum
  transfer duration must also fit. A time of `25:10` stays on its service day.
  The engine never wraps a negative gap to the next service day.
- A competing active predecessor or successor, duplicate declaration, cycle,
  type 5 rule, or applicable type 3 prohibition prevents acceptance. Station
  prohibitions include child platforms. The pilot also withholds a link when
  a competing transfer rule names the same pair at the boundary. This policy
  is stricter than GTFS transfer precedence. If more than 250,000 distinct
  veto rules would need indexing, the entire file's link evidence is omitted.
- Trips flagged for coverage gaps, duplicate records, conflicting calls or
  unreliable times cannot supply links. This includes a disabled endpoint
  that the journey matcher sends for review. A whole-trip pairing marked
  `uncertain_match` with alternatives may still supply a link if the review
  group contains only ordinary pairing ambiguity. Boarding and alighting at
  the queried stops must still be checked separately.

### When an outgoing trip returns to the same platform

A type 4 declaration may link to the pickup-only start of a circuit that
returns to that same platform exactly once before continuing. All calls up
to the return must have exact, complete, nondecreasing times. The return
must be strictly later than the initial departure. All other stop IDs must be
unique. The engine and the report reader check these conditions separately.

For a boarding across this boundary the destination must occur **before**
the return. The origin may recur only after it. Only a single link qualifies
and another onward link prevents this exception. A matching clock, a common
public line number, or two consecutive records cannot substitute for explicit
permission. [The Karlshamn review](../validation/holdout26/THROUGH.md) has
32 such cases without confirmed permission. They remain open.

The archive filters preserve relevant declarations at both the agency and
line selection stages. If filtering cuts a competing branch, they withhold
the affected continuation group rather than make it appear unique. They do
this across the slice's full calendar, so filtering can also suppress evidence
for a date on which a competing branch would be inactive. Slices without a
retained type 4 candidate omit `transfers.txt`. Existing archives cannot
recover rules missing from their source.

Run the synthetic tests offline from the repository root with
`python -m unittest engine.tests.test_through`. The [boarding tests](../tests/boarding.test.mjs)
also exercise chains with up to 64 intermediate records, shuffled rows and
missing links. The [browser checks](../tests/connections.spec.mjs) import a
three-record comparison and show the effect of deleting one link.

## What remains visible on a hold

The [stop check](../src/stopTime.ts) can inspect the boarding minute separately
when the earlier trip ends before the destination. It scans all directions on
the selected line and ignores arrivals at a terminal. The [Karlshamn review](../validation/continuity/README.md)
shows both the published journey and the split records, including minimum
connection times. The [ordinary transfer review](../validation/continuity/CONNECTIONS.md)
checks for a later departure with time to change. This evidence does not
create links, adjust any saved journey or change the full boarding decision.
