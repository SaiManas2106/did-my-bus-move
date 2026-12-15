import { useLayoutEffect, useRef, useState } from 'react'
import { ArrowDown, ArrowRight, ChevronDown, FileUp, GitCompareArrows, Search, ClipboardCheck } from 'lucide-react'
import { QualityReview } from './QualityReview.tsx'
import { BoardingCheck } from './BoardingCheck.tsx'
// Load the verifier with this view. Picking a private file must never trigger
// a request, even for an application script served by our own preview.
import {candidate,prepareAutomatic,type AutomaticChecker} from './automatic.ts'
import { qualityText } from './qualityText.ts'
import { clock } from './reviews.ts'
import { monitorReport, parseMonitor } from './monitor.ts'
import './quality.css'
import { dateLabel, type Language } from './schedule.ts'
import { parseReport, type ScheduleReport, type Kind, type Reason, type ReportRow, type Side } from './report.ts'

const newYear=['newyear1','newyear2','newyear4','newyear5','newyear175','newyear362'] as const
const studies = [...newYear,'summer','city','extra','stable','regional','karlshamn','ronneby','november','saturday',
  'sunday','sundays','school','holiday','west','westcontrol','north','northcontrol','fresh','freshcontrol',
  'independent','independentweekend','independentholiday','independentcontrol',
  'holdoutweekday','holdouteve','holdoutjanuary','holdoutcontrol'] as const
const archives = ['revision', 'december', 'october', 'launch', ...studies] as const
const isStudy = (source:Source) => studies.some(id=>id===source)
type Archive = typeof archives[number]
type Source = Archive | 'file' | 'monitor'
type RowFilter = 'times' | 'stops' | 'one' | 'review' | 'same' | 'all'
const filters: RowFilter[] = ['times','one','stops','review','same','all']
const categories: Record<Kind, RowFilter> = {
  earlier:'times', later:'times', changed:'times', added:'one', removed:'one',
  stop_pattern:'stops', review:'review', unchanged:'same',
}

const labels = {
  en: {
    title:'Compare schedules', subtitle:'Review planned bus journeys, stop by stop. These comparisons are for analysis only. Check the operator’s planner before travelling.',
    region:'Schedule analysis', file:'Open report', input:'Choose a comparison', local:'Local report',
    help:'Open a JSON report from the comparison engine, up to 32 MB. The file stays in this tab.',
    loading:'Reading schedules…', error:'This report could not be opened. Check the file format and size, or select a built-in comparison.',
    revisions:{
      ronneby:'10 July to 20 November 2026 · Ronneby · 150, 250',
      november:'13 to 20 November 2026 · Ronneby · 150, 250',
      saturday:'11 July to 14 November 2026 · Saturday · 150',
      sunday:'12 July to 15 November 2026 · Sunday · 150',
      sundays:'15 to 22 November 2026 · Sunday control · 150',
      holdoutweekday:'7 to 14 December 2026 · Sölvesborg · 2',
      holdouteve:'17 to 24 December 2026 · Christmas Eve · 1, 3',
      holdoutjanuary:'16 December 2026 to 6 January 2027 · Karlshamn · 2',
      holdoutcontrol:'2 to 9 December 2026 · Control · 2, 433, 434, 681',
      newyear1:'17 to 31 December 2026 · New Year · 1',
      newyear2:'17 to 31 December 2026 · New Year · 2',
      newyear4:'18 Dec 2026 to 1 Jan 2027 · New Year · 4',
      newyear5:'18 Dec 2026 to 1 Jan 2027 · New Year · 5',
      newyear175:'16 Dec 2026 to 13 Jan 2027 · Control · 175',
      newyear362:'16 Dec 2026 to 13 Jan 2027 · Control · 362',
      independent:'11 to 18 December 2026 · Weekday change · 630, 682',
      independentweekend:'12 to 26 December 2026 · Boxing Day · 1',
      independentholiday:'18 to 25 December 2026 · Christmas Day · 500, 630',
      independentcontrol:'20 November to 4 December 2026 · Control · 9, 320, 635',
      fresh:'31 July to 20 November 2026 · Line 173',
      freshcontrol:'20 November to 4 December 2026 · Control · 173, 255, 256',
      north:'31 July to 20 November 2026 · Lines 120, 172',
      northcontrol:'20 November to 4 December 2026 · Control · 120, 172',
      west:'17 July to 13 November 2026 · Lines 350, 370',
      westcontrol:'13 to 20 November 2026 · Control · 350, 370',
      school:'20 and 27 November 2026 · School days · 250',
      holiday:'Dec 2026 and Jan 2027 · Holiday service · 1, 150, 600',
      regional:'July to August 2026 · 122, 154', karlshamn:'July to December 2026 · Karlshamn · 1, 2, 600',
      summer:'July to August 2026 · 1, 5, 6', city:'July to August 2026 · 2, 3, 4',
      extra:'July to August 2026 · 7, 8, 123', stable:'August to December 2026 · 2, 3, 4',
      revision:'December 2026 · 10 Dec file', december:'December 2026 · 3 and 10 Dec files',
      october:'October 2024 · 9 and 17 Oct files', launch:'October 2024 · 9 and 21 Oct files',
    },
    notes:{
      ronneby:'The 9 July and 19 November archive files cover the Tosia festival on 10 July and regular service on 20 November.',
      november:'The 12 and 19 November archive files cover 13 and 20 November. Both Fridays share a published timetable.',
      saturday:'Two Saturday schedules for line 150. Buses in opposite directions can leave at the same minute.',
      sunday:'Two Sunday schedules on line 150. At Listerby, use the order of the stops to check the direction.',
      sundays:'Two November Sundays in the same timetable. This comparison checks for false warnings.',
      holdoutweekday:'Two Mondays in Sölvesborg. The early line 2 departure has a dated footnote.',
      holdouteve:'Sölvesborg lines 1 and 3. Saturday daytime service applies on Christmas Eve.',
      holdoutjanuary:'Karlshamn line 2. Compare an ordinary Wednesday with Sunday service on 6 January.',
      holdoutcontrol:'Two Wednesdays before the change. The printed line 2 questions cover Ronneby.',
      independent:'Published schedules across the December change. Check the dated weekday footnotes.',
      independentweekend:'Saturday and Boxing Day. The printed test uses line 1 in Ronneby. Other towns may share the number.',
      independentholiday:'Ordinary Friday and Christmas Day. The test uses daytime Sunday service on the holiday.',
      independentcontrol:'Two Fridays on the same printed schedule, including the hospital loop on line 9.',
      fresh:'Two Fridays on line 173. Inspect the printed stops and the trips through Rödeby.',
      freshcontrol:'Two Fridays in the same timetable on lines 173, 255 and 256.',
      north:'A festival Friday and a regular Friday. Check line changes at Rödeby and the printed regional stop names.',
      northcontrol:'Two Fridays in the same timetable. Some printed times cannot be verified in the archive.',
      west:'Festival Friday and a regular Friday. Check the boarding stop and direction on lines 350 and 370.',
      westcontrol:'Two November Fridays with the same printed times. Check whether each departure still serves both stops.',
      school:'The school calendar and the archived 07:24 trip from Bräkne Hoby need separate checks.',
      holiday:'Both editions cover the same selected service dates. A departure after midnight can belong to the previous service day.',
      regional:'Line 154 uses the longer stop names Hasslö Horn kyrka and Hasslö Näsvägen. The original test is preserved.',
      karlshamn:'The archive renamed Karlshamn station to Karlshamn Resecentrum. The check verifies the stop ID and the order of stops on both dates.',
      summer:'Festival and regular Fridays. A trip ending at Dalby may continue in print. Check both stops before drawing conclusions.',
      city:'Compare the two Fridays. On line 3 an earlier option appears while the 07:20 from Karlskrona centrum remains.',
      extra:'Additional lines evaluated against the 30 July and 13 August archive editions.',
      stable:'Both dates share a published weekday timetable. The archived stop sequences can still differ.',
      monitor:'Successive releases compared on identical service dates. Inspect evidence before using a time.',
      revision:'Both dates use the 10 December file. Line 600 shows an earlier trip. Several line 150 records share one departure time.',
      december:'The 3 December file has a gap on line 600. Compare it with the 10 December file to see why those journeys need review.',
      october:'Before the timetable change, the files supported 6 of 12 published examples. A matching time in both files cannot rule out a change.',
      launch:'The file dated 21 October still supported 6 of the 12 examples. It cannot establish when riders first saw a change.',
      file:'Imported data. The file’s contents and origin have not been independently verified.',
    },
    group:{times:'Time changes', one:'One side only', stops:'Stop changes', review:'Needs review', same:'Same in files', all:'All records'},
    kind:{
      earlier:'Earlier', later:'Later', changed:'Other times', stop_pattern:'Stops or access',
      added:'Later schedule only', removed:'Earlier schedule only', review:'Needs review', unchanged:'Same in files',
    },
    reasons:{
      same_stops:'The route and ordered stops match. Check intermediate times and boarding restrictions below.',
      shared_stops:'The journeys share most stops. Their stopping patterns differ. Confirm that the journeys correspond.',
      unpaired:'No matching trip was found on the other date. This alone cannot establish that a service started or ended.',
      coverage_gap:'The files disagree on whether this line has service for the same day. No change was inferred.',
      uncertain_match:'There is no sufficiently clear match. No comparison was inferred.',
      duplicate:'Several trips have the same endpoints and departure. The engine withheld a match.',
      unreliable_time:'The endpoint time or boarding conditions need a manual check.',
      repeated_stop:'The selected stop appears more than once. Confirm which visit applies.',
      boarding_change:'The boarding stop or its timing needs manual verification.',
    },
    search:'Search stops or trip IDs', allRoutes:'All routes', allDates:'All dates', results:'records', noResults:'No matching records in this view.',
    reset:'Clear filters', more:'Show more', old:'Earlier schedule', next:'Later schedule', trip:'Trip ID', alternative:'Possible matches',
    arr:'Arrival', dep:'Departure', stop:'Stop', noPickup:'No regular pickup', noDrop:'No regular drop-off', estimate:'Estimated or untimed',
    source:'Data and method', localTime:'Times use the service day. 24:10 means 00:10 the next day.', focus:'Boarding stop', route:'Bus',
  },
  sv: {
    title:'Jämför tidtabeller', subtitle:'Granska planerade bussturer hållplats för hållplats. Jämförelsen är ett analysverktyg. Kontrollera resan i reseplaneraren före avresa.',
    region:'Tidtabellsanalys', file:'Öppna rapport', input:'Välj jämförelse', local:'Lokal rapport',
    help:'Öppna en JSON-rapport från jämförelseverktyget, högst 32 MB. Filen stannar i fliken.',
    loading:'Läser tidtabeller…', error:'Rapporten kunde inte öppnas. Kontrollera format och storlek eller välj en inbyggd jämförelse.',
    revisions:{
      ronneby:'10 juli till 20 november 2026 · Ronneby · 150, 250',
      november:'13 till 20 november 2026 · Ronneby · 150, 250',
      saturday:'11 juli till 14 november 2026 · Lördag · 150',
      sunday:'12 juli till 15 november 2026 · Söndag · 150',
      sundays:'15 till 22 november 2026 · Söndagskontroll · 150',
      holdoutweekday:'7 till 14 december 2026 · Sölvesborg · 2',
      holdouteve:'17 till 24 december 2026 · Julafton · 1, 3',
      holdoutjanuary:'16 december 2026 till 6 januari 2027 · Karlshamn · 2',
      holdoutcontrol:'2 till 9 december 2026 · Kontroll · 2, 433, 434, 681',
      newyear1:'17 till 31 december 2026 · Nyår · 1',
      newyear2:'17 till 31 december 2026 · Nyår · 2',
      newyear4:'18 dec 2026 till 1 jan 2027 · Nyår · 4',
      newyear5:'18 dec 2026 till 1 jan 2027 · Nyår · 5',
      newyear175:'16 dec 2026 till 13 jan 2027 · Kontroll · 175',
      newyear362:'16 dec 2026 till 13 jan 2027 · Kontroll · 362',
      independent:'11 till 18 december 2026 · Vardagsskifte · 630, 682',
      independentweekend:'12 till 26 december 2026 · Annandagen · 1',
      independentholiday:'18 till 25 december 2026 · Juldagen · 500, 630',
      independentcontrol:'20 november till 4 december 2026 · Kontroll · 9, 320, 635',
      fresh:'31 juli till 20 november 2026 · Linje 173',
      freshcontrol:'20 november till 4 december 2026 · Kontroll · 173, 255, 256',
      north:'31 juli till 20 november 2026 · Linjerna 120, 172',
      northcontrol:'20 november till 4 december 2026 · Kontroll · 120, 172',
      west:'17 juli till 13 november 2026 · Linjerna 350, 370',
      westcontrol:'13 till 20 november 2026 · Kontroll · 350, 370',
      school:'20 och 27 november 2026 · Skoldagar · 250',
      holiday:'Dec 2026 och jan 2027 · Helgtrafik · 1, 150, 600',
      regional:'Juli till augusti 2026 · 122, 154', karlshamn:'Juli till december 2026 · Karlshamn · 1, 2, 600',
      summer:'Juli till augusti 2026 · 1, 5, 6', city:'Juli till augusti 2026 · 2, 3, 4',
      extra:'Juli till augusti 2026 · 7, 8, 123', stable:'Augusti till december 2026 · 2, 3, 4',
      revision:'December 2026 · fil från 10 dec', december:'December 2026 · filer från 3 och 10 dec',
      october:'Oktober 2024 · filer från 9 och 17 okt', launch:'Oktober 2024 · filer från 9 och 21 okt',
    },
    notes:{
      ronneby:'Arkivfilerna från 9 juli och 19 november visar trafiken under Tosia den 10 juli och ordinarie trafik den 20 november.',
      november:'Arkivfilerna från 12 och 19 november visar trafiken den 13 och 20 november. Samma tidtabell gäller båda fredagarna.',
      saturday:'Två lördagstidtabeller för linje 150. Bussar i olika riktningar kan avgå samma minut.',
      sunday:'Två söndagstidtabeller för linje 150. Kontrollera hållplatsernas ordning för att se riktningen i Listerby.',
      sundays:'Två söndagar i november med samma tidtabell. Jämförelsen söker efter falska varningar.',
      holdoutweekday:'Två måndagar i Sölvesborg. Kontrollera datumet i fotnoten för den tidiga turen på linje 2.',
      holdouteve:'Linje 1 och 3 i Sölvesborg. På julafton gäller lördagstrafik på dagtid.',
      holdoutjanuary:'Linje 2 i Karlshamn. Jämför en vanlig onsdag med söndagstrafiken på trettondagen.',
      holdoutcontrol:'Två onsdagar före skiftet. De tryckta tiderna för linje 2 gäller Ronneby.',
      independent:'Publicerade tider kring tidtabellsskiftet i december. Kontrollera de daterade fotnoterna för vardagar.',
      independentweekend:'Lördag och annandagen. Testet gäller linje 1 i Ronneby. Andra orter kan ha samma linjenummer.',
      independentholiday:'Vanlig fredag och juldagen. Testet gäller söndagstrafik på dagtid under helgdagen.',
      independentcontrol:'Två fredagar med samma tryckta tider, inklusive linje 9 vid sjukhuset.',
      fresh:'Två fredagar på linje 173. Granska hållplatserna i tidtabellen och turerna via Rödeby.',
      freshcontrol:'Två fredagar i samma tidtabell på linjerna 173, 255 och 256.',
      north:'En festivalfredag och en vanlig fredag. Kontrollera linjebyten i Rödeby och de tryckta hållplatsnamnen.',
      northcontrol:'Två fredagar i samma tidtabell. Vissa tryckta tider kan inte bekräftas i arkivet.',
      west:'Festivalfredag och vanlig fredag. Kontrollera påstigning och riktning för linjerna 350 och 370.',
      westcontrol:'Två fredagar i november med samma tryckta tider. Kontrollera om varje tur fortfarande trafikerar båda hållplatserna.',
      school:'Skolans kalender och den arkiverade avgången kl. 07:24 från Bräkne Hoby behöver granskas separat.',
      holiday:'Båda filerna gäller samma valda trafikdagar. En avgång efter midnatt kan höra till föregående trafikdag.',
      regional:'På linje 154 används namnen Hasslö Horn kyrka och Hasslö Näsvägen. En manuell kontroll av hållplatserna ändrar inte testresultatet.',
      karlshamn:'Karlshamn station bytte namn till Karlshamn Resecentrum i arkivet. Kontrollen jämför hållplats-ID och hållplatsföljd båda datumen.',
      summer:'Fredag under festivalen och en vanlig fredag. En tur som slutar vid Dalby kan fortsätta i tidtabellen. Kontrollera båda hållplatserna.',
      city:'Jämför fredagarna. På linje 3 tillkommer en tidigare tur medan avgången kl. 07:20 från Karlskrona centrum finns kvar.',
      extra:'Ytterligare linjer med arkivfiler från 30 juli och 13 augusti.',
      stable:'Samma vardagstidtabell gäller båda dagarna. Hållplatsföljden i arkivet kan ändå skilja sig.',
      monitor:'Två versioner för samma trafikdagar. Kontrollera underlaget innan du använder en tid.',
      revision:'Båda dagarna jämförs i filen från den 10 december. Linje 600 har en tidigare tur. Flera turer på linje 150 har samma avgångstid.',
      december:'Filen från den 3 december saknar turer på linje 600. Jämför med filen från den 10 december för att se varför turerna behöver granskas.',
      october:'Före tidtabellsskiftet kunde 6 av 12 annonserade exempel bekräftas i filerna. Samma tid i båda filerna utesluter inte en ändring.',
      launch:'Även filen från den 21 oktober bekräftade 6 av 12 exempel. Den visar inte när resenärerna först såg ändringen.',
      file:'Importerad rapport. Innehållet och ursprunget har inte verifierats oberoende.',
    },
    group:{times:'Tidsändringar', one:'En sida', stops:'Hållplatser', review:'Granska', same:'Lika i filerna', all:'Alla poster'},
    kind:{
      earlier:'Tidigare', later:'Senare', changed:'Övriga tider', stop_pattern:'Hållplatser eller villkor',
      added:'Bara i senare tidtabell', removed:'Bara i tidigare tidtabell', review:'Granska', unchanged:'Lika i filerna',
    },
    reasons:{
      same_stops:'Linje och hållplatsordning stämmer överens. Kontrollera tider och villkor för påstigning nedan.',
      shared_stops:'De flesta hållplatserna är gemensamma. Kontrollera att turerna motsvarar varandra.',
      unpaired:'Ingen motsvarande tur hittades den andra dagen. Det räcker inte för att avgöra om en tur har tillkommit eller försvunnit.',
      coverage_gap:'Filerna ger olika besked om trafiken på linjen samma dag. Ingen ändring har fastställts.',
      uncertain_match:'Det saknas en tydlig motsvarighet. Ingen jämförelse har gjorts.',
      duplicate:'Flera turer har samma ändhållplatser och avgångstid. Ingen tur har valts.',
      unreliable_time:'Tiden eller villkoren vid ändhållplatsen behöver granskas.',
      repeated_stop:'Hållplatsen förekommer flera gånger. Kontrollera vilket stopp som gäller.',
      boarding_change:'Kontrollera hållplatsen för påstigning och avgångstiden.',
    },
    search:'Sök hållplats eller tur-ID', allRoutes:'Alla linjer', allDates:'Alla datum', results:'poster', noResults:'Inga matchande poster i den här vyn.',
    reset:'Rensa filter', more:'Visa fler', old:'Tidigare tidtabell', next:'Senare tidtabell', trip:'Tur-ID', alternative:'Möjliga turer',
    arr:'Ankomst', dep:'Avgång', stop:'Hållplats', noPickup:'Ingen vanlig påstigning', noDrop:'Ingen vanlig avstigning', estimate:'Uppskattad eller okänd tid',
    source:'Data och metod', localTime:'Tiderna följer trafikdygnet. 24:10 betyder 00:10 nästa dag.', focus:'Påstigning', route:'Buss',
  },
} satisfies Record<Language, {reasons: Record<Reason, string>, [key:string]:unknown}>

function JourneyTable({lang, side, title}: {lang:Language, side:Side, title:string}) {
  const t = labels[lang]
  return <section className="journey-table">
    <h3>{title}</h3>
    <p>{side.agency} · {t.trip} {side.id}</p>
    <table aria-label={title}>
      <thead><tr><th>{t.stop}</th><th>{t.arr}</th><th>{t.dep}</th></tr></thead>
      <tbody>{side.calls.map(([name,arr,dep,pickup,drop,exact],i) =>
        <tr key={i}><th scope="row">{name}
          {!pickup && i !== side.calls.length - 1 && <small>{t.noPickup}</small>}
          {!drop && i > 0 && <small>{t.noDrop}</small>}
          {!exact && <small>{t.estimate}</small>}
        </th><td>{clock(arr)}</td><td>{clock(dep)}</td></tr>)}</tbody>
    </table>
  </section>
}

function JourneyRow({row, lang}: {row:ReportRow, lang:Language}) {
  const [open, setOpen] = useState(false)
  const t = labels[lang]
  const {before, after, kind} = row
  const side = (before ?? after)!
  const diff = before && after ? after.time - before.time : 0
  const label = (d: string) => dateLabel(d,lang,true)
  const shift = (kind === 'earlier' || kind === 'later') && diff % 60 === 0 ? Math.abs(diff/60) + ' min ' : ''
  return <details className="journey" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>
      <span className="line-no"><span className="sr">{t.route} </span>{row.route}</span>
      <span className="journey-title">{side.from} → {side.to}
        <small>{label(row.oldDate)} → {label(row.newDate)}</small>
      </span>
      <span className="journey-time"><span className="sr">{t.old} </span>{clock(before?.time)}
        <ArrowRight size={17} aria-hidden/><span className="sr">{t.next} </span>{clock(after?.time)}
      </span>
      <span className={'kind ' + categories[kind]}>{shift}{shift ? t.kind[kind].toLowerCase() : t.kind[kind]}</span>
      <ChevronDown size={18} aria-hidden/>
    </summary>
    {open && <div className="comparison-body">
      <p>{t.reasons[row.reason]}</p>
      {!!row.alternatives.length && <p>{t.alternative} · {row.alternatives.join(', ')}</p>}
      <div className="tables">
        {before && <JourneyTable side={before} title={t.old + ' · ' + label(row.oldDate)} lang={lang}/>}
        {after && <JourneyTable side={after} title={t.next + ' · ' + label(row.newDate)} lang={lang}/>}
      </div>
    </div>}
  </details>
}

const pairKey = (row:ReportRow) => row.oldDate + '/' + row.newDate
const pageSize = 20

function Results({lang, report}: {lang:Language, report:ScheduleReport}) {
  const t = labels[lang]
  const [group, setGroup] = useState<RowFilter>(()=>report.rows.some(r=>categories[r.kind]==='times') ? 'times' : 'all')
  const [route, setRoute] = useState('')
  const [pair, setPair] = useState('')
  const [term, setTerm] = useState('')
  const [limit, setLimit] = useState(pageSize)
  const search = term.trim().toLocaleLowerCase('sv-SE')
  const includes = (s:string) => s.toLocaleLowerCase('sv-SE').includes(search)
  const routes = [...new Set(report.rows.map(r=>r.route))].sort((a,b)=>a.localeCompare(b,'sv',{numeric:true}))
  const matches = report.rows.filter(r=>(!route || r.route === route) && (!pair || pairKey(r)===pair)
    && (!search || [r.before,r.after].some(s=>s && (includes(s.id) || s.calls.some(c=>includes(c[0]))))))
  const filtered = (g:RowFilter) => g === 'all' ? matches : matches.filter(r=>categories[r.kind]===g)
  const rows = filtered(group)
  return <>
    <div className="review-filters">
      <label><Search size={16} aria-hidden/><input type="search" aria-label={t.search} placeholder={t.search} value={term}
        onChange={e=>{setTerm(e.target.value); setLimit(pageSize)}} /></label>
      <select aria-label={t.allRoutes} value={route} onChange={e=>{setRoute(e.target.value); setLimit(pageSize)}}>
        <option value="">{t.allRoutes}</option>
        {routes.map(r=><option key={r} value={r}>{t.route} {r}</option>)}
      </select>
      <select aria-label={t.allDates} value={pair} onChange={e=>{setPair(e.target.value); setLimit(pageSize)}}>
        <option value="">{t.allDates}</option>
        {report.pairs.map(([a,b])=><option key={a+'/'+b} value={a+'/'+b}>{dateLabel(a,lang,true)} → {dateLabel(b,lang,true)}</option>)}
      </select>
    </div>
    <div className="groups">
      {filters.map(g=><button key={g} aria-pressed={g===group} onClick={()=>{setGroup(g); setLimit(pageSize)}}>
        {t.group[g]} <strong>{filtered(g).length}</strong>
      </button>)}
    </div>
    <div className="list-info"><span role="status">{rows.length} {rows.length === 1 ? (lang === 'sv' ? 'post' : 'record') : t.results}</span><span>{t.localTime}</span></div>
    {report.board && <p>{t.focus} · {report.board}</p>}
    <div className="journeys">
      {rows.slice(0,limit).map(r=><JourneyRow key={JSON.stringify([pairKey(r),r.before?.id,r.after?.id])} row={r} lang={lang}/>)}
    </div>
    {!rows.length && <div className="empty"><p>{t.noResults}</p>
      <button onClick={()=>{setRoute('');setTerm('');setPair('');setGroup('all');setLimit(pageSize)}}>{t.reset}</button></div>}
    {rows.length>limit && <button className="more" onClick={()=>setLimit(limit+pageSize)}>{t.more}<ArrowDown size={16}/></button>}
  </>
}

const query = new URLSearchParams(location.search)
const monitorId = query.get('monitor')
const mode = query.get('mode')==='local' ? 'local' : 'demo'

async function monitoredReport() {
  if (!monitorId || !/^[0-9a-f]{24}$/.test(monitorId) ||
      (mode==='local' && (!document.querySelector('meta[name=local-monitor]') ||
      !['localhost','127.0.0.1','[::1]'].includes(location.hostname)))) throw Error()
  async function read(path:string, limit:number) {
    const response = await fetch('/monitor/'+path+'.json',{cache:'no-store',redirect:'error',mode:'same-origin',signal:AbortSignal.timeout(30000)})
    if (!response.ok || !response.headers.get('content-type')?.includes('application/json') ||
        Number(response.headers.get('content-length')) > limit) throw Error()
    const data = await response.arrayBuffer()
    if (data.byteLength > limit) throw Error()
    return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(data))
  }
  const index = parseMonitor(await read(mode==='demo'?'demo':'current',4*1024*1024),mode)
  const event = index.events.find(e=>e.id===monitorId)
  if (!event?.report) throw Error()
  return monitorReport(await read('reports/'+monitorId,32*1024*1024),event,index.routes)
}

function initialSource(quality: boolean): Source {
  if (monitorId !== null) return 'monitor'
  const sample = new URLSearchParams(location.search).get('sample')
  return archives.find(key=>key === sample) ?? (quality ? 'december' : 'revision')
}

export function Comparison({lang,today,quality,setQuality}:{
  lang:Language, today:string, quality:boolean, setQuality:(v:boolean)=>void
}) {
  const t = labels[lang]
  const q = qualityText[lang]
  const [source, setSource] = useState<Source>(()=>initialSource(quality))
  const [report, setReport] = useState<ScheduleReport>()
  const [checker,setChecker]=useState<AutomaticChecker>()
  const [failed, setFailed] = useState(false)
  const picker = useRef<HTMLInputElement>(null)
  const serial = useRef(0)
  const dirty = useRef(false)
  const [linked] = useState(()=>{
    const params = new URLSearchParams(location.search)
    const ride = params.get('ride') || ''
    return {sample:params.get('sample'), ride:/^\d{1,3}-\d{9}-\d{9}-\d\d:[0-5]\d(?:-\d{4}-\d\d-\d\d)?$/.test(ride)?ride:undefined}
  })
  const linkedRide = (s:Source) => isStudy(s) && linked.sample===s ? linked.ride : undefined
  function writeURL(active: boolean, selection: Source) {
    const params = new URLSearchParams({view:active ? 'quality' : 'compare',lang})
    if (selection === 'monitor' && monitorId) {
      params.set('monitor',monitorId)
      params.set('mode',mode)
    } else if (selection !== 'file') params.set('sample',selection)
    const ride = linkedRide(selection)
    if (ride) params.set('ride',ride)
    if (location.search !== '?' + params) history.replaceState(null,'','/?'+params)
  }
  function switchView(active: boolean) {
    if (active === quality || (dirty.current && !window.confirm(q.reset))) return
    dirty.current = false
    setQuality(active)
    writeURL(active,source)
  }

  async function load(choice:Source, file?:File) {
    if (dirty.current && !window.confirm(q.reset)) return
    dirty.current = false
    const current = ++serial.current
    // Files are transient. Preserve the last public archive URL so opening a
    // private report never triggers navigation or a browser favicon refresh.
    if (choice !== 'file') writeURL(quality,choice)
    setSource(choice)
    setReport(undefined)
    setChecker(undefined)
    setFailed(false)
    try {
      if (choice==='monitor') {
        const monitored = await monitoredReport()
        if (serial.current === current) setReport(monitored)
        return
      }
      let raw
      if (file) {
        if (file.size > 32*1024*1024) throw Error()
        raw = JSON.parse(await file.text())
      } else {
        const response = await fetch('/comparisons/' + choice + '.json')
        if (!response.ok) throw Error()
        raw = await response.json()
      }
      const parsed=parseReport(raw)
      const selected=newYear.some(v=>v===choice)
      if(selected||choice==='file'&&candidate(parsed)){
        if(selected&&choice!=='newyear'+parsed.rows[0]?.route)throw Error('Different line')
        const check=await prepareAutomatic(parsed)
        if(!check)throw Error('Unverified archive comparison')
        if(serial.current===current)setChecker(()=>check)
      }
      if (serial.current === current) setReport(parsed)
    } catch { if (serial.current === current) setFailed(true) }
  }
  // Reserve the first request before the picker becomes interactive. A file
  // chosen immediately must win even if the initial archive loads later.
  useLayoutEffect(()=>{void load(initialSource(quality)); return ()=>{serial.current++}},[])
  const independent=source.startsWith('independent')
  const holdout=source.startsWith('holdout')
  const reviewStudy=holdout?'holdout26':independent?'independent':source==='fresh'||source==='freshcontrol'?'fresh':source==='north'||source==='northcontrol'?'north':
    source==='west'||source==='westcontrol'?'west':null
  return <main className={'comparison'+(quality?' quality':'')} id="departures" tabIndex={-1}>
    <section className="review-head"><div className="wrap">
      <div className="analysis-heading">
        <h1>{quality ? q.title : t.title}</h1>
        <div className="analysis-nav" role="group" aria-label={q.nav}>
          <button aria-pressed={!quality} onClick={()=>switchView(false)}><GitCompareArrows size={16}/>{t.title}</button>
          <button aria-pressed={quality} onClick={()=>switchView(true)}><ClipboardCheck size={16}/>{q.title}
            {report?.quality && <span aria-hidden>{report.quality.cases.length}</span>}</button>
        </div>
      </div>
      <p className="review-description">{quality ? q.subtitle : t.subtitle}</p>
      <p className="mobile-description">{quality ? q.noAlert : lang === 'en' ? 'For analysis only. Check the planner before travel.' : 'Endast för analys. Kontrollera resan i reseplaneraren.'}</p>
      <div className="report-picker">
        <select value={source} aria-label={t.input} onChange={e=>void load(e.target.value as Archive)}>
          {source==='file' && <option value="file" disabled>{t.local}</option>}
          {source==='monitor' && <option value="monitor" disabled>
            {mode==='demo' ? (lang==='en'?'Archive replay':'Arkivexempel') : (lang==='en'?'Local checks':'Lokala kontroller')}
            {report?.quality && ' · '+report.quality.versions.join(' → ')}
          </option>}
          {archives.map(key=><option key={key} value={key}>{t.revisions[key]}</option>)}
        </select>
        <input ref={picker} type="file" hidden accept=".json,application/json" onChange={e=>{
          const file = e.target.files?.[0]
          if (file) void load('file',file)
          e.target.value=''
        }}/>
        <button aria-describedby="file-help" onClick={()=>picker.current?.click()}><FileUp size={17}/>{t.file}</button>
        <small id="file-help">{t.help}</small>
      </div>
      {quality && reviewStudy && <a className="qa-operator" href={'/?view=accuracy&lang='+lang+'&study='+reviewStudy+(independent||holdout?'':'&run=retest')+'&review=1'}>
        {independent||holdout ? (lang==='en'?'Review all four comparisons':'Granska alla fyra jämförelser') :
          lang==='en'?'Review boarding discrepancies in both comparisons':'Granska avvikelser vid påstigning i båda jämförelserna'}<ArrowRight size={15} aria-hidden/>
      </a>}
      {quality && (independent||holdout) && <a className="qa-operator" href={'/?view=accuracy&lang='+lang+'&study='+reviewStudy+'&run=retest&review=1'}>
        {lang==='en'?'Review unresolved retest cases':'Granska återstående fall efter omtestet'}<ArrowRight size={15} aria-hidden/>
      </a>}
    </div></section>
    <div className="wrap review-main">
      {failed ? <p role="alert">{t.error}</p> : !report ? <p role="status">{t.loading}</p> : quality ?
        <QualityReview key={serial.current} report={report} lang={lang} today={today} imported={source==='file'} dirty={dirty}/> : <>
        <div className="report-note"><span>{checker?(lang==='en'?
          'Complete line verified against both national releases. Check a departure to compare scheduled minutes.':
          'Hela linjen har kontrollerats mot båda nationella utgåvorna. Välj en avgång för att jämföra tider.'):
          t.notes[source as keyof typeof t.notes]}</span>
          <a href={'https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/'+
            (checker?'departures':source==='school'||source==='holiday'?'calendar':source==='sunday'||source==='sundays'?'sunday':
              reviewStudy?reviewStudy:
              source==='ronneby'||source==='november'||source==='saturday'?'ronneby':source==='karlshamn'?'extension':isStudy(source)?'boarding':'archive')} target="_blank" rel="noopener noreferrer">{t.source} ↗</a>
        </div>
        <BoardingCheck key={serial.current} report={report} lang={lang} sample={source} ride={linkedRide(source)} checker={checker}/>
        <Results key={serial.current} report={report} lang={lang}/>
      </>}
    </div>
  </main>
}
