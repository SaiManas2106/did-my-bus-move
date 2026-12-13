import type { Language } from './schedule.ts'

export function accuracyText(lang: Language) {
  const en = lang === 'en'
  return {
    title: en ? 'Historical accuracy' : 'Historisk träffsäkerhet',
    intro: en ? 'Could you still catch the bus at your usual minute? We checked the comparison engine against Blekingetrafiken’s published timetables.'
      : 'Kunde du ta bussen samma minut som förut? Vi kontrollerade jämförelserna mot Blekingetrafikens publicerade tidtabeller.',
    transition: en ? 'Timetable change' : 'Tidtabellsskifte',
    boarding: en ? 'Boarding time' : 'Påstigningstid',
    latest: en ? 'New tests' : 'Nya tester',
    changeFirst: en ? 'Change · First test' : 'Skifte · Första testet',
    changeRetest: en ? 'Change · Retest' : 'Skifte · Omtest',
    stableFirst: en ? 'Control · First test' : 'Kontroll · Första testet',
    stableRetest: en ? 'Control · Retest' : 'Kontroll · Omtest',
    saturday: en ? 'Saturday test' : 'Lördagstest',
    saturdayRetest: en ? 'Saturday retest' : 'Lördag · Omtest',
    saveRetest: en ? 'Download Saturday retest' : 'Hämta lördagens omtest',
    saturdayDay: en ? 'Saturday' : 'Lördag',
    sunday: en ? 'Sunday' : 'Söndag',
    holdout26: en ? 'New stop pairs' : 'Nya hållplatspar',
    holdoutIntro: en ? 'Could you still board at the same minute? We checked 388 questions against published timetables, including future dates. Each stop pair was new to our tests on that line.'
      : 'Går det fortfarande att stiga på samma minut? Vi kontrollerade 388 frågor mot publicerade tidtabeller, även för kommande datum. Varje hållplatspar var nytt i våra tester på den linjen.',
    holdoutWeekday: en ? 'Monday change' : 'Måndagsskifte',
    holdoutEve: en ? 'Christmas Eve' : 'Julafton',
    holdoutJanuary: en ? 'Epiphany' : 'Trettondagen',
    holdoutControl: en ? 'Two Wednesdays' : 'Två onsdagar',
    holdoutWeekdayHint: en ? 'Line 2 in Sölvesborg. The Monday timetable changes on 14 December. The 05:23 from Nogersunds hamn becomes 05:15 in the printed grid.'
      : 'Linje 2 i Sölvesborg. Måndagstidtabellen ändras den 14 december. Avgången från Nogersunds hamn flyttas från 05.23 till 05.15 i tidtabellen.',
    holdoutEveHint: en ? 'Lines 1 and 3 in Sölvesborg follow Saturday service on Christmas Eve, with no night buses. A timetable dated 10 December is newer than both archives. That could explain some differences.'
      : 'Linje 1 och 3 i Sölvesborg kör lördagstrafik på julafton utan nattbussar. En tidtabell daterad den 10 december är nyare än båda arkivfilerna. Det kan förklara vissa skillnader.',
    holdoutJanuaryHint: en ? 'Line 2 in Karlshamn. Both dates are Wednesdays. On 6 January 2027 the operator runs Sunday service. The cutoff applies to boarding, so a trip from 22:50 to 23:04 qualifies.'
      : 'Linje 2 i Karlshamn. Båda dagarna är onsdagar. Den 6 januari 2027 gäller söndagstrafik. Tidsgränsen gäller påstigning, så turen från 22.50 till 23.04 ingår.',
    holdoutControlHint: en ? 'Two ordinary Wednesdays on Ronneby line 2 and regional lines 433, 434 and 681. The printed times are unchanged. Any warning here is a false alarm.'
      : 'Två vanliga onsdagar på linje 2 i Ronneby och regionlinjerna 433, 434 och 681. De tryckta tiderna är oförändrade. Varje varning här är ett falsklarm.',
    methodHoldout: en ? 'Two automated readings of the same operator timetables were reconciled before the test. The published checker received the archives, operator, line, printed stops, old departure minute and travel dates. We saved its answers before scoring. A time counts as retained only if an eligible direct trip still leaves at that minute. Unanswered questions reduce coverage. Accuracy counts decisions only.'
      : 'Två automatiska avläsningar av samma tidtabeller jämfördes och stämdes av före testet. Den publicerade kontrollen fick arkivfilerna, trafikföretaget, linjen, tryckta hållplatsnamn, tidigare avgångstid och resdatum. Vi sparade svaren före poängsättning. Tiden räknas som kvar bara om en tillåten direktresa fortfarande går den minuten. Obesvarade frågor minskar täckningen. Träffsäkerheten gäller bara lämnade besked.',
    independent: en ? 'Seven lines' : 'Sju linjer',
    independentTitle: en ? 'Boarding time accuracy' : 'Träffsäkerhet för avgångstider',
    independentIntro: en ? 'We tested the published checker on new stop pairs. These are scheduled journeys, including future dates. A correct answer means agreement with the printed timetable.'
      : 'Vi testade den publicerade kontrollen på nya hållplatspar. Testet gäller planerade resor, även på framtida datum. Ett rätt svar innebär att beskedet stämmer med den tryckta tidtabellen.',
    independentRetestIntro: en ? 'We tested the revised rules on the same questions. A correct answer means agreement with the printed timetable. The study does not measure what actually ran.'
      : 'Vi testade de ändrade reglerna på samma frågor. Rätt svar innebär att beskedet stämmer med den tryckta tidtabellen. Testet mäter inte vilka turer som faktiskt kördes.',
    holdoutRetest: en ? 'Stop pair retest' : 'Omtest av hållplatspar',
    holdoutRevised: en ? 'We used these cases to improve stop identification, check route direction and examine holiday service. This retest uses the same questions as the first run.'
      : 'Vi använde dessa fall för att bättre identifiera hållplatser, kontrollera riktningen och granska helgtrafiken. Omtestet använder samma frågor som det första testet.',
    methodHoldoutRetest: en ? 'Both files must agree on stop IDs and order. The Christmas Eve check requires the full Saturday pattern for the selected corridor. Three Monday departures lack a matching original trip. Two records meeting at Mörrums kyrka cannot establish permission to stay aboard. Unresolved cases reduce coverage. Accuracy counts decisions only.'
      : 'Hållplats-id och ordning måste stämma i båda filerna. På julafton kontrolleras hela lördagstrafiken på sträckan. Tre måndagsavgångar saknar en motsvarande ursprunglig tur. Att två turer möts vid Mörrums kyrka bekräftar inte att du får sitta kvar. Obesvarade frågor minskar täckningen. Träffsäkerheten gäller bara lämnade besked.',
    saveHoldoutRetest: en ? 'Download stop pair retest' : 'Hämta omtestet av hållplatspar',
    independentRetest: en ? 'Seven-line retest' : 'Omtest av sju linjer',
    independentLocked: en ? 'We saved these answers before scoring. The retest shows what changed after we reviewed the gaps.'
      : 'Vi sparade svaren före poängsättningen. Omtestet visar vad som ändrades efter granskningen.',
    independentRevised: en ? 'We used the first results to improve stop matching, loop journeys and holiday checks. Only the first test used unseen questions.'
      : 'Vi använde de första resultaten för att förbättra kontrollen av hållplatser, slingor och helgtrafik. Bara första testet använde nya frågor.',
    methodRevised: en ? 'The questions, travel dates and printed times are unchanged. Stop names need matching IDs and stop order in both files. A loop can only confirm a departure when both schedules agree on the visits and boarding rules. Outside the two-hour window, only the checked Christmas Day timetables on lines 500 and 630 can establish a change. We suggest no replacement in these cases. Unresolved questions reduce coverage. Accuracy counts decisions only.'
      : 'Frågor, resdatum och tryckta tider är oförändrade. Namn kräver samma hållplats-id och ordning i båda filerna. En slinga kan bara bekräfta en avgång när båda filerna styrker besöken och villkoren för påstigning. Utanför tvåtimmarsgränsen kan bara de kontrollerade tidtabellerna på juldagen för linjerna 500 och 630 visa en ändring. Då föreslår vi ingen ersättningsavgång. Obesvarade frågor minskar täckningen. Träffsäkerheten gäller bara lämnade besked.',
    saveRevised: en ? 'Download seven-line retest' : 'Hämta omtestet av sju linjer',
    saveIndependent: en ? 'Download four comparisons' : 'Hämta fyra jämförelser',
    independentChange: en ? 'Weekday change' : 'Vardagsskifte',
    independentWeekend: en ? 'Boxing Day' : 'Annandagen',
    independentHoliday: en ? 'Christmas Day' : 'Juldagen',
    independentControl: en ? 'Two Fridays' : 'Två fredagar',
    independentChangeHint: en ? 'The two Fridays span the 14 December change. Check the dated footnotes on lines 630 and 682.'
      : 'Tidtabellen ändras den 14 december mellan de två fredagarna. Kontrollera de daterade fotnoterna för linjerna 630 och 682.',
    independentWeekendHint: en ? 'Two Saturdays on Ronneby line 1. On 26 December the operator specifies Sunday service. Before scoring, we moved the second date from 20 to 26 December because the checker compares matching weekdays.'
      : 'Två lördagar på linje 1 i Ronneby. Den 26 december gäller söndagstrafik. Före utvärderingen flyttade vi det andra datumet från 20 till 26 december eftersom kontrollen jämför samma veckodag.',
    independentHolidayHint: en ? 'Both dates are Fridays. Christmas Day follows Sunday service with night buses. This test covers daytime only.'
      : 'Båda dagarna är fredagar. På juldagen gäller söndagstrafik med nattbussar. Testet gäller endast dagtrafik.',
    independentControlHint: en ? 'Two ordinary Fridays with the same printed timetable. Each warning here is a false alarm.'
      : 'Två vanliga fredagar med samma tryckta tidtabell. Varje varning här är ett falsklarm.',
    methodIndependent: en ? 'We fixed the selection rules, then recorded the printed times, then saved predictions before scoring. The checker received only the operator, line, stops, old minute and travel dates. Several lines appeared in earlier work. The questions are new. A missing or held answer reduces coverage. Accuracy counts only decisions.'
      : 'Vi bestämde urvalet, noterade de tryckta tiderna och sparade svaren före poängsättning. Kontrollen fick bara operatör, linje, hållplatser, tidigare avgångstid och resdatum. Flera linjer ingick i tidigare arbete. Frågorna är nya. Obesvarade frågor minskar täckningen. Träffsäkerheten beräknas bara för lämnade besked.',
    freshChange: en ? 'New comparison' : 'Ny jämförelse',
    freshControl: en ? 'Same timetable' : 'Samma tidtabell',
    freshChangeHint: en ? 'We set the selection rules and recorded the printed times before scoring the archive predictions. Unanswered questions count in the total.'
      : 'Vi bestämde urvalet och noterade tidtabellens tider före utvärderingen. Obesvarade frågor ingår i summan.',
    freshControlHint: en ? 'The printed times stayed the same. A warning here would be a false alarm.'
      : 'De tryckta tiderna var oförändrade. En varning här vore ett falsklarm.',
    methodFresh: en ? 'These lines were outside the earlier boarding tests. The first test used the published stop rules. The retest added a check for Tving Bygatan. Each question concerns a boarding minute and the same bus can appear more than once. The November timetable appears in both comparisons.'
      : 'De här linjerna ingick inte i de tidigare påstigningstesterna. Det första testet använde de publicerade reglerna för hållplatser. I omtestet lade vi till en kontroll av Tving Bygatan. Varje fråga gäller en avgångstid. Samma buss kan förekomma flera gånger. Båda jämförelserna använder novembertidtabellen.',
    freshRevised: en ? 'Same questions after checking Tving Bygatan on line 173. The separate stop Tving has its own ID. Only the first test uses unseen questions.'
      : 'Samma frågor efter kontroll av Tving Bygatan på linje 173. Hållplatsen Tving har ett eget id. Endast det första testet gäller nya frågor.',
    tvingHint: en ? 'Two boarding times on one trip remain unresolved. The printed time is one minute later at both stops.'
      : 'Två avgångstider på en och samma tur är fortfarande oklara. Den tryckta tiden är en minut senare vid båda hållplatserna.',
    northRevised: en ? 'We rechecked the same questions after verifying Brömsebro and Holmsjö against the stop IDs and order on each route. This is a retest on known cases.'
      : 'Vi prövade samma frågor igen efter kontroll av hållplats-id och ordningsföljd för Brömsebro och Holmsjö på varje linje. Det här är ett omtest av kända fall.',
    northRetest: en ? 'Stop ID retest' : 'Omtest med hållplats-id',
    northHint: en ? 'An exact boarding time is still required. A nearby departure does not confirm the printed time.' : 'En exakt avgångstid krävs fortfarande. En närliggande avgång bekräftar inte den tryckta tiden.',
    northChange: en ? 'New routes' : 'Nya linjer',
    northControl: en ? 'Same timetable' : 'Samma tidtabell',
    northDates: en ? ['31 Jul – 20 Nov 2026','20 Nov – 4 Dec 2026'] : ['31 juli – 20 nov 2026','20 nov – 4 dec 2026'],
    northChangeHint: en ? 'We tested the published rules on two new lines. Across both lines, 12 questions have an unrecognised stop name and five have a one-minute discrepancy.'
      : 'Vi testade de publicerade reglerna på två nya linjer. Totalt har 12 frågor ett okänt hållplatsnamn och fem har en minuts tidsskillnad.',
    northControlHint: en ? 'All 24 printed times stayed the same. A warning here would be a false alarm. An unanswered question still counts in the total.'
      : 'Alla 24 tryckta tider var oförändrade. En varning här vore ett falsklarm. Även obesvarade frågor ingår i summan.',
    methodNorth: en ? 'We recorded weekday departures from 05:00 to 22:59 for four stop pairs in both directions where available. We saved the predictions before scoring. The checker received only the operator, line, printed stops, old minute and service dates. Each question covers a boarding. Several can refer to the same bus.'
      : 'Vi noterade vardagsavgångar från 05:00 till 22:59 för fyra hållplatspar i båda riktningarna där det fanns trafik. Vi sparade svaren före bedömningen. Kontrollen fick bara operatör, linje, tryckta hållplatser, tidigare avgångstid och resdagar. Flera frågor kan gälla samma buss.',
    saveNorth: en ? 'Download both tests' : 'Hämta båda testerna',
    westChange: en ? 'Festival to regular' : 'Från festival till vardag',
    westControl: en ? 'November control' : 'Novemberkontroll',
    westFirst: en ? 'First test' : 'Första testet',
    westRetest: en ? 'Station retest' : 'Omtest av stationer',
    westLocked: en ? 'Original checker with the printed stop names. We recorded these decisions before checking station IDs.'
      : 'Första kontrollen med de tryckta hållplatsnamnen. Beskeden sparades innan vi kontrollerade hållplats-ID.',
    westRevised: en ? 'Same questions after verifying station names, IDs and stop order in both editions. Keep the two scores separate.'
      : 'Samma frågor efter kontroll av stationsnamn, ID och hållplatsordning i båda filerna. Redovisa resultaten var för sig.',
    westDates: en ? ['17 Jul – 13 Nov 2026','13 – 20 Nov 2026'] : ['17 juli – 13 nov 2026','13 – 20 nov 2026'],
    saveWest: en ? 'Download both route samples' : 'Hämta båda linjeurvalen',
    westChangeHint: en ? 'Across both lines, 35 questions cover 17 printed journeys. After the festival, 28 departure times changed and seven stayed the same.'
      : 'Totalt för båda linjerna gäller de 35 frågorna 17 turer i tidtabellen. Efter festivalen ändrades 28 avgångstider och sju var kvar.',
    westControlHint: en ? 'All 30 boarding times stayed in the printed timetable across 16 journeys. A warning here would be a false alarm.'
      : 'Alla 30 påstigningstider för 16 turer fanns kvar i den tryckta tidtabellen. En varning här vore ett falsklarm.',
    methodWest: en ? 'We recorded the published Friday times before running the checker. For each stop pair we chose the first eligible direct departure at or after 06, 07, 09, 12, 15, 17 and 20, before 23:00. We counted each time once per pair. Several pairs can refer to the same bus. Missing stops and unresolved cases stay in the totals.'
      : 'Vi noterade fredagens tider i de tryckta tidtabellerna före testet. För varje hållplatspar valde vi första möjliga direktavgång från kl. 06, 07, 09, 12, 15, 17 och 20, före kl. 23. Varje tid räknas en gång per hållplatspar. Flera par kan avse samma buss. Saknade hållplatser och olösta fall ingår i resultatet.',
    sundayChange: en ? 'Sunday change' : 'Söndag · Skifte',
    sundayControl: en ? 'Sunday control' : 'Söndag · Kontroll',
    sundayDates: en ? ['12 Jul – 15 Nov 2026','15 – 22 Nov 2026'] : ['12 juli – 15 nov 2026','15 – 22 nov 2026'],
    saveSunday: en ? 'Download both Sunday samples' : 'Hämta båda söndagsurvalen',
    directionRules: en ? 'Direction check' : 'Riktningskontroll',
    earlierRules: en ? 'Earlier rules' : 'Tidigare regler',
    currentRules: en ? 'Current rules' : 'Nuvarande regler',
    priorDirection: en ? 'Earlier direction rules' : 'Tidigare riktningskontroll',
    detectedChanges: en ? 'Changes detected' : 'Upptäckta ändringar',
    quietControls: en ? 'Correctly left unchanged' : 'Rätt besked om oförändrad tid',
    sundayChangeHint: en ? 'We compared the July festival timetable with regular Sunday service in November.'
      : 'Vi jämförde tidtabellen under festivalen i juli med den ordinarie söndagstrafiken i november.',
    sundayControlHint: en ? 'Both November Sundays use the same timetable. This sample checks for false warnings.'
      : 'De två söndagarna i november har samma tidtabell. Här kontrolleras risken för falska varningar.',
    journeyCount: (total:number,n:number) => en ? 'The '+total+' checks cover '+n+' journeys.'
      : 'De '+total+' kontrollerna gäller '+n+' turer.',
    overlap: (count:number,total:number) => en
      ? 'In '+count+' of '+total+' checks, the stops, direction and old departure time also appeared in the July Saturday test.'
      : 'I '+count+' av '+total+' kontroller förekom samma hållplatser, riktning och tidigare avgångstid även i lördagstestet för juli.',
    repeatedRequest: en ? 'Same stops and time as in the July Saturday test' : 'Samma hållplatser och tid som i lördagstestet för juli',
    inspectDirections: en ? 'Compare directions' : 'Jämför riktningar',
    methodSunday: en ? 'We tested the earlier and current direction rules on the same Sunday departures. We fixed the revised rules before checking these archive records. The service dates and files are new, but the line, stops and printed timetables were also used on Saturday. Keep the two days’ results separate.'
      : 'Vi testade tidigare och nuvarande regler för färdriktning på samma söndagsavgångar. Vi fastställde de nya reglerna innan vi granskade arkivfilerna. Resdagar och filer är nya, men linjen, hållplatserna och tidtabellerna användes även i lördagstestet. Håll isär resultaten för de två dagarna.',
    sundaySelection: en ? 'We selected the first eligible departure per stop pair from 06, 08, 11, 14, 16, 19 and 21, before 23:00. In July, no departure from Ronneby or Listerby towards Karlskrona qualified from 21:00. Each journey appears at two boarding stops. No alerts were sent.'
      : 'Vi valde den första möjliga avgången per hållplatspar från kl. 06, 08, 11, 14, 16, 19 och 21, före kl. 23. I juli fanns ingen sådan avgång från Ronneby eller Listerby mot Karlskrona från kl. 21. Varje tur förekommer vid två påstigningshållplatser. Inga varningar skickades.',
    saturdayDates: en ? '11 Jul – 14 Nov 2026' : '11 juli – 14 nov 2026',
    saturdayHint: en ? 'The first test held seven cases at Listerby E22. Two departures shared a minute in opposite directions. The Saturday retest shows the revised decisions separately.'
      : 'I första testet fick sju fall vid Listerby E22 inget besked. Två turer i motsatta riktningar hade samma avgångstid. De nya resultaten visas separat i lördagens omtest.',
    saturdayRetestHint: en ? 'We retested the same 28 cases after checking the order of stops. The first test found 21 changes. The retest resolved the other seven at Listerby. It adds no new journeys.'
      : 'Vi testade samma 28 fall igen efter kontroll av hållplatsernas ordning. Första testet hittade 21 ändringar. Omtestet hittade de övriga sju i Listerby. Inga nya resor tillkom.',
    methodSaturday: en ? 'The first test used rules fixed before reading the Saturday records. The retest used the same examples after the direction change. We checked the first departure from 06, 08, 11, 14, 16, 19 and 21, before 23:00. The 28 checks cover 14 journeys in July. Every selected minute changed, so this sample cannot measure false warnings.'
      : 'Reglerna för första testet fastställdes innan vi läste lördagens turer. Omtestet använde samma exempel efter ändringen av riktningskontrollen. Vi kontrollerade första avgången från kl. 06, 08, 11, 14, 16, 19 och 21, före kl. 23. De 28 kontrollerna gäller 14 turer i juli. Alla valda tider ändrades, så urvalet kan inte mäta falska varningar.',
    ronnebyChange: en ? '10 Jul – 20 Nov 2026' : '10 juli – 20 nov 2026',
    ronnebyStable: en ? '13 – 20 Nov 2026' : '13 – 20 nov 2026',
    changeFirstHint: en ? 'The first test compares the Tosia festival timetable in July with regular Friday service in November. The original results stay separate from the retest.'
      : 'Första testet jämför tidtabellen under Tosia i juli med den vanliga fredagstrafiken i november. Det första resultatet redovisas separat från omtestet.',
    changeRetestHint: en ? 'We checked the same July and November departures again after verifying stop names against stop IDs. The retest adds no new journeys to the sample.'
      : 'Vi kontrollerade samma avgångar i juli och november igen efter att ha jämfört hållplatsnamnen med hållplats-ID. Omtestet tillför inga nya resor.',
    stableFirstHint: en ? 'Both Fridays in November use the same published timetable. This first check looks for false warnings. Its results are separate from the timetable change.'
      : 'Samma tidtabell gäller båda fredagarna i november. Den första kontrollen söker efter falska varningar och redovisas separat från tidtabellsskiftet.',
    stableRetestHint: en ? 'We repeated the November control after verifying stop names against stop IDs. Compare these results with the first control without adding the counts together.'
      : 'Vi upprepade novemberkontrollen efter att ha jämfört hållplatsnamnen med hållplats-ID. Jämför med första kontrollen utan att summera resultaten.',
    saveRonneby: en ? 'Download Ronneby' : 'Hämta Ronneby',
    methodRonneby: en ? 'For each stop pair we checked the first eligible departure at or after 06, 07, 09, 12, 15, 17 and 20, before 23:00. We counted each departure once per pair. Two pairs on line 150 can describe the same bus. A time is kept if the same line serves both stops in order at that boarding minute. Each retest repeats the original cases. Keep the four results separate.'
      : 'För varje hållplatspar kontrollerade vi den första möjliga avgången från kl. 06, 07, 09, 12, 15, 17 och 20, före kl. 23. Varje avgång räknades en gång per hållplatspar. Två par på linje 150 kan gälla samma buss. Tiden räknas som kvar om samma linje trafikerar båda hållplatserna i rätt ordning vid samma avgångsminut. Omtesten gäller samma fall. Håll isär de fyra resultaten.',
    calendarTitle: en ? 'School calendar check · Unscored' : 'Kontroll av skoldagar · Utanför resultatet',
    calendarNote: en ? 'The timetable marks this as a school-day departure. Ronneby lists 27 November as a teacher training day. Both Friday archives list the trip, but they cannot confirm whether the bus ran.'
      : 'Enligt tidtabellen går turen på skoldagar. Ronneby anger 27 november som studiedag. Turen finns i arkivet för båda fredagarna, men uppgifterna kan inte bekräfta om bussen körde.',
    calendarLink: en ? 'Ronneby school calendar' : 'Läsårstider i Ronneby',
    directRecords: en ? 'Matching direct records' : 'Matchande direktturer',
    firstTown: en ? 'Karlshamn · First test' : 'Karlshamn · Första testet',
    stations: en ? 'Karlshamn · Retest' : 'Karlshamn · Omtest',
    regional: en ? 'Retest · 122, 154' : 'Omtest · 122, 154',
    firstTownHint: en ? 'All 25 queries lacked a verified name on at least one date. The station names changed across the archive and printed schedules. This is the original test.'
      : 'För alla 25 avgångar saknades ett bekräftat namn minst en dag. Stationsnamnen skiljde sig åt mellan arkivet och tidtabellerna. Här visas det första testet.',
    stationsHint: en ? 'After verifying the station names, the checker could decide 7 of the same 25 cases. Eleven journeys cross a boundary between trip records. The files cannot confirm a through ride.'
      : 'Efter namnkontrollen fick 7 av samma 25 avgångar besked. Elva resor är uppdelade på flera turer. Filerna bekräftar inte att du kan sitta kvar.',
    regionalHint: en ? 'The first test found 5 of 16 changes. After checking six stops in order on Hasslö, the retest found 15. One late trip still needs review. This sample has no unchanged times.'
      : 'Första testet hittade 5 av 16 ändringar. Efter kontroll av sex hållplatser i följd på Hasslö hittade omtestet 15. En sen avgång behöver granskas. Urvalet saknar oförändrade tider.',
    compareFirst: en ? 'See the first test' : 'Visa första testet',
    compareLater: en ? 'See the retest' : 'Visa omtestet',
    saveNew: en ? 'Download the new tests' : 'Hämta de nya testerna',
    splitFilter: en ? 'Review split journeys' : 'Granska uppdelade resor',
    clockDifferences: en ? 'PDF and archive differ' : 'PDF och arkiv skiljer sig',
    exportSplits: en ? 'All 11 reviews' : 'Alla 11 granskningar',
    stopSummary:(count:number,absent:number,different:number)=>en
      ? 'Of '+count+' split journeys, '+absent+' no longer have a departure at the old time. Printed and archived times differ in '+different+' cases.'
      : 'För '+absent+' av '+count+' uppdelade resor saknas den gamla avgångstiden vid påstigningshållplatsen. Tiderna i PDF och arkiv skiljer sig för '+different+'.',
    winter: en ? '17 Jul – 11 Dec 2026' : '17 juli – 11 dec 2026',
    methodNew: en ? 'The first test used the original names. The retest checked the same printed departures after a study of stop IDs and ordered neighbouring stops. These results are separate. Do not add them together.'
      : 'Första testet använde de ursprungliga namnen. Omtestet gällde samma avgångar efter kontroll av hållplats-ID och intilliggande hållplatser i rätt ordning. Resultaten ska hållas isär.',
    pairing: en ? 'Original trip pairing' : 'Ursprunglig turmatchning',
    methods: en ? 'Evaluation method' : 'Utvärderingsmetod',
    holdout: en ? 'Retest · 7, 8, 123' : 'Omtest · 7, 8, 123',
    verification: en ? 'New lines · 122, 154' : 'Nya linjer · 122, 154',
    prior: (n:number,total:number) => en ? 'Trip pairing detected '+n+' of '+total+' changes.'
      : 'Turmatchningen hittade '+n+' av '+total+' ändringar.',
    heldGap: en ? 'Five line 5 journeys meet another trip at Dalby. The archive cannot confirm that riders can stay aboard.'
      : 'Fem turer på linje 5 möter en annan tur vid Dalby. Arkivet bekräftar inte att resenären kan sitta kvar.',
    retestHint: en ? 'The first test found 2 of 12 changes. We then verified the name Kvarnen on line 123 and ran the same cases again.'
      : 'Första testet hittade 2 av 12 ändringar. Vi kontrollerade namnet Kvarnen på linje 123 och körde samma test igen.',
    verificationHint: en ? 'We tested the revised rules on two more lines. All 16 times changed, so this sample cannot measure false warnings. The stops for ten departures on line 154 could not be verified.'
      : 'Vi testade de ändrade reglerna på två nya linjer. Alla 16 tider ändrades, så urvalet kan inte mäta falska varningar. Hållplatsparen för tio avgångar på linje 154 kunde inte bekräftas.',
    approach: en ? 'The boarding check looks for the same direct departure across the entire line. A change requires a clear alternative within two hours. Times on either side are separate options. A missing printed clock is excluded only from the first-departure count.'
      : 'Kontrollen söker efter samma direktavgång på hela linjen. För att visa en ändring krävs ett tydligt alternativ inom två timmar. Tiderna före och efter är separata alternativ. Saknade tider i tidtabellen utesluts bara från jämförelsen av första avgångar.',
    saveAll: en ? 'Download all four samples' : 'Hämta alla fyra urval',
    options: en ? 'Nearby departures' : 'Närliggande avgångar',
    listed: en ? 'Still listed' : 'Finns kvar',
    unlisted: en ? 'None listed' : 'Ingen angiven',
    mapped: en ? 'Archive stop' : 'Hållplats i arkivet',
    stopIds: en ? 'Stop IDs' : 'Hållplats-ID',
    sourceReport: en ? 'Explore these schedules' : 'Utforska tidtabellerna',
    recheck: en ? 'Recheck this departure' : 'Kontrollera avgången igen',
    manual: en ? 'Try the longer names' : 'Prova de längre namnen',
    horn: en ? 'After the test, the stop lists pointed to Hasslö Horn kyrka and Hasslö Näsvägen. You can try these names separately. The original score stays unchanged.'
      : 'Efter testet pekade hållplatslistorna på Hasslö Horn kyrka och Hasslö Näsvägen. Du kan prova de här namnen separat. Testresultatet ändras inte.',
    methodGuide: en ? 'Evaluation, sources and first results' : 'Utvärdering, källor och första resultat',
    control: en ? 'Stability check' : 'Stabilitetskontroll',
    dates: en ? ['31 Jul – 14 Aug 2026', '14 Aug – 11 Dec 2026'] : ['31 juli – 14 aug 2026', '14 aug – 11 dec 2026'],
    sample: en ? 'Choose a comparison' : 'Välj jämförelse',
    route: en ? 'Line' : 'Linje',
    all: en ? 'All lines' : 'Alla linjer',
    coverage: en ? 'Departures with a decision' : 'Avgångar med besked',
    found: (hits:number,total:number,open:number) => en
      ? 'Detected '+hits+' of '+total+' changes. Changes without a decision · '+open
      : 'Upptäckte '+hits+' av '+total+' ändringar. Ändringar utan besked · '+open,
    quiet: (n:number,total:number) => en
      ? 'Correctly left '+n+' of '+total+' unchanged times alone.'
      : 'Gav rätt besked för '+n+' av '+total+' oförändrade tider.',
    changed: en ? 'Minute changed' : 'Ändrad avgångstid',
    retained: en ? 'Minute kept' : 'Samma avgångstid',
    outcomes: {
      hit: en ? 'Detected' : 'Upptäckt',
      correctQuiet: en ? 'Correctly quiet' : 'Rätt utan varning',
      falseWarning: en ? 'False warning' : 'Falsk varning',
      miss: en ? 'Wrongly quiet' : 'Fel utan varning',
      held: en ? 'Held for review' : 'För granskning',
      missing: en ? 'Unavailable' : 'Underlag saknas',
      disputed: en ? 'Disputed' : 'Omtvistad',
    } as Record<string,string>,
    falseWarnings: en ? 'False warnings' : 'Falska varningar',
    noSample: en ? 'No examples in this sample' : 'Inga sådana exempel i urvalet',
    excluded: en ? 'Disputed readings excluded' : 'Omtvistade tider utanför resultatet',
    controlHint: en ? 'Both Fridays use the same published weekday timetable. This separate check tests for false warnings only.'
      : 'Samma publicerade vardagstidtabell gäller båda fredagarna. Här kontrolleras bara risken för falska varningar.',
    routeGap: en ? 'All 11 unavailable departures are on line 5. Six use a different stop name and five run beyond the end of one archived trip.'
      : 'Alla 11 avgångar som saknar underlag finns på linje 5. Sex har ett annat hållplatsnamn och fem fortsätter förbi turens slut i arkivet.',
    seeGaps: en ? 'Inspect gaps' : 'Visa luckor',
    method: en ? 'How to read the results' : 'Så tolkar du resultatet',
    caveat: en ? 'This sample measures scheduled times. It cannot establish actual operations, vehicle identity or the accuracy of other timetable changes.'
      : 'Urvalet gäller planerade tider. Det visar inte hur bussarna körde, om det var samma fordon eller hur bra andra tidtabellsskiften hanteras.',
    methodDetails: en ? 'We recorded the first eligible departure in each direction at or after 07, 09, 12, 15, 17 and 20 before running the engine. A minute is kept if any new listing serves the same line and ordered stops at that minute. A miss means the engine stayed quiet about a change. Held and unavailable cases reduce coverage. No alerts were sent.'
      : 'Före körningen noterade vi den första möjliga avgången i varje riktning från kl. 07, 09, 12, 15, 17 och 20. Tiden räknas som kvar om någon ny tur på linjen går samma minut mellan samma hållplatser i rätt ordning. En miss innebär att en ändring fick beskedet oförändrad. Oklara turer och saknat underlag minskar täckningen. Inga varningar skickades.',
    firstMatches: en ? 'first departures agreed between the archive and the printed timetables across both dates. This separate check does not identify a replacement bus.'
      : 'första avgångar stämde mellan arkivet och tidtabellerna för de två datumen. Den separata kontrollen visar inte vilken buss som ersätter en annan.',
    plan: en ? 'Frozen evaluation plan' : 'Fastställd utvärderingsplan',
    save: en ? 'Download both samples' : 'Hämta båda urvalen',
    inspect: en ? 'Departure evidence' : 'Underlag per avgång',
    result: en ? 'Filter by outcome' : 'Filtrera efter resultat',
    any: en ? 'All outcomes' : 'Alla resultat',
    query: en ? 'Stop, time or case ID' : 'Hållplats, tid eller ID',
    empty: en ? 'No departure matches these filters.' : 'Ingen avgång matchar filtren.',
    clear: en ? 'Clear filters' : 'Rensa filter',
    old: en ? 'Old departure' : 'Tidigare avgång',
    paired: en ? 'Engine pairing' : 'Matchad avgång',
    printed: en ? 'Timetable' : 'Tidtabell',
    pdf: en ? 'Open timetable' : 'Öppna tidtabell',
    page: en ? 'p.' : 's.',
    after: en ? 'First departure from' : 'Första avgång från',
    archive: en ? 'GTFS archive' : 'GTFS-arkiv',
    none: en ? 'No match' : 'Ingen träff',
    next: en ? 'Next departure' : 'Nästa avgång',
    permalink: en ? 'Open this case' : 'Öppna detta fall',
    previous: en ? 'Previous departure' : 'Föregående avgång',
    detail: en ? 'Record details' : 'Uppgifter om turen',
    record: en ? 'Trip IDs' : 'Tur-ID',
    anchor: en ? 'Matching old records' : 'Matchande äldre turer',
    count: en ? 'New records at the old minute' : 'Nya turer på den gamla tiden',
    editions: en ? 'Archive versions' : 'Arkivversioner',
    problem: en ? 'The evaluation could not be loaded. Reload to try again.' : 'Utvärderingen kunde inte laddas. Ladda om sidan för att försöka igen.',
    loading: en ? 'Loading the evaluation…' : 'Laddar utvärderingen…',
    disputed: en ? 'The 02:20 listings disagree at Uranvägen. Hours above 23 belong to the following morning. Neither reading counts toward the result.'
      : 'Turerna kl. 02:20 har olika tider vid Uranvägen. Timmar över 23 avser nästa morgon. Ingen av tiderna ingår i resultatet.',
    reasons: {
      review: en ? 'The engine could not choose a unique counterpart. No change was inferred.' : 'Jämförelsen gav ingen entydig matchning. Ändringen är därför obekräftad.',
      multiple: en ? 'Several archived journeys match the old departure. A unique pairing would be unsafe.' : 'Flera turer i arkivet matchar den gamla avgången. Det går inte att välja en entydig tur.',
      shift: en ? 'The paired journey leaves this stop at a different time. The first available option may be another journey.' : 'Den matchade turen avgår från hållplatsen vid en annan tid. Den första möjliga avgången kan vara en annan tur.',
      same: en ? 'The paired journey keeps this boarding minute even if other times changed.' : 'Den matchade turen avgår samma minut här även om andra tider har ändrats.',
      removed: en ? 'The engine marked the old trip as removed. That alone cannot prove a cancellation.' : 'Turen saknar en motsvarighet. Det räcker inte för att bekräfta en inställd avgång.',
      no_anchor: en ? 'No single eligible trip matched the printed departure and both stops.' : 'Ingen enskild tur matchade både den angivna tiden och hållplatserna.',
      repeated: en ? 'A stop occurs more than once.' : 'En hållplats förekommer flera gånger.',
      stop_id: en ? 'The stop identifiers could not be confirmed.' : 'Hållplatsernas ID kunde inte bekräftas.',
      no_segment: en ? 'The paired trip lacks a confirmed direct journey between these stops.' : 'Den matchade turen saknar en bekräftad direktresa mellan hållplatserna.',
    } as Record<string,string>,
    dalby: en ? 'The archive lists Nättraby Dalby at this minute. The PDF says Dalby. An alias needs independent confirmation.' : 'Arkivet anger Nättraby Dalby vid den här tiden. I tidtabellen står Dalby. Namnkopplingen behöver bekräftas.',
    beyond: en ? 'The archived trip at this minute ends at Nättraby Dalby. The PDF continues to Nättraby hörnet. We did not assume a connection.' : 'Turen i arkivet slutar vid Nättraby Dalby. I tidtabellen fortsätter den till Nättraby hörnet. Vi antar inget byte.',
    earlier: en ? 'An earlier option appears at 07:00. The 07:20 is still listed on page 30, so an alert about its disappearance would be wrong.' : 'En tidigare tur finns kl. 07:00. Avgången kl. 07:20 finns kvar på sidan 30 och ska därför inte ge någon varning.',
  }
}
