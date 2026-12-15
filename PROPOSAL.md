# Hinner jag med min vanliga buss?

**Förslag till Blekingetrafiken från Sai Manas Masetty** · 15 december 2026 · [English](#will-i-catch-my-usual-bus)

På lördag den 19 december går bussen på linje 150 från Kallinge torg kl. **06:00 i stället för 06:08**. Resenären behöver få veta vilken dag ändringen gäller för den egna resan. Jag har byggt en fristående prototyp som jämför avgången mellan två hållplatser på två valda datum.

**Kan vi granska två resor tillsammans under 20 minuter?**

1. **X126, Ronneby.** Reseplaneraren visar avgången kl. 12:44 den 26 december och ankomst vid läge C. I den tryckta tabellen saknas stoppet. Vilken uppgift gäller?
2. **X262, Karlshamn.** Reseplaneraren visar en direktresa trots att resan är uppdelad i två poster vid Stora vägen. Vilken uppgift i trafikdata visar att resenären kan sitta kvar?

[Linje 561](examples/Regional-561-sv.png) · [Fyra linjer](examples/Four-line-test-sv.png) · [Se demon på svenska](examples/Guided-demo-sv.png) · [Granska resorna](validation/holiday26/REVIEW.md) · [Reseplaneraren](https://www.blekingetrafiken.se/reseinformation/sok-resa/)

I det första jultestet gav prototypen besked i **211 av 430 fall**. Alla 70 varningar och 141 besked om oförändrad avgångstid stämde med jämförelseunderlaget. 219 frågor blev obesvarade. Den senare granskningen av 70 stadsbussresor ingår inte i resultatet. Testet gäller planerad trafik.

Jag föreslår ett internt försök på linje 1 och 150 vid ett kommande tidtabellsskifte. Vi bestämmer resorna i förväg och jämför med era svar. Inga resenärer får meddelanden. Jag behöver inga kunduppgifter eller inloggningar. Vid ett felaktigt besked pausar vi försöket och utreder orsaken.

En separat [kontroll av jultidtabellen](validation/holiday26/TIMETABLE.md) gav 421 svar på samma 430 frågor. Nio fall är fortfarande oklara. På [fyra andra linjer](validation/forward/README.md) gav kontrollen först 285 svar av 467 på jämförbara datum. Efter kontroll av två hållplatsnamn gav omtestet 458 svar. En ny prövning med resor som valts i förväg behövs.

Jag granskade sedan de [18 återstående frågorna](validation/remaining/README.md). Nio gäller bussar som går åt olika håll samma minut. Kontrollen av färdriktningen gav svar på alla nio. Sju flygplatsturer och två frågor om en korttur kräver fortfarande besked från operatören.

I ett [nytt test på linje 3 och 6](validation/unseen/README.md) stämde alla 280 svar med tidtabellen för 111 turer. I ett separat kontrollprov på linje 630 saknades först 14 svar. Efter kontroll av hållplatsnamnen kunde alla 14 tider bekräftas. [Se ett exempel](examples/New-pairs-sv.png).

I ett [större test med 12 tidtabeller](validation/scale/README.md) kunde jag verifiera 978 av 2 424 svar i första körningen och 2 215 (91,38 %) i ett omtest. Separat granskning gav stöd för ytterligare 158 svar, varav 93 gäller [linje 8](validation/scale/RECOVERY.md). Fyra arkivutgåvor saknade dagtrafik den 19 december. Reseplaneraren visade alla 47 utvalda turer.

I [nyårstestet](validation/departures/README.md) fick jag **en falsk varning av 724 svar på 2 011 nya frågor**. Den tillgänglighetsanpassade söndagstidtabellen visar [22:25 på linje 5](examples/New-Year-sv.png) från Karlskrona centrum. Resan saknas i reseplaneraren för den 1 januari. Hur ska anmärkning S tolkas den dagen?

Prototypen avstår nu från råd om [alla 16 omstridda fall](validation/departures/RESOLUTION.md). Efter förbättringarna ökade antalet automatiska svar på samma frågor från 723 till 1 930 (95,97 %). På [62 nya hållplatspar](validation/transferable/README.md) i samma tidtabeller besvarade den 883 av 1 005 frågor (87,86 %). Det är under målet på 95 %. Begränsat till Blekingetrafikens filer blev resultatet 883 av 903 (97,79 %).

Alla svar i båda de nya testerna stämde med de tryckta tidtabellerna. Jag föreslår att vi provar en ny tidtabellsperiod internt och granskar eventuella avvikelser tillsammans innan vi överväger användning för resenärer.

## Will I catch my usual bus?

**An independent proposal by [Sai Manas Masetty](https://github.com/SaiManas2106)** · 15 December 2026

A passenger reaching Kallinge torg for the usual Saturday 06:08 on line 150 could be eight minutes late on 19 December. The new bus leaves at **06:00**. My prototype checks the rider’s boarding stop, destination and travel day, so they can see which journey changes and when.

**Could we spend 20 minutes reviewing two examples with someone who works on timetable data?**

| Journey | Question for Blekingetrafiken |
| --- | --- |
| [X126 · Ronneby](validation/holiday26/AIRPORT.md) | The planner lists the 12:44 and arrival at bay C. The grid omits that stop. Can passengers alight there on 26 December? |
| [X262 · Karlshamn](validation/holiday26/SPLIT.md) | Which field confirms that a rider can stay aboard across the two trip records at Stora vägen? |

### A small internal trial

1. Choose one upcoming timetable change on lines 1 and 150. Agree on the travel dates and list of journeys in advance, including holidays and unchanged services.
2. Run locally with public files. Save the predictions before comparing them with a separate operator review. No customer data, credentials, passenger messages or integration are needed.
3. Return a breakdown of warnings, correct confirmations, unanswered questions and errors by line. Pause on any incorrect advice. Proposed targets are **zero false warnings**, at least **95% coverage** of all agreed questions and at least **99% correct answers** among decisions. Review the evidence together before considering any passenger use.

The [first Christmas test](validation/holiday26/README.md) answered **211/430**. The 70 warnings and 141 unchanged boarding minutes agreed with the reference. The other 219 were unanswered. The [later review](validation/holiday26/REVIEW.md) accounts for 70 city questions separately. These comparisons concern published schedules. They cannot establish actual bus operation or future accuracy.

### What the follow-up found

The [Christmas timetable retest](validation/holiday26/TIMETABLE.md) answered 421/430 using the same sample. Seven airport cases and two questions on one short regional journey are still disputed. A [four-line evaluation](validation/forward/README.md) answered 19/467 on the original dates because the engine requires the same weekday. We documented an amendment before prediction. On comparable dates the first run answered 285/467 and the stop-name retest answered 458/467. We observed no false warnings against the printed reference. The proposed trial would measure performance on new journeys.

I then reviewed [18 outstanding questions](validation/remaining/README.md). Checking the stop order of two buses at the same minute resolved [nine Spandelstorp cases](examples/Direction-sv.png). The remaining seven airport questions and two questions on one short regional service still need operator input. The [airport example](examples/Airport-en.png) shows what a passenger could miss when the boarding minute stays the same.

In a [new test on lines 3 and 6](validation/unseen/README.md), all 280 answers matched the timetable across 111 trips. The [first run](examples/New-pairs-en.png) left all 14 supplementary controls on line 630 unanswered. Checking stop names separately confirmed those 14 retained minutes. I would like to repeat the test on routes and dates selected with your team.

A [larger test across 12 timetables](validation/scale/README.md) produced 978 verified answers to 2,424 questions. A retest verified 2,215 answers (91.38%). Separate timetable checks supported another 158, including 93 for [line 8](validation/scale/RECOVERY.md). Four archive editions omit daytime service on 19 December. Your planner listed all 47 selected journeys.

### A warning I would like to check with you

The [New Year test](validation/departures/README.md) produced **one false warning among 724 answers to 2,011 new questions**. The accessible Sunday timetable includes the [22:25 from Karlskrona centrum on line 5](examples/New-Year-en.png). The planner omits it on 1 January. How does note S apply on New Year's Day?

The prototype now withholds advice in [all 16 disputed cases](validation/departures/RESOLUTION.md). Automatic answers on the same questions increased from 723 to 1,930 (95.97%). On [62 new stop pairs](validation/transferable/README.md) from the same timetables, it answered 883 of 1,005 questions (87.86%). That misses the 95% target. Within Blekingetrafiken’s files it answered 883 of 903 (97.79%).

Every answer in both upgraded tests agreed with the printed timetables. I propose testing a new timetable period internally and reviewing any discrepancies together before considering passenger use.

### Walk through the prototype

[Line 561](examples/Regional-561-en.png) · [Four-line review](examples/Four-line-test-en.png) · [Preview in English](examples/Guided-demo-en.png) · [Swedish phone preview](examples/Guided-demo-sv.png) · [Run locally](README.md#try-it-locally)

After starting the local app, open **Guided demo** or add `?view=demo&lang=en&step=story` to the local address. Follow the Saturday departure, replay one decision, inspect the two journeys and check whether local observations were recorded before travel. Only the local monitor can show private observations. The source is public and the prototype is independent of Blekingetrafiken.
