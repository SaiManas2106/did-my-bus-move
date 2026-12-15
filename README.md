# Did My Bus Move?

**What happens to the bus you usually catch when the timetable changes?**

The Saturday 06:08 from Kallinge torg moves to 06:00 on 19 December 2026. A rider arriving at the usual time could miss the bus by eight minutes. The announcement applies from Monday 14 December, but this particular change first matters on Saturday.

This independent project by [Sai Manas Masetty](https://github.com/SaiManas2106) has six views in English and Swedish. The **[guided demo](PROPOSAL.md)** walks through a Saturday journey, a reproducible decision, a disputed result and the local monitoring record. The rider pilot shows three checked departures in Blekinge. **[Timetable monitor](MONITOR.md)** tracks new files for three lines and rechecks journeys saved in your browser. **Compare schedules** checks whether your departure still serves both stops. **[Quality review](QUALITY.md)** groups unresolved records and identifies conflicting stops. **[Historical accuracy](validation/boarding/README.md)** tests decisions against published timetables and shows which changes went undetected.

![Three timetable changes in Blekinge, including the eight-minute earlier departure on line 150](examples/English.png)

[Mobile example in Swedish](examples/Svenska.png) · [Historical results](validation/archive/README.md) · [Comparison engine](engine/README.md) · [Card evidence](validation/README.md)

[Guided demo in English](examples/Guided-demo-en.png) · [Swedish phone preview](examples/Guided-demo-sv.png) · [Pilot proposal in both languages](PROPOSAL.md)

## A warning that failed the New Year test

Open **Historical accuracy → New Year test** and select **D1921**. The printed Sunday timetable lists a 22:25 bus from Karlskrona centrum. The dated planner and two national files omit that journey on 1 January. This produced one false warning against the published reference in the [first test of 2,011 new questions](validation/departures/README.md). The app now withholds advice for the disputed trip, including intermediate boardings, alternatives, saved journeys and local previews. The original error stays visible. No notifications are sent.

The [upgraded checker](validation/departures/AUTOMATIC.md) automatically answered **1,930 of 2,011 (95.97%)** on replay, up from 723 (35.95%) after the initial safeguard. It checks stop IDs, stop order and dated evidence for direct travel on six verified archive comparisons. [All 16 disputed questions](validation/departures/RESOLUTION.md) still withhold advice. [Inspect the case in English](examples/New-Year-en.png) · [Granska på svenska](examples/New-Year-sv.png)

On [62 previously unused stop pairs](validation/transferable/README.md) from the same timetables, it answered **883 of 1,005 (87.86%)**. That misses the 95% target overall. Within the operator files it answered 883 of 903 (97.79%). All 102 outside controls remain in the full score. Neither upgraded run produced a false warning or incorrect confirmation against the printed reference. Future releases and actual bus operation remain untested by these comparisons.

Try **D1676 → Check this departure** to follow a 06:09 journey through Nättraby Dalby. The app loads the full line and repeats the check locally. [View in English](examples/Automatic-en.png) · [Visa på svenska](examples/Automatic-sv.png)

For the [earlier 209 holds](validation/scale/README.md#follow-up-on-15-december), separate timetable checks support 158 more answers within Blekingetrafiken. A further 42 relate to a different operator. Nine remain unresolved. The original automated retest still covers 91.38%. The two studies ask different questions and must be reported separately.

## Try it locally

Use Node.js 22.13+, npm and Python 3.11+ available as `python`. The engine uses the standard library. Run these commands from the repository root.

```sh
npm ci
npm run dev
```

Open the loopback address printed by Vite. Startup verifies the included [archive samples](validation/archive/SOURCES.md) and [accuracy evidence](validation/accuracy/SOURCES.md) and builds the comparison reports. No API key or feed download is needed. Stop the local server with Ctrl+C.

### Check a bus and travel day

Select a route and a date from 14 to 20 December, in either order. The card shows the previous time, new time and first affected date. If the selected day has no verified example for that bus, keep your date and open the planner or select a suggested day with evidence. **All days** clears the date filter. The comparison, historical studies and quality review are below the cards.

### Check a departure

Select **Historical accuracy** and search for **T19**. Choose **Recheck this departure** to open the two dated schedules. On line 2 from Karlskrona centrum to Jämjö Parkvägen the old 07:00 disappears. You can see the nearest earlier and later options separately. Change the stops, time or line to investigate another journey.

![The 07:00 no longer appears on line 2. A rider arriving at 07:00 could still catch the 07:13.](examples/Boarding-en.png)

On line 3 a new 07:00 departure appeared while the 07:20 was still available. Search for **T31** to see why a new earlier option alone should never trigger a warning.

### Try the Ronneby test

Open **Historical accuracy → Ronneby → Saturday test** and search for **F15**. The July timetable lists two line 150 departures from Listerby E22 at 06:41. Choose **See the retest** for **G15**. One bus reaches Bergåsa at 07:00. The other passed it at 06:23. Only the first bus can take you there. Click **Recheck this departure** to inspect the archived stops.

The first Saturday run detected **21 of 28 changes**. Checking the order of the stops resolved all seven holds on the same examples, giving **28 of 28 on the retest**. The 28 checks cover 14 July journeys. Every selected minute changed, so this sample cannot measure false warnings.

The Friday tests show what improved. After verifying station names, IDs and stop order, the checker found **33 of 33 changes** and stayed quiet on **33 of 33 unchanged departures**. Before that work it found 14 changes and confirmed 28 unchanged departures. These are retests on the same examples. A school-day exception remains outside the score.

[Study, evidence and limitations](validation/ronneby/README.md) · [English desktop](examples/Ronneby-en.png) · [Swedish phone](examples/Ronneby-sv.png)

### What happened across 12 timetables?

Open **Historical accuracy → 12 timetables**. The [first test](validation/scale/README.md) verified **978 of 2,424 questions (40.35%)** on 68 new stop pairs. Five additional warnings involved an uncertain holiday trip. The separate retest withheld those five and answered **2,215 (91.38%)** with zero observed false warnings or incorrect confirmations. This is below the 95% coverage target. The remaining 209 include [93 questions about missing daytime records](validation/scale/EIGHT.md) on line 8. The dated planner still lists departures.

[English desktop](examples/Scale-en.png) · [Swedish phone](examples/Scale-sv.png) · [Source conflicts](validation/remaining/POLICY.md) · [Pilot-week report](MONITOR.md#read-the-pilot-week-report)

### How did it handle new journeys?

Open **Historical accuracy → Lines 3 and 6**. The [first run](validation/unseen/README.md) correctly answered **280/280 questions on five new stop pairs**. It detected 214 changed minutes and confirmed 66 retained minutes. The 280 questions describe 111 published journeys. The sample uses known dates and routes. The separate line 630 controls had **0/14 first answers** and 14 correct confirmations after checking two stop names against the full route. No false warnings were observed. These results concern timetables.

[See the first results](examples/New-pairs-en.png) · [Check Kylinge in Swedish](examples/New-pairs-sv.png) · [Compare the 18 outstanding cases](validation/remaining/README.md)

### How did it perform on four other lines?

Open **Historical accuracy → Four-line test**. [The study](validation/forward/README.md) contains 467 questions across 18 new line and stop pairs. The original date plan answered **19/467** because 444 comparisons fell on different weekdays. A [date amendment before prediction](validation/forward/AMENDMENT.md) used two Saturdays for lines 3 and 6. The first run on supported dates answered **285/467**. Verifying two stop names raised the [retest](validation/forward/retest.json) to **458/467**. Neither run showed false warnings or incorrect confirmations. The retest reused the sample.

A [separate direction check](validation/remaining/README.md) accounts for the remaining nine line 3 cases on the same questions. Replay **Y209** to see two buses at Spandelstorp at 10:51. The bus at B heads to Bastasjö. The bus at A left Bastasjö six minutes earlier. The complete retest accounts for 467 scheduled minutes. Both earlier scores stay visible.

[See the four-line review](examples/Four-line-test-en.png) · [Swedish phone example](examples/Four-line-test-sv.png)

Choose **Y061** for the Amiralen name check, **Y445** for Gillabro and **Y209** for [two buses at the same minute](validation/forward/SPANDEL.md). Select **Replay both tests** to verify the file and rerun both decisions. The original date selection also has a [separate archive audit](validation/forward/ORIGINAL_DATES.md).

### How did the checker handle Christmas service?

Open **Historical accuracy → Christmas service**. The [new test](validation/holiday26/README.md) includes nine new stop pairs and 430 questions. The checker answered **211 of 281** on the two Blekingetrafiken city routes. It detected 70 of 102 changes and confirmed 141 of 179 retained minutes, with zero observed false warnings or incorrect confirmations. All 149 regional questions stayed open under both operator names. Including them gives **211 of 430** answers. Both coverage figures fall below the 95% goal.

The [scheduled-minute retest](validation/holiday26/TIMETABLE.md) answered **421/430** using verified files. On [line 561](validation/holiday26/REGIONAL.md), 143 boarding minutes change, four remain and two require review. In the demo, select **Review the evidence → Line 561** and compare **X356** (same departure, later arrival) with **X372** (a short journey absent from the planner). The first score and saved-journey alerts are unchanged.

[See the line 561 example](examples/Regional-561-en.png) · [Swedish short-turn example](examples/Regional-561-sv.png)

Try **X025** for a warning, **X026** for a retained departure and **X126** for one of seven airport discrepancies found in a [separate stop review](validation/holiday26/ASSISTED.md). Replay checks the file and reruns the original question. No experimental answers appear in passenger advice.

The [14 December review](validation/holiday26/REVIEW.md) checked all 70 city questions left open. **45 boarding minutes stayed the same and 25 changed.** The seven airport departures still appear with different arrival bays. The planner shows a single leg for the 23 split journeys, including **X262** where the 09:49 disappears. These later findings leave the first score intact. The checker now also withholds advice when an archive name bypasses a stop restriction or a proposed warning contradicts a dated planner listing.

[English desktop](examples/Holiday-study-en.png) · [Swedish phone](examples/Holiday-study-sv.png) · [All holiday results](validation/holiday26/result.json)

### How often did the released checker answer on new stop pairs?

Open **Historical accuracy → New stop pairs**. In the [earlier first test](validation/holdout26/README.md), the checker answered **299 of 388** questions (77.06%). All 299 agreed with the printed schedules. The checker found 224 of 274 changes and confirmed 75 of 114 retained minutes. **Zero false warnings** were observed. It left 50 changes and 39 retained minutes open, missing the 95% coverage target.

The test covers eight corridors and 205 dated timetable columns. Several questions concern the same bus. The two holiday comparisons include only changed minutes. Dates beyond the observation period are scheduled service. No result confirms that a bus ran.

Try **H266** for a City Gross departure, **H001** for an unresolved stop name and **H306** for a journey that spans two records. [Why 89 stayed open](validation/holdout26/OPEN.md) · [English desktop](examples/New-stop-pairs-en.png) · [Swedish phone](examples/New-stop-pairs-sv.png)

### How much did the stop and timetable checks improve?

Choose **Stop pair retest**. The [retest](validation/holdout26/RETEST.md) answered **353 of 388** questions (90.98%) with **zero observed false warnings** and no incorrect quiet decisions. All 299 previous decisions stayed the same. The revised checker found 242 of 274 changes and confirmed 111 of 114 retained minutes. It still needs 16 decisions to meet the 95% target. This round reuses the first test's questions.

Try **H001** for a verified harbour name, **H091** for the Christmas Eve timetable and **H226** for two buses at 07:35 going in different directions. **H306** shows why meeting at the same platform and time cannot establish permission to stay aboard. The operator groups [32 journeys](validation/resolve35/church.md) under individual departures. The [three Monday trips](validation/resolve35/monday.md) match two September service dates in the earlier archives. A [later check of the dated planner](validation/resolve35/PLANNER.md) found the Hanöhus 21:07 on both December Mondays and zero transfers for the journeys through Mörrums kyrka. All 35 remain outside automatic advice. Choose **Review discrepancies** to download the questions for the operator in English or Swedish.

[English desktop](examples/Stop-pair-retest-en.png) · [Swedish phone](examples/Stop-pair-retest-sv.png) · [Stop evidence on additional dates](validation/holdout26/STOPS.md)

### How did the earlier seven-line test perform?

Open **Historical accuracy → Seven lines**. The first run answered **167 of 274** new questions. All 167 decisions agreed with the printed schedules, including 60 warnings. The checker left **30 of 90 changes** and **77 of 184 unchanged times** unanswered. Coverage was **60.95%**, short of the 95% pilot target. A correct answer rate among decisions alone would conceal that gap.

[English results](examples/Seven-lines-en.png) · [Swedish phone](examples/Seven-lines-sv.png) · [Seven-line study and limitations](validation/independent/README.md)

| Comparison | Decisions | Changes detected |
| --- | ---: | ---: |
| Weekday timetable change, 11 → 18 December | 19 / 59 | 2 / 5 |
| Saturday → Boxing Day, 12 → 26 December | 94 / 94 | 36 / 36 |
| Regular Friday → Christmas Day, 18 → 25 December | 26 / 53 | 22 / 49 |
| Regular Fridays, 20 November → 4 December | 28 / 68 | No printed changes |

Try **L043** to check the shift from 17:00 to 17:05 on line 682. Open **L045** to see why a school trip cannot validate a different departure. The four reason links above the comparisons take you to the unanswered cases. Seventy involve stop identification, 22 involve repeat visits on a loop, 14 lack a direct alternative within two hours and one lacks an exact departure in the original file.

The [selection and thresholds](validation/independent/PLAN.md), [printed times](validation/independent/READINGS.md), [weekend date amendment](validation/independent/AMENDMENT.md) and [raw predictions](validation/independent/first.json) were recorded before scoring. The checker compares matching weekdays, so the Saturday test uses the operator’s [Sunday timetable on 26 December](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/). These are schedule comparisons, including future dates. The questions refer to 141 dated timetable columns. Several questions can concern the same bus. The two holiday comparisons cannot establish performance on an ordinary weekend.

### What changed on those same seven lines?

Select **Seven-line retest**. The revised rules gave **266 decisions out of 274 (97.08%)**. They detected 89 of 90 changes, confirmed 177 of 184 retained minutes and gave **zero false warnings**. No earlier decision changed. All five pilot targets pass on these familiar questions. A fresh test is still needed to measure performance beyond them.

- **L009** distinguishes Kylinge väg 121 from S Kylinge. Matching the stops in all 70 previously unidentified cases led to 63 decisions. Seven line 630 questions still conflict with the weekday timetable. **L020** shows both early times and why the checker holds the result.
- **L207 and L218** show when to board and get off on the line 9 loop. All 22 repeated-stop questions now have verified answers.
- **L154** shows the Christmas gap after a 06:37 boarding. The first daytime bus is at 14:47. The checker verifies the holiday schedule without suggesting a replacement. This resolves all 14 original gaps, plus four already counted under stop matching.

The separate [longer-journey test](validation/independent/test_pairs.py) checks 123 further questions on the same grids. It returned 119 correct decisions, four holds and zero false warnings. The [earlier studies](validation/independent/regression.mjs) keep all prior answers across 503 distinct labelled questions and two disputes.

The [eight remaining cases](validation/conflicts/README.md) now include dated evidence from seven national releases and one regional timetable. The archives place a two-minute change on 630 between 11 and 14 December and the 07:32 on 682 during the school break. The operator grids leave the relevant restrictions unclear. The scores are unchanged.

[Full retest and limits](validation/independent/RETEST.md) · [English desktop](examples/Seven-retest-en.png) · [Swedish phone](examples/Seven-retest-sv.png)

### Where the published rules stopped working

Open **Historical accuracy → 120 & 172** or **173, 255 & 256**. Each first test keeps the original printed names and the predictions recorded before scoring. Select **Stop ID retest** to repeat the same questions after checking the stop sequences. The retests measure improvements on familiar cases. They cannot establish accuracy on another line.

| Boarding questions | First decisions | Retest decisions | Changed times detected on retest | Unchanged times confirmed on retest |
| --- | ---: | ---: | ---: | ---: |
| [120 and 172](validation/north/README.md) | 17 / 47 | [41 / 47](validation/north/STOPS.md) | 10 / 15 | 31 / 32 |
| [173, 255 and 256](validation/fresh/README.md) | 33 / 59 | [57 / 59](validation/fresh/STOPS.md) | 24 / 26 | 33 / 33 |

Try **N01** for Brömsebro, **N04** for Holmsjö and **P01** for Bygatan Tving. The match needs a specific operator, line, ordered stop pair and a complete sequence of independently identified stops in both editions. Tving and Tving Bygatan are distinct stops even if a trip serves them at the same minute. No general spelling substitution or minute tolerance applies. [P01 in English](examples/Tving-en.png) · [P01 på svenska](examples/Tving-sv.png)

Choose **N13**. The July timetable gives 08:25 at Rödeby centrum while the archive gives 08:26. The checker still withholds a decision. The retests leave six questions open in the first study and two in the second. Several questions can refer to one bus. [English example](examples/North-en.png) · [Swedish phone](examples/North-sv.png)

The [eight-case investigation](validation/discrepancies/README.md) follows the archived calls across seven editions. In five cases the printed minute coincides with a line 4 arrival that prohibits boarding. The regional departure comes one minute later. **Z18** has two simultaneous departures on line 172, only one of which serves Spjutsbygd. **P19** and **P25** share one line 173 trip. All eight remain unanswered. Open **Check the sources** on a retest case to compare the city and regional PDFs with each dated trip. [Branch evidence](examples/Branches-en.png) · [Swedish phone](examples/Branches-sv.png)

### Two new lines and a ten-minute discrepancy

Open **Historical accuracy → 350 & 370**. The first test answered **9 of 35** questions about 17 published journeys. It detected six of 28 changes and confirmed three of seven unchanged times. Select **Station retest** to see how checking station IDs and the order of stops improved that result to **27 of 35** on the same questions. The retest caught 20 changes and confirmed all seven unchanged times. In a separate November control, the checker correctly stayed quiet on 11 of 30 questions at first and 30 of 30 after the update.

Eight changes remain unresolved. Select **W25** to see one reason. On Friday 17 July 2026 the printed timetable shows a 06:42 departure from Karlshamn. Three national files show 06:32 instead. The ten-minute difference continues at the next three published stops. The app leaves the question open because neither source establishes what actually ran.

[Study and source files](validation/west/README.md) · [English example](examples/West-en.png) · [Swedish phone](examples/West-sv.png)

### Check the Sunday result

Open **Historical accuracy → Sunday** and select **Compare directions · U14**. We fixed the revised rules before scoring the Sunday archive files. The earlier rules caught 25 of 26 changes. The revised rules caught **26 of 26** across 13 July journeys. Both kept quiet on **28 of 28** unchanged checks on two November Sundays.

The service dates and files are new. The route is familiar and 16 of the 26 July requests also appear in the Saturday test. U14 is the only Sunday check where the new direction rule changed the answer. [Study and source files](validation/sunday/README.md) · [English example](examples/Sunday-en.png) · [Swedish phone](examples/Sunday-sv.png)

### Check a night bus or school day

In **Compare schedules**, choose **Holiday service**. A departure at **25:05** means **01:05 the following day**. On the 24 December service date a holiday restriction warrants review. On 25 December four trips match, so the app holds the result. The 31 December entry is unambiguous in both files and boards on 1 January. Expand the direct records to compare IDs.

Choose **School days** for the line 250 departure at 07:24. Both editions list a trip, but the municipal school calendar puts the 27 November service in doubt. The app withholds the result. The extra checks cover six documented holiday dates and this specific school exception. [Calendar evidence and 19 checks](validation/calendar/README.md) · [English example](examples/Calendar-en.png) · [Swedish phone](examples/Calendar-sv.png)

### Check what the engine gets right

The original trip matcher detected **41 of 64 changed departure minutes** on six city lines. Checking the boarding time across all trips detected **59 of 64** on the same data. The five unresolved cases remain in the denominator. Select **Inspect gaps** to see why the app cannot promise a through ride on line 5.

On two fresh regional lines the checker found **5 of 16** changes. It found **15 of 16 on a retest** after we verified two shortened stop names against the stops in both editions. The separate stability check kept 35 of 36 unchanged departures quiet, held one and raised no false warnings.

Open **Historical accuracy → New tests** for the [Karlshamn evaluation](validation/extension/README.md). The first run could not answer any of the 25 questions. After checking station names across editions, the app detected **1 of 12 changes** and correctly confirmed **6 of 13 retained departures**. Of the 18 cases still under review, 11 need evidence that riders can [stay on the bus](engine/THROUGH.md) when a trip ends and another starts. The first runs and retests use the same cases. These results cannot establish network-wide accuracy.

**Try case S19.** In **Karlshamn · Retest**, select **Review split journeys** and search for **S19**. The July 07:05 went from Karlshamn toward Mörrum. A December bus still appears at 07:05, but it finishes its journey there. The app checks whether anyone can board at that minute. It also explains why the full ride remains unconfirmed. Expand **Compare the printed times** to inspect the two December options and the source records.

The [11-case investigation](validation/continuity/README.md) found eight missing boarding minutes, three remaining and three one-minute differences between printed and archived times. Both national comparisons reproduced these findings. The study keeps the original scores intact. [Desktop example](examples/Split-en.png) · [Swedish phone example](examples/Split-sv.png)

The [other seven held journeys](validation/continuity/OTHER.md) include six cases where line 2 ends just as line 1 starts at City Gross. The archive requires five minutes for an ordinary transfer. Search for **City Gross** to review them, or **S25** to see a printed departure where the archive rules out boarding.

In **S16**, the 15:04 on line 2 reaches City Gross at 15:27. Changing to the 15:32 on line 1 leaves the required five minutes and gets you to Karlshamn at 15:42. We found [28 later transfer options across 17 cases](validation/continuity/CONNECTIONS.md). All 17 original cases remain open. The [rule for staying aboard](engine/THROUGH.md) requires explicit permission at every link, including journeys split across three or more trip records.

![Historical evaluation with separate counts for detections, wrong decisions and unresolved journeys](examples/Boarding-accuracy-en.png)

[All four samples and limitations](validation/boarding/README.md) · [Frozen plan](validation/boarding/PLAN.md) · [Original study](validation/accuracy/README.md) · [Swedish phone example](examples/Boarding-accuracy-sv.png)

### Watch for new timetable files

In **Archive replay**, expand **Recovery test**. The monitor recorded 386 checks over 113 days and 18 hours of simulated time, survived 56 restarts and skipped 30 duplicate checks. It withheld advice in all 70 cases with uncertain evidence. A separate forced exit tested recovery from an interrupted database update. [Test method](validation/endurance/README.md) · [English example](examples/Recovery-en.png) · [Swedish phone](examples/Recovery-sv.png)

Select **Timetable monitor** for an offline replay. It compares two archived editions for the same seven service dates. Try **Find time changes by stop** and select Karlskrona Kungsplan. Among 105 changed visits to this stop, 51 departures moved earlier and 54 moved later. The version dates and the days passengers travel are separate.

Expand **Archive checks · Line 150** to follow [seven December archive files](validation/releases/README.md) for one travel date. The time at Kungsplan moved from 06:42 to 06:41 while the times at both ends stayed the same. The monitor held two files whose internal dates disagreed with their names, then resumed from the last accepted edition.

![Timetable monitor with seven service dates and a line 150 change at an intermediate stop](examples/Monitor-en.png)

To run automatic checks on this computer, use the commands below after installing the dependencies. The monitor contacts the public Trafiklab archive and its version endpoint. No API key is needed. The archive can lag the newest release. The dashboard identifies that gap.

```sh
npm run build
npm run monitor
```

Open [local checks](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en) while the process runs. Stop it with Ctrl+C. The default interval is six hours. The first file establishes a baseline. No alerts are sent. [Monitoring guide and limits](MONITOR.md) · [Swedish phone example](examples/Monitor-sv.png)

Expand [Publication timing](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en#publication) for the actual check history and a downloadable record. `npm run monitor:lag` reads the existing checkpoint without contacting the source. It separates checks before and after the timetable transition in Stockholm. A gap between observations cannot establish an exact upload time.

Open the [pilot week](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en#transition) to see all nine date and route combinations from 14 to 20 December. A file can match the entire schedule in advance without providing any evidence on the day of travel. Each row distinguishes same-day checks before departure, later checks and gaps. Download the English or Swedish summary, or run `npm run monitor:assessment` to read the same assessment locally. These checks cannot confirm that a vehicle ran.

For a read-only review against the Stockholm clock, run `python -X utf8 -m monitor transition --review --text`. It distinguishes an upcoming journey from a missed check and shows whether the next expected check could arrive too late. An estimate is no evidence that the monitor was running.

### Follow a departure on this computer

The [pilot week](http://127.0.0.1:5187/?view=monitor&mode=local&lang=en#transition) checks the nine dated departure and arrival pairs on lines 600, 150 and 1. It separates matches in the stored edition from current observations on the service date, including checks before departure. Use `npm run monitor:transition` to read the existing database offline. Earlier versions did not capture individual journeys. See [monitoring and limits](MONITOR.md) for missing evidence, gaps and first-weekend checks.

In the monitor's **Archive replay**, open **Compare schedules → Check a departure**. Select line **150**, **14 December**, **Karlskrona Kungsplan → Karlskrona centrum** and **06:42**. Select **Save journey → View saved journeys**. The replay shows 06:41 and 07:42 as other departures. On the same trip, the 05:45 from Kallinge torg still appears. The stop where you board matters.

![Saved departures on line 150 with different results at two stops](examples/Saved-en.png)

[How saved journeys work](MONITOR.md#saved-journeys) · [Swedish phone example](examples/Saved-sv.png)

### Preview an alert

In **Timetable monitor → Archive replay**, choose **Try an alert with line 150** in a browser with no saved journeys. If you saved the 06:42 above, choose **Preview a timetable alert** on its card. Try a repeat check, restore the original time or simulate an uncertain file. Each scenario starts from the same archived change. Delivery is disabled.

![A draft for the missing 06:42 with two other departures and an expiry time](examples/Notice-en.png)

[How the preview works](MONITOR.md#alert-preview) · [Swedish phone](examples/Notice-sv.png)

### Investigate a timetable discrepancy

For disagreements between published timetables and archive records, open [the line 173 review](http://127.0.0.1:5187/?view=accuracy&lang=en&study=fresh&run=retest&review=1&case=P19) with the local monitor running. In the static app, select **Historical accuracy → 173, 255 & 256 → Stop ID retest → Review discrepancies**. P19 and P25 show two stops on one trip. Each printed boarding minute is one minute later than the corresponding archive record. Inspect the pages, explain the difference or confirm the discrepancy, then download a brief or a local backup. [Review instructions](QUALITY.md#review-printed-boarding-times) · [English](examples/Review-en.png) · [Svenska](examples/Review-sv.png)

Select **Quality review**. Three line 150 records agree on the departure and arrival, yet two call at Silleboda and the third calls at Rosenholm at 06:37. Select **600** to see how one missing day in a file can make 44 trips appear new. Check the original trip IDs, record a decision and export the evidence. Passenger cards stay separate from the review.

![Review queue showing the two conflicting stops on line 150](examples/Quality-en.png)

[One-minute walkthrough and safeguards](QUALITY.md) · [Swedish phone example](examples/Quality-sv.png) · [Independent PDF comparison](validation/first_departures/README.md)

### Try the automated comparison

1. Select **Compare schedules**, then line **600**. The first entry in the time changes shows the 05:30 departure at Ronneby Resecentrum moving to 05:28. Expand it to compare arrivals and departures at each stop.
2. Change the data selector to **December 2026 · 3 and 10 Dec files**. Select **Needs review** and **600**. Forty-four records now need review. The earlier file lacks that line on 7 December. Calling all 44 trips new would mislead the reader.
3. Switch to **October 2024** to examine an earlier release. The files supported six of twelve published examples. The [evaluation](validation/archive/README.md) includes every missed example.

![Desktop schedule review with search, filters and before-and-after time comparisons](examples/Compare-en.png)

[Swedish mobile comparison](examples/Compare-sv.png) · [Compare your own two GTFS files](engine/README.md)

### A 30-second walkthrough

1. Select **150** and **Sunday 20 December**. The bus leaves Kallinge torg at 06:00, eight minutes earlier than before. The first affected day is Saturday 19 December. Sunday is the selected travel date.
2. Open **Share** and copy the summary. It keeps both dates so the recipient can tell when the change starts and which day you chose. If the dates coincide, the message shows the date once.
3. Switch to **Monday 14 December**. The network timetable starts on Monday, but the pilot has no verified Monday change for that departure. Select **Open trip planner** to check other journeys with the operator.

### Reading the results

- **Route and date** narrow the list to dated examples checked for 14–20 December 2026. An empty result says the pilot could not verify a matching change. Other services may be running.
- **Sources** explains the checks for each card. **Check trip** opens the official journey planner. Enter the stops, travel date and a time just before departure.
- **Preview alert** shows a sample message. No notifications are scheduled. **Share** copies a summary or a link. A local link requires the same computer and running server. A summary includes public source links.
- After 20 December in Stockholm the page and shared summaries identify this release as an archive. Always consult the operator for current travel.

The interface reads precomputed comparisons and can open a local JSON report in memory. The Python comparison engine runs offline. Only the optional monitor contacts the public timetable sources. Its database stays outside the web build. Saved review decisions and evidence notes stay in browser storage, tied to that report. You can export or clear them. There are no accounts, location requests, subscriptions, analytics or live vehicle data. External links lead to third-party sites. This project has no affiliation with Blekingetrafiken.

## What the pilot demonstrates

The announcement and dated planner searches together answer six questions for each journey. The [evidence table](validation/README.md) documents how each answer was scored.

| Check | Result on the fixed December examples |
| --- | --- |
| Facts stated directly in the operator announcement | 9 of 18 |
| Facts available after simple date and time arithmetic | 12 of 18 |
| Facts matched by the pilot using both sources | 18 of 18 |
| Dated journeys matching the documented planner observations | 9 of 9 |
| Cases correctly left unverified | 7 of 7 |

The planner supplied the extra evidence. This comparison concerns the text of one notice and three selected trips. The tests replay the same underlying observations used to create the cards. They can detect regressions, but cannot establish demand, comprehension, adoption or whether an alert would have prevented a missed trip.

**Why restrict the dates?** Four [additional planner searches](validation/README.md#checking-the-risk-of-extrapolating-beyond-the-pilot) showed how a weekday-only rule would get two holiday cases wrong. The weekend 05:16 appears on Christmas Friday, while the usual weekday 05:28 is absent from Christmas Eve results.

## Where the times came from

Checked on 12 December 2026. [Blekingetrafiken’s announcement](https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/) sets the general start to Monday 14 December. The [operator’s search page](https://www.blekingetrafiken.se/reseinformation/sok-resa/) links to the [journey planner](https://www.etiscloud.net/blekingeRP/querypage_adv.aspx). The following were dated searches there. Times are scheduled and local. These searches can be repeated while the dates remain available.

| Route and search | Earlier evidence | First new service checked |
| --- | --- | --- |
| 150 · Kallinge torg → Bergåsa station · search at 05:50 | Sat 12 Dec, 06:08–06:51 | Sat 19 and Sun 20 Dec, 06:00–06:43 on both. The notice confirms both weekend days. |
| 600 · Ronneby Resecentrum → Kungsplan Karlskrona centrum · search at 05:20 | Fri 11 Dec, 05:30–06:01 scheduled | Mon 14 Dec, 05:28–05:59. The same departure and arrival appear on 15–18 Dec. No matching 05:28 trip appeared on 19–20 Dec. |
| 1 · Lyckeby Slottsbacken → Saltö Karlskrona · search at 05:05 | The operator calls this an additional journey | Sat 19 and Sun 20 Dec, 05:16–05:48. The later morning departures also appear. |

The [PDF library](https://www.blekingetrafiken.se/reseinformation/tidtabeller/) and the planner differ. The [600 PDF](https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_600_260810_270613_Tillganglig.pdf) dated 8 December still shows 05:30 on weekdays. The [line 1 PDF](https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_1_260810_270613_Tillganglig.pdf) dated 17 June omits the new 05:16. The [150 PDF](https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_150_260810_270613_Tillganglig.pdf) illustrates the eight-minute change at Fanjunkarevägen, a different stop. The cards use the dated planner results where they agree with the announcement. The card sources also link to rolling GTFS Sweden 3 samples from Länstrafik, which may show other dates later.

These are selected trips during ordinary service. Check [Christmas and New Year exceptions](https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/) and the planner before travel. No guarantee of actual arrivals or connections is implied.

## Development and checks

```sh
npm run check
```

This runs Node and Python tests, a [synthetic challenge](validation/challenge/README.md), a comparison of the passenger times against GTFS, historical replays, strict TypeScript checking, a production build and Playwright against a local preview on port 4175. The default browser is installed Chrome. To use Playwright-managed Chromium or WebKit, install the engine and set `BROWSER_CHANNEL` to `chromium` or `webkit`. Edge is supported with `msedge`. The following PowerShell commands select WebKit.

```powershell
npx playwright install webkit
$env:BROWSER_CHANNEL = 'webkit'
npm run check
```

- `npm run holdout26` checks the two timetable readings, all 388 frozen first-run predictions and the separate stop pair retest. `npm run conflicts` reproduces the [eight source reviews](validation/conflicts/README.md) for the seven-line retest. Both run during development startup and production builds.
- `npm run independent` reproduces all 274 predictions and scores in both the first test and the retest. `npm run discrepancies` checks the eight unresolved boarding minutes against seven archive files. Both run before development startup and production builds. After building, `npm run boarding:audit` checks the frozen source digests, repeats both sets of predictions in both archive row orders and rejects regressions in previous studies.
- `npm run forward` checks the four-line study and the stop retest. `npm run holiday26` checks the original Christmas study, line 561 and the separate timetable retest. `npm run monitor:opportunities` reads local observation windows without fetching data.
- `npm run north` and `npm run fresh` reproduce the [northern](validation/north/README.md) and [line 173](validation/fresh/README.md) first tests and separate stop ID retests during startup and builds. `npm run readiness` checks the existing production output against an independent build and the approved file inventory. [What the audit checks](validation/readiness/README.md). The full check includes all three.
- `npm run benchmark` runs the offline comparison without a browser. The [evidence fixtures](validation/evidence.mjs) are separate from the [typed timetable records](src/schedule.ts).
- `npm run accuracy` reproduces the [original study](validation/accuracy/README.md). `npm run boarding` replays the [boarding check](validation/boarding/README.md) for all 159 labelled examples and two disputed records. `npm run extension` reproduces the [regional retest and 25 Karlshamn cases](validation/extension/README.md). All three run before development and production builds. They reject changes to the archived inputs, labels or recorded results.
- `npm run continuity` compares the [11 split journeys](validation/continuity/README.md) on two pairs of editions and checks all 36 printed journeys against the frozen evidence. It also runs before development and production builds. Rechecking the original national and regional archive files is a separate, optional source audit.
- `npm run west` verifies the [two new lines](validation/west/README.md) before development and production builds. `npm run endurance` runs the [monitor recovery tests](validation/endurance/README.md) as part of `npm run check`. Both work offline.
- `npm run ronneby` reproduces the [Friday and Saturday checks](validation/ronneby/README.md). `npm run sunday` compares the two [direction rules](validation/sunday/README.md). `npm run calendar` verifies the [dated service examples](validation/calendar/README.md). `npm run releases` replays the [December archive sequence](validation/releases/README.md) through the local monitor. All four run offline during development startup and production builds.
- `npm run build` writes the static site to `dist/`. `npm run preview` serves the build on loopback. `npm run test:browser` checks the latest build, including mobile widths, keyboard navigation, archived and unknown dates, copy fallback, browser history and automated axe checks. Automated checks provide partial accessibility coverage.
- [GitHub Actions](.github/workflows/check.yml) runs the full check in Chromium and repeats the browser tests in WebKit against the same build. The repository has no publish step. Optional hosting headers are defined in [vercel.json](vercel.json) and applied to the test preview. No hosting account or API key is required.
- Local runs use local links. A future public build can supply its root HTTPS origin as `VITE_PUBLIC_ORIGIN` for copied links. Leave this unset for local tests. The copied URL contains only the origin, language, optional checked date and public card ID.
- To update the case study, verify dated results first, record the observations separately, then update the checked dates, records, translated copy and fixtures. Retain the December examples as historical evidence. Re-run checks before changing coverage.

The earlier [first-departure check](validation/first_departures/README.md) compared six pairs of printed journeys with archived schedules. Eight of twelve dated journeys agreed on both times. All four differences involved line 5 and remain in the regression suite. The original boarding study spans eleven lines. The studies cannot establish a network-wide false-warning rate or whether passengers want proactive warnings.
