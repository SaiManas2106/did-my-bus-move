# When sources disagree

For each disputed minute, ask whether one bus serves both stops in order on the requested date. A line number, platform or clock match alone cannot answer that question. A blank cell, a missing search result or a delayed file cannot establish cancellation. A time marked as an estimate cannot establish an exact arrival change.

## Decision rule

1. Require the existing scope, stop identity, calendar, coverage, direction and boarding checks. No conflict lookup can convert a refusal into a decision.
2. Check both dates for the original boarding and the target date for each alternative. Match the operator, line, ordered physical stop IDs, service date and whole boarding minute to a recorded dispute. Withhold the entire answer if any part conflicts. Clear nearby times and trip claims. Apply the same veto before saving a journey and again before preparing a local preview.
3. Display the reason and link to the archived comparison. If a later release disagrees with a locked observation, fail the replay for review. A new file cannot silently remove a dispute. Require dated evidence that explains the discrepancy, update the evidence and rerun the negative controls. Preserve the first study score.

The separate [veto](../../src/sourceAgreement.ts) covers these nine exact questions. The broader estimated-time and request-stop restrictions stay in place. This register does not detect every possible discrepancy on other lines. There is no notification delivery.

## What another release established

On 14 December the [dated planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) and station-board checks reproduced the [seven airport calls](airport.md) and [two legs of the short trip](short.md). The [12 December national edition](https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-20261212.zip) still contains both patterns on the relevant days. The three editions agree on the minutes and directed calls. One trip identifier changed for X130 between the 3 and 10 December editions. All three are releases from one publisher. Counting them as independent votes would overstate the evidence.

Run `python -X utf8 -m validation.remaining.editions` to check identities, permissions, stop order and times. Run `python -X utf8 -m validation.scale.rebuild DIRECTORY --followup` to reproduce the additional slice from the original ZIP. Its SHA-256 is `a57e94feb7da7c9b0a42ecbe1afb692b844492448a4e16f74171ba9d34803d74`.

## Questions that would settle the schedule

**Blekingetrafiken · 26 December 2026**

Kan resenärer som stiger på linje 1 mot Ronneby Airport vid Kallinge torg B kl. 12.44, 13.44, 14.44, 15.44, 17.44, 19.44 och 21.44 stiga av vid Fanjunkarevägen C? Reseplaneraren visar en cirkatid vid läge C men söndagstabellen har ett streck. Vilken uppgift gäller för avstigning den dagen?

**Skånetrafiken · 18 December 2026**

Går kortturen på linje 561 från Bromölla station A kl. 14.58 via Bromölla Axeltorp kl. 15.11 till Näsum Genvägen kl. 15.17 den 18 december? Gäller den för alla resenärer? Avgångstavlan visar en tur kl. 14.58 åt motsatt håll och en annan tur kl. 15.00 mot Olofström. Vilka villkor gäller för resan mot Näsum?

These questions are drafts. No request has been sent.
