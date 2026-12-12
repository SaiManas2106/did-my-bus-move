# Decisions following the first replay

The first evaluation of the new method is retained in [initial.json](initial.json) at commit `a0c0d40`. It found 59 of 64 changes on the development sample, answered 34 of 36 stability controls and found just 2 of 12 changes on the additional lines. All 11 queries on line 123 were unavailable. The first implementation and its original tests are in `1ae394c`.

After examining that replay, we made two changes.

1. For the printed Kvarnen on line 123, require [independent stop sequence and ID evidence](LINE123.md) in both sources, in the requested direction. Neither coordinates alone nor agreement with a printed departure time can resolve a name.
2. On line 3 at 15:09, two services leave Karlskrona centrum. One reaches Bastasjö and the other ends at Afvelsgärdevägen. A second branch cannot erase the evidence of a single direct journey in each file at that time. Keep holding duplicate direct journeys, conflicting evidence and situations where the later file contains only a short turn at the original time. This rule applies to all routes.

The additional lines are now a **retest**. Their revised score cannot serve as blind evidence. Keep their first results visible and report the follow-up comparison on separate regional lines, chosen from operator publications without consulting the feed. Keep the same service dates and the 30 July and 13 August editions. Use the same thresholds and decision boundaries. Do not adjust the rules to improve that confirmation result. Missing new first departures have no clock to compare and are excluded only from the secondary clock diagnostic. They stay in every applicable boarding decision denominator.
