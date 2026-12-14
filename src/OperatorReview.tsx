import { ArrowDownToLine, ArrowRight, ArrowUpRight, FileSearch } from 'lucide-react'
import type { Language } from './schedule.ts'
import church from '../validation/resolve35/church.json'
import monday from '../validation/resolve35/monday.json'
import dated from '../validation/resolve35/planner.json'
import './operatorReview.css'

type Call = typeof church.cases.H306.old & {transcribedDestination?:string}
type Journey = {old:Call, later:Call|null}
type September = typeof monday.cases.H031
const guide='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/resolve35/'
const mondayText='https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613_Tillganglig.pdf'
const mondayPages:Record<string,number>={H031:6,H032:7,H045:17}
const journeys=new Map<string,Journey>(Object.entries(church.cases))
const exceptions=new Map<string,September>(Object.entries(monday.cases))
const total=journeys.size+exceptions.size
const rechecked=new Map(Object.entries(dated.cases))
function reading(id:string,lang:Language){
  const found=rechecked.get(id)
  if(!found)return ''
  const tr=translate(lang)
  if(found.old.state==='notReturned')return tr(
    'The planner did not return this exact journey on either Monday. A missing search result cannot establish that the bus did not run.',
    'Reseplaneraren visade inte denna resa någon av måndagarna. Ett uteblivet sökresultat visar inte att bussen var inställd.')
  if(exceptions.has(id))return tr(
    'The planner shows a direct 21:07 → 21:18 journey on both December Mondays. This conflicts with the two national archives.',
    'Reseplaneraren visar en direktresa 21:07 → 21:18 båda måndagarna i december. Den saknas i de två nationella arkiven.')
  return found.later.state==='direct'?tr(
    'The planner shows zero transfers for both dated options below. The timetable files alone do not link the trip records.',
    'Reseplaneraren visar noll byten för båda resorna nedan. Tidtabellsfilerna kopplar inte ihop turposterna.'):tr(
    'The planner shows zero transfers on 16 December. On 6 January it shows 22:21, then 06:17 the next day.',
    'Reseplaneraren visar noll byten den 16 december. Den 6 januari visas 22:21 och därefter 06:17 nästa dag.')
}
function Finding({id,lang}:{id:string,lang:Language}){
  const tr=translate(lang)
  return <aside className="operator-finding" data-planner-case={id}>
    <strong>{tr('Planner review · 14 Dec 2026','Reseplaneraren · 14 dec 2026')}</strong>
    <p>{reading(id,lang)}</p>
    {source(guide+'PLANNER.md',tr('Dated searches and limits','Sökningar och begränsningar'))}
    {source(dated.source,tr('Search with the operator','Sök hos trafikföretaget'))}
  </aside>
}
const translate=(lang:Language)=>(en:string,sv:string)=>lang==='en'?en:sv
const page=(url:string,p:number)=>url+'#page='+p

function question(lang:Language){
  const tr=translate(lang)
  return {
    journey:tr('Can passengers stay aboard at Mörrums kyrka on these journeys? If they need to change, which transfer instructions apply?',
      'Kan resenärer sitta kvar vid Mörrums kyrka på dessa resor? Vilka anvisningar gäller om de behöver byta buss?'),
    monday:tr('Which dates do these Monday and Thursday columns cover? Do any of these trips serve the stops shown on 7 or 14 December 2026?',
      'Vilka datum gäller kolumnerna för måndag och torsdag? Trafikerar någon av turerna de angivna hållplatserna den 7 eller 14 december 2026?'),
    platform:tr('The two records meet at the same platform. This does not confirm that passengers may stay aboard.',
      'De två turerna möts vid samma hållplatsläge. Det är fortfarande oklart om resenärer får sitta kvar.'),
    none:tr('No qualifying boarding at or after this time on 6 January 2027.',
      'Ingen avgång inom urvalet vid eller efter denna tid den 6 januari 2027.'),
    first:tr('First published departure at or after the original minute','Första annonserade avgång vid eller efter den ursprungliga tiden'),
    dates:tr('The September files list only 3 and 7 September 2026 for these trips. Neither December Monday is confirmed by those files.',
      'Septemberfilerna anger bara 3 och 7 september 2026 för dessa turer. Filerna bekräftar inte någon av måndagarna i december.'),
    correction:(call:Call)=>tr(
      `The first transcription recorded arrival at ${call.transcribedDestination}. Both timetable formats and both archives agree on ${call.destination}. Boarding at ${call.origin} and both scores are unchanged.`,
      `Vid första avläsningen skrevs ankomsten som ${call.transcribedDestination}. Båda tidtabellsformaten och båda arkiven visar ${call.destination}. Påstigningstiden ${call.origin} och båda resultaten är oförändrade.`),
  }
}

function mondayStops(v:September){
  return v.originId==='740032616'?['Hanöhus','Mjällby centrum']:['Mjällby centrum','Hanöhus']
}

// Use only the pinned public records. Filters, review notes and local monitor
// observations are intentionally absent from the operator questions.
function operatorText(lang:Language){
  const tr=translate(lang), q=question(lang)
  const ids=tr('Trip IDs','Tur-ID')
  const rows=[
    'Did My Bus Move? · '+tr('Line 2 · Questions for Blekingetrafiken','Linje 2 · Frågor till Blekingetrafiken'),
    tr('Please confirm the scheduled service and cite the dated source for each answer. All times are local to Sweden.',
       'Bekräfta gärna den planerade trafiken och ange en daterad källa för varje svar. Alla tider avser svensk lokal tid.'),
    '',
    'Karlshamn · Asarum kyrka → Mörrum Stationsvägen',
    q.journey, q.platform,
    tr('Dated planner review','Kontroll i reseplaneraren')+' · '+dated.observedOn+' · '+dated.source,
    guide+'PLANNER.md',
    tr('Each row follows the same order','Varje rad följer samma ordning')+
      ' · Karlshamn Resecentrum → Asarum kyrka (740010042) → Mörrums kyrka (740011106) → Mörrum Stationsvägen (740011108)',
    '2026-12-16 · GTFS 2026-11-25',
    '2027-01-06 · GTFS 2026-12-09 · '+q.first,
    tr('The 05:00–22:59 window applies to boarding. A later departure is shown for comparison only.',
       'Tidsintervallet 05:00–22:59 gäller påstigning. Senare avgångar visas enbart för jämförelse.'),
    guide+'church.md',
  ]
  function record(t:Call){
    return [t.date+' · '+[t.start,t.origin,t.boundary,t.destination].join(' → '),
      ids+' · '+t.incoming+' / '+t.outgoing, page(church.source,t.page)]
  }
  for(const [id,{old,later}] of journeys){
    rows.push('',id+' · Asarum kyrka '+old.origin,...record(old),reading(id,lang))
    if(old.transcribedDestination) rows.push(q.correction(old))
    rows.push(...(later ? record(later) : [q.none]))
  }
  rows.push('', 'Sölvesborg · 2026-12-07 / 2026-12-14',q.monday,q.dates,
    'GTFS '+monday.edition+' · '+tr('September reference only','Endast för jämförelse med september'),
    'route_id '+monday.routeId+' · service_id '+monday.serviceId+' · '+monday.dates.join(' / '),
    monday.source,guide+'monday.md')
  for(const [id,t] of exceptions){
    const [from,to]=mondayStops(t)
    rows.push('', id+' · '+from+' '+t.boards+' → '+to+' '+t.arrives,
      t.start+' '+t.leaves+' → '+from+' ('+t.originId+') '+t.boards+' → '+to+' ('+t.destinationId+') '+t.arrives+' → '+t.end+' '+t.ends,
      'trip_id '+t.tripId,page(mondayText,mondayPages[id]),reading(id,lang))
  }
  return rows.join('\n')+'\n'
}

function download(lang:Language) {
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([operatorText(lang)],{type:'text/plain;charset=utf-8'}))
  a.download='line-2-operator-questions-'+lang+'.txt'
  a.click()
  window.setTimeout(()=>URL.revokeObjectURL(a.href),15000)
}

export function OperatorSummary({lang}:{lang:Language}){
  const tr=translate(lang)
  // Opening a different case must not discard an unsaved review.
  const reviewing=new URLSearchParams(location.search).get('review')==='1'
  const jump=(id:string,label:string)=><a href={'/?view=accuracy&lang='+lang+'&study=holdout26&run=retest&review=1&case='+id}
    target={reviewing?'_blank':undefined} rel="noopener noreferrer">
    {label}{reviewing?<ArrowUpRight size={15} aria-hidden/>:<ArrowRight size={15} aria-hidden/>}
  </a>
  return <section className="wrap operator-summary" aria-labelledby="operator-title">
    <div>
      <strong id="operator-title"><FileSearch size={18} aria-hidden/>{tr('Two questions for Blekingetrafiken','Två frågor till Blekingetrafiken')}</strong>
      <p>{tr('Line 2 · All '+total+' original holds are preserved. The planner shows zero transfers for the 32 weekday journeys and contradicts one Monday archive result.',
        'Linje 2 · Alla '+total+' ursprungliga fall finns kvar. Reseplaneraren visar noll byten för de 32 vardagsresorna och avviker från arkiven för en måndagsresa.')}</p>
      <div className="operator-jumps">
        {jump('H306',tr('Can I stay aboard?','Får jag sitta kvar?')+' · '+journeys.size)}
        {jump('H031',tr('Which Mondays?','Vilka måndagar?')+' · '+exceptions.size)}
      </div>
    </div>
    <div className="operator-file">
      <button type="button" className="operator-download" onClick={()=>download(lang)}><ArrowDownToLine size={17} aria-hidden/>
        {tr('Download questions · TXT','Hämta frågor · TXT')}</button>
      <small>{tr('All cases, no private notes. Nothing is sent.','Alla fall utan privata anteckningar. Inget skickas.')}</small>
    </div>
  </section>
}

function source(href:string,label:string){
  return <a target="_blank" rel="noopener noreferrer" href={href}>{label}<ArrowUpRight size={14} aria-hidden/></a>
}

export function OperatorReview({id,lang}:{id:string,lang:Language}){
  const tr=translate(lang), q=question(lang)
  const journey=journeys.get(id), historical=exceptions.get(id)
  const pdf=(file:string,n:number)=>source(page(file,n),tr('Accessible timetable · p. ','Tillgänglig tidtabell · s. ')+n)
  if(journey) {
    const {old,later}=journey
    const calls=later?[old,later]:[old]
    return <section className="operator-review" data-case={id} aria-labelledby="operator-findings">
      <h4 id="operator-findings">{tr('One advertised journey, two trip records','En annonserad resa, två turposter')}</h4>
      <Finding id={id} lang={lang}/>
      <p>{q.platform}</p>
      <p>{tr('Published times at Asarum kyrka, Mörrums kyrka and Mörrum Stationsvägen, in that order.',
        'Tidtabellstider vid Asarum kyrka, Mörrums kyrka och Mörrum Stationsvägen i den ordningen.')}</p>
      {calls.map((t,i)=><div className="operator-row" key={t.date}>
        <b>{t.date}</b>{i===1 && <span>{q.first}</span>}
        <strong>{t.origin} → {t.boundary} → {t.destination}</strong>
        {pdf(church.source,t.page)}
      </div>)}
      {!later && <p>{q.none}</p>}
      {old.transcribedDestination && <p className="operator-correction">{q.correction(old)}</p>}
      <details>
        <summary>{tr('Departure records and sources','Turuppgifter och källor')}</summary>
        {calls.map(t=><p key={t.date}><b>{t.date}</b> · Karlshamn Resecentrum {t.start}<br/>
          {tr('Trip IDs','Tur-ID')} · {t.incoming} / {t.outgoing}</p>)}
        {source(guide+'church.md',tr('How we matched 48 journeys','Så matchade vi 48 resor'))}
      </details>
    </section>
  }
  if(historical){
    const t=historical, [from,to]=mondayStops(t)
    return <section className="operator-review" data-case={id} aria-labelledby="operator-findings">
      <h4 id="operator-findings">{tr('A dated match in September','En daterad träff i september')}</h4>
      <Finding id={id} lang={lang}/>
      <p>{q.dates}</p>
      <div className="operator-row">
        <b>{tr('September only','Endast september')}</b>
        <strong>{from} {t.boards} → {to} {t.arrives}</strong>
        {pdf(mondayText,mondayPages[id])}
      </div>
      <details>
        <summary>{tr('September record and sources','Turen i september och källor')}</summary>
        <p>{t.start} {t.leaves} → {t.end} {t.ends}</p>
        <p>GTFS {monday.edition} · {tr('Trip','Tur')} {t.tripId}<br/>
          {tr('Service ID','Trafikdags-ID')} · {monday.serviceId} · {monday.dates.join(' / ')}</p>
        {source(guide+'monday.md',tr('How we checked the dates','Så kontrollerade vi datumen'))}
      </details>
    </section>
  }
  return null
}
