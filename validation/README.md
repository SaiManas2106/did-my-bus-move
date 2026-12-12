# What the three cards add

The [historical evaluation](archive/README.md) tests the automatic comparison engine separately. The [synthetic challenge](challenge/README.md) tests known changes and deliberately ambiguous cases.

This is an offline regression check for the first week of the December 2026 timetable. It asks which facts a reader can get from a single announcement and which facts the pilot adds from dated planner searches. No rider participated. The exercise cannot measure adoption, comprehension, willingness to subscribe or missed buses.

Run `npm run benchmark` from the project root using Node 22.13 or newer. The command reads [the app records](../src/schedule.ts) and compares them with [a separate transcription](evidence.mjs). A mismatch or a verified label on an excluded example makes it exit with an error. Run `node --experimental-strip-types --test tests/evidence.test.mjs` to check the benchmark itself, including deliberately corrupted copies of the records.

## What counts as an answer

Six questions apply to each of three selected journeys. Each exact match earns one point. A place name alone cannot identify a boarding stop. Stop matching ignores capitalization. A new service must be explicitly new, with no earlier departure attached.

| Question | 150 | 600 | 1 |
| --- | --- | --- | --- |
| Which boarding stop? | Kallinge torg · P | Ronneby Resecentrum · P | Lyckeby Slottsbacken · N |
| What time did it replace, or is it new? | 06:08 · N | 05:30 · A | New · N |
| When does it leave? | 06:00 · N | 05:28 · N | 05:16 · N |
| When does it reach the selected destination? | 06:43 · N | 05:59 · P | 05:48 · P |
| Which ordinary days apply? | Sat–Sun · N | Mon–Fri · P | Sat–Sun · N |
| Which date first applies? | 19 Dec · A | 14 Dec · P | 19 Dec · A |

- **N** means the [operator’s 19 November announcement](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/) states the fact directly.
- **A** means simple arithmetic suffices. The first Saturday on or after Monday 14 December is 19 December. Adding the two-minute shift to 05:28 gives 05:30.
- **P** means the answer needed an additional planner check. In particular, the announcement gives a general start date but omits route 600’s service days. Its first applicable day needs verification.

The announcement gives **9 of 18** answers explicitly, or **12 of 18** including arithmetic. The pilot combines the notice and planner results for **18 of 18**. This compares information in these selected records. It does not evaluate the operator’s full app, which supplied the additional evidence, or represent a network-wide improvement.

## Dated checks

The [journey planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) was checked on 12 December 2026. All times use Europe/Stockholm. These are scheduled journeys, with no measurement of actual arrivals.

| Search | Earlier observation | New observations |
| --- | --- | --- |
| Kallinge torg → Bergåsa station from 05:50 | 12 Dec at 06:08 | 19 and 20 Dec at 06:00–06:43 |
| Ronneby Resecentrum → Kungsplan Karlskrona centrum from 05:20 | 11 Dec at 05:30 | 14 through 18 Dec at 05:28–05:59 |
| Lyckeby Slottsbacken → Saltö Karlskrona from 05:05 | Extra journey announced | 19 and 20 Dec at 05:16–05:48 |

Nine positive cases require the appropriate boarding stop, direction, service date, departure and arrival. The short label “Saltö” represents the planner result “Saltö Karlskrona”. Seven exclusions check whether the app withholds verification on both earlier dates, both weekend dates without the 05:28 on 600, and three [holiday schedule exceptions](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) on 24–26 December. An exclusion makes no claim that a bus does or does not run. The holiday examples test the boundary of the pilot’s evidence. They do not test a holiday routing engine.

The same underlying observations informed both the cards and the independent transcription. Replaying them detects regressions, but cannot detect a mistake shared by both or a later timetable revision. Before expanding, repeat the searches on a separate release and record the answers before editing the pilot. Keep the original dated cases for comparison.

## Checking the risk of extrapolating beyond the pilot

Four additional searches on 12 December tested whether an ordinary weekday rule could predict the same departure in the following week. These observations are separate from the benchmark above. No trip outside 14–20 December is presented as verified in the app.

| Same stops and search time as above | Ordinary weekday assumption | [Planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx) result |
| --- | --- | --- |
| 600 on Wed 23 Dec | Expect 05:28 | 05:28–05:59 on 600 |
| 600 on Thu 24 Dec | Expect 05:28 | No 05:28 in the results. The first direct bus shown after 05:20 was 150 at 06:14. |
| 1 on Wed 23 Dec | No 05:16 expected | The results showed 05:00 and 05:30 around that time. |
| 1 on Fri 25 Dec | No 05:16 expected | 05:16–05:48 on 1 |

Both holiday results disagree with a simple Monday-to-Friday rule. The [operator’s holiday notice](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) specifies Saturday bus service on 24 December and Sunday service on 25 December. These deliberately selected edge cases illustrate how a false warning or missed warning could arise. They do not estimate how often this occurs.

## What public research adds

[Skånetrafiken’s development team](https://skanetrafiken2020.se/2019/04/05/hall-koll-pa-dina-resor-i-telefonen/) described interest in personal disruption messages in its early user studies. The article gives no sample size and concerns a different kind of warning. The [UK Office of Rail and Road](https://www.orr.gov.uk/search-news/orr-calls-all-train-companies-implement-automatic-passenger-information-notifications) describes timetable comparison and passenger alerts for booked rail journeys. These examples help explain why a timetable comparison is worth testing. Neither establishes that Blekinge bus riders would opt in.

## Protocol for evaluating another release

We applied this approach to [October 2024](archive/README.md). The published notice provided the expected journeys. See the report for the limitations of those labels and the feed dates.

1. Pick another timetable release and two comparable operating days on each side of the change. Include at least one route number used in different municipalities and one service with an exception.
2. Record the expected stops, dates, times and source URLs from the official planner before updating the implementation. Keep omissions and disagreements in the record.
3. Compare the output against the recorded cases. Count incorrect matches and withheld results separately. An ambiguous pairing must stay unverified. Report how many days in advance a new schedule first appeared only if that publication was actually observed.

### How to judge the next release

Keep the expected answers in a dated file before changing the comparison logic. Record the operator, route, direction, boarding and destination stops, service dates before and after the change, times, source links and observation time. For a new trip, leave the prior time empty. For a disputed match, record both candidates and the reason a reviewer would need to decide. Keep this file separate from any input to the comparison.

| Include in the test | Expected result |
| --- | --- |
| A retimed journey and a nearby additional journey | Pair only the original departure. Identify the addition separately. |
| A route number shared by two places or directions | Match only the correct stop pair and direction. |
| A holiday and an ordinary day of the same weekday | Follow the actual service calendar for each date. |
| Two equally plausible matches or missing evidence | Withhold the comparison and record why. |
| An unchanged control journey | Produce no change warning. |

Report the number of cases in each category, correct warnings, incorrect warnings, missed changes and cases withheld for review. Count withheld confirmed changes among missed changes as well, so withholding everything cannot look successful. Where dated snapshots exist, report the time between first observation of each change and its first affected departure. An observation only establishes when the change was visible to the tester.

Any incorrect or unsupported warning on these examples should block automatic delivery. Inspect every miss before expanding coverage. A clean run is evidence about the tested journeys only. Whether riders want a warning remains an open question.
