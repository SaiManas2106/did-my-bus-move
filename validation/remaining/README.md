# Follow-up on 18 timetable questions

**Nine changed minutes are supported by the new direction check. Seven scheduled arrivals have additional bay evidence, but the grid differs. Two questions about one short trip still lack corroboration.** Passenger alerts stay off for all 18. The two original studies measure different questions and keep their original scores.

| Travel dates | Questions | Outcome of the follow-up | Evidence |
| --- | --- | --- | --- |
| 19 and 26 Dec 2026 | Y209–Y217 · line 3 | Nine original minutes no longer serve the pair | [Both directions](../forward/SPANDEL.md) |
| 12 and 26 Dec 2026 | X126, X128, X130, X132, X135, X137, X139 · line 1 | Same boarding minute in the planner, arrival bay A → C. Seven disputed printed cells | [Three views of the stop](airport.md) |
| 18 and 25 Dec 2026 | X372 and X397 · line 561 | A different 14:58 service uses the same bay. Both questions withheld | [Station boards and stop order](short.md) |

The [source policy and draft operator questions](POLICY.md) explain the nine remaining holds. All three national editions retain the disputed calls. The local advice checker also blocks an alternative or preview that would reuse a disputed minute.

## Why the direction test can answer nine more questions

At 10:51 at Spandelstorp, both line 3 buses serve the stop. One is due at Bastasjö at 10:57. The other started there at 10:45. A reverse trip may legitimately forbid drop-off at its first stop. The original boarding checker therefore recorded a partial journey. Its decision is preserved.

The [separate direction check](../../src/terminalDirection.ts) requires one direct trip, one reverse trip, complete times, permission for the relevant actions and the exact seven stops in reverse order between the endpoints. It rejects loops, possible connections at the reverse terminus, incomplete access or timing data, calendar problems and conflicting planner evidence. It scans the entire new day, rejects a same-minute call even in the opposite direction and requires valid surrounding journeys. The [browser replay](../../src/directionReplay.ts) also compares the trip IDs, terminal times and independently recorded planner evidence after the path check.

The [first automated comparison](../forward/README.md) answered 285/467, the stop-name retest 458/467. This subsequent direction retest accounts for **467/467 scheduled minutes** with 340 changed and 127 retained. It reused the questions that revealed the problem. It cannot provide an independent accuracy estimate. The [Christmas retest](../holiday26/TIMETABLE.md) stays at **421/430**. The official planner is useful evidence for a bay change, but cannot resolve a contradiction in the printed reference on its own.

## Additional national edition

The [12 December archive](POLICY.md) supplies a reproducible check of the nine disputed journeys. The distributed slice is `blekinge-20261212.zip` with SHA-256 `f8449cac99174ab4906a9eedf7440d2745eb57e8db5c8c4d749b5ad07fa05000`.

## Replay

In **Historical accuracy → Four-line test**, select **Review a hold** and run both tests to see both buses. In **Guided demo → Review the evidence**, open X126 or X372 and check the archive for the additional source comparison. The browser hides the follow-up if it cannot authenticate the file or reproduce the result.

Run `npm run build` then `npm run boarding:audit`. The [direction tests](../../tests/directionProof.test.mjs) change access, timing, identities, paths and day coverage. The linked studies also provide optional commands to repeat the live searches while the dates remain available. No request goes to an operator when using the local tests.
