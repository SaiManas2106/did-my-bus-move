import {useState} from 'react'
import {ArrowDownToLine, ArrowUpRight, ChevronLeft, ChevronRight, Link2, Search} from 'lucide-react'
import type {Language} from './schedule.ts'
import {boardingExplanation} from './boardingText.ts'
import {Replay,RegionalJourney,regionalById} from './ReviewedJourney.tsx'
import retest from '../validation/holiday26/timetable.json'
import diagnostic from '../validation/holiday26/assisted.json'
import results from '../validation/holiday26/result.json'
import {DatedEvidence,decisionById,demoURL} from './DatedEvidence.tsx'
import './holidayStudy.css'

const root='https://github.com/SaiManas2106/did-my-bus-move/blob/'
const resultsURL=(lang:Language)=>'/?view=accuracy&lang='+lang+'&study=holiday26'
const groups=['ronneby','karlshamn','regional'] as const
type Key=typeof groups[number]
const records=groups.flatMap(key=>results.groups[key].cases.map(c=>({key,c})))
const totals=results.city.scores
const all=results.originalScope.scores
const initial=new URLSearchParams(location.search)
const fold=(s:string)=>s.normalize('NFC').trim().toLowerCase()
const linkProps={target:'_blank',rel:'noopener noreferrer'}

const assisted=diagnostic.cases as Record<string,{from:string,to:string,originId:string,destinationId:string,issue:string}>
function NameReview({id,lang}:{id:string,lang:Language}){
  const example=assisted[id]
  if(!example)return null
  const tr=(a:string,b:string)=>lang==='en'?a:b
  const issue=example.issue==='airport'
    ?tr('The earlier archive-name experiment reported the same minute. Today the checker withholds advice even with the archive name because the stop time is approximate.',
      'I det tidigare testet med arkivnamnet blev beskedet samma minut. Nu lämnar kontrollen inget resebesked ens med arkivnamnet eftersom tiden är ungefärlig.')
    :example.issue==='estimate'
    ?tr('The regional file gives estimated times. The exact minute cannot be confirmed from that file.',
      'Regionfilen anger ungefärliga tider. Den exakta minuten kan inte bekräftas där.')
    :tr('The first test could not verify the printed name. The regional file records a request stop. Signal the driver or use the stop button.',
      'Det första testet kunde inte bekräfta namnet. I regionfilen anges stopp på begäran. Visa föraren att du vill åka med eller tryck på stoppknappen.')
  return <aside className="holiday-scope" data-diagnostic={example.issue}>
    <b>{tr('Archive name check · no advice issued','Kontroll av arkivnamn · inget resebesked')}</b>
    <p>{example.from} ({example.originId}) → {example.to} ({example.destinationId})</p>
    <p>{issue}</p>
    {(example.issue==='no_nearby'||example.issue==='partial') &&
      <p>{boardingExplanation(example.issue,lang)}</p>}
    <div className="holiday-links"><a {...linkProps} href={root+'main/validation/holiday26/ASSISTED.md'}>
      {tr('Compare the sources','Jämför källorna')}<ArrowUpRight size={14} aria-hidden/></a></div>
  </aside>
}

export default function HolidayStudy({lang,save}:{lang:Language,save:(data:object,filename:string)=>void}){
  const en=lang==='en'
  const tr=(a:string,b:string)=>en?a:b
  const fmt=new Intl.NumberFormat(en?'en-GB':'sv-SE',{style:'percent',maximumFractionDigits:2})
  const [filter,setFilter]=useState('')
  const [period,setPeriod]=useState<Key|'all'>('all')
  const [query,setQuery]=useState(initial.get('case')??'')
  const [selected,select]=useState('')
  const name={ronneby:'Ronneby',karlshamn:'Karlshamn',regional:tr('Regional','Regionbuss')}
  const description:Record<string,string>={
    hit:tr('Detected','Upptäckt'),correctQuiet:tr('Correctly quiet','Rätt utan varning'),
    held:tr('Held for review','För granskning'),missing:tr('Unavailable','Saknas'),
  }
  const dated=period==='all'?records:records.filter(r=>r.key===period)
  const matches=dated.filter(({c})=>(!filter || filter===c.outcome) &&
    fold([c.id,c.route,c.from,c.to,c.before].join(' ')).includes(fold(query)))
  const pageSize=6
  const active=matches.findIndex(r=>r.c.id===selected)
  const index=Math.max(0,active)
  const offset=Math.floor(index/pageSize)*pageSize
  const entry=matches[index]
  const group=entry?results.groups[entry.key]:null
  const c=entry?.c
  const followup=c?decisionById.get(c.id):undefined
  const regional=c?regionalById.get(c.id):undefined
  const scoped=period==='all'?all:results.groups[period].scores
  function reset(){
    select('')
    if(new URLSearchParams(location.search).has('case')) history.replaceState(null,'',resultsURL(lang))
  }
  const choice=(key:Key|'all')=>{reset();setPeriod(key);setQuery('');setFilter('')}
  const printedDate=(d:string)=>new Intl.DateTimeFormat(en?'en-GB':'sv-SE',
    {day:'numeric',month:'short',timeZone:'UTC'}).format(new Date(d))
  const meta=[
    [tr('Questions answered','Besvarade frågor'),totals.decided+' / '+totals.labelled],
    [tr('Changes found','Hittade ändringar'),totals.hit+' / '+totals.changed],
    [tr('Unchanged confirmed','Bekräftat oförändrade'),totals.correctQuiet+' / '+totals.retained],
    [tr('False warnings','Falsklarm'),totals.falseWarning+' / '+totals.retained],
  ]
  return <div className="wrap acc-main holiday-study">
    <section className="holiday-head" aria-labelledby="holiday-intro">
      <div className="holiday-score"><div>
        <h2 id="holiday-intro">{tr('Blekingetrafiken · two towns, one line number','Blekingetrafiken · två orter, ett linjenummer')}</h2>
        <p>{tr('The checker answered 211 questions on line 1 in Ronneby and Karlshamn. All 211 agreed with the printed timetables.',
          'Kontrollen besvarade 211 frågor på linje 1 i Ronneby och Karlshamn. Alla 211 stämde med tidtabellerna.')}</p>
      </div><div><b>{fmt.format(totals.decided/totals.labelled)}</b>
        <span>{tr('Below 95% target','Under målet på 95 %')}</span></div></div>
      <dl>{meta.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      <p>{tr('The first test left 70 city questions open. The checker could not identify a stop in 47 cases. Another 23 journeys span separate records.',
        'I första testet saknade 70 stadsresor svar. I 47 fall kunde kontrollen inte identifiera en hållplats. Ytterligare 23 resor är uppdelade på olika turer.')}</p>
      <div className="holiday-scope">
        <b>{tr('Full selection · 211 of 430 answered','Hela urvalet · 211 av 430 besvarade')}</b>
        <p>{tr('The timetable catalogue also lists line 561. The archives assign it to Skånetrafiken. All 149 questions stayed open under both operator names. The original selection keeps them in the total.',
          'Tidtabellerna omfattar även linje 561. I arkiven tillhör den Skånetrafiken. Alla 149 frågor saknade svar med båda operatörsnamnen. De ingår i det ursprungliga urvalet.')}</p>
      </div>
      <div className="holiday-scope schedule-retest">
        <b>{tr('Timetable retest · 421 of 430 answered','Omtest av tidtabellen · 421 av 430 besvarade')}</b>
        <p>{tr('On the same questions, the archive check now identifies 238 changed and 183 unchanged boarding minutes. All agree with print. Seven airport cases and two questions on one short trip to Näsum are disputed. This retest does not measure passenger alerts.',
          'I samma urval hittar arkivkontrollen nu 238 ändrade och 183 oförändrade avgångstider. Alla stämmer med tidtabellen. Sju flygplatsfall och två frågor om en korttur till Näsum är oklara. Omtestet mäter inte varningar till resenärer.')}</p>
        <div className="holiday-links">
          <a href={demoURL(lang,'review','X282')}>{tr('Line 561 · 149 journeys','Linje 561 · 149 resor')}</a>
          <a href={demoURL(lang,'review')}>{tr('Explore the 70 journeys','Granska de 70 resorna')}</a>
          <a href={root+'main/validation/holiday26/TIMETABLE.md'} {...linkProps}>{tr('Retest method','Omtestets metod')}</a>
          <button type="button" onClick={()=>save(retest,'timetable-retest-2026.json')}>{tr('Download retest','Hämta omtest')}</button>
        </div>
      </div>
      <details><summary>{tr('Why 196 stop lookups stayed open','Varför 196 hållplatsfrågor saknar svar')}</summary>
        <p>{tr('Trying archive names separately exposed seven conflicts on airport trips. The other 40 Ronneby cases have estimated regional times. On line 561 the regional code means signalling the driver. None of these checks changes the first score.',
          'En separat kontroll med arkivnamn visade sju konflikter på flygplatsturer. För övriga 40 fall i Ronneby är tiderna i regionfilen ungefärliga. För linje 561 betyder koden att resenären ska ge föraren en signal. Det första resultatet är oförändrat.')}</p>
        <div className="holiday-links">
          {['X126','X001','X282'].map(id=><a key={id} href={resultsURL(lang)+'&case='+id}>{tr('Review','Granska')} {id}</a>)}
        </div>
      </details>
      <details><summary>{tr('Study design and limits','Så gjordes testet')}</summary>
        <p>{tr('The 430 questions cover nine new stop pairs and 144 timetable columns. Several questions concern the same bus. The two timetable formats and the archives may share errors. Only 141 of the 183 unchanged times received a quiet decision. The remaining 42 had no answer.',
          'De 430 frågorna gäller nio nya hållplatspar och 144 tidtabellskolumner. Flera frågor gäller samma buss. Tidtabeller och arkiv kan ha gemensamma fel. Av 183 oförändrade tider fick 141 rätt besked. De övriga 42 saknade svar.')}</p>
        <p>{tr('The 3 and 10 December archive editions use the actual service dates. Both holidays follow the Sunday timetable. This study measures scheduled times. It cannot verify that any bus ran.',
          'Arkiven från 3 och 10 december använder de faktiska resdagarna. Söndagstidtabell gäller båda helgdagarna. Testet avser planerade tider. Det visar inte om bussen gick.')}</p>
        <div className="holiday-links">{[
          ['d3947779e361c277ca8d7eaf6033983e84056b16','PLAN.md',tr('Test plan','Testplan')],
          ['03c9d128a19d38fc36bf48e7ce7abe260005308a','READINGS.md',tr('Timetable readings','Tidtabellsunderlag')],
          ['5f9eb50265d6e0e44e1fd3913fe188885ec6c670','first.json',tr('Original predictions','Ursprungliga svar')],
          ['main','README.md',tr('Results and reproduction','Resultat och metod')],
        ].map(([commit,file,label])=><a {...linkProps} key={file} href={root+commit+'/validation/holiday26/'+file}>{label}<ArrowUpRight size={14} aria-hidden/></a>)}</div>
      </details>
    </section>
    <div className="holiday-groups" role="group" aria-label={tr('Corridor','Sträcka')}>
      {(['all',...groups] as const).map(key=><button type="button" key={key} aria-pressed={period===key} onClick={()=>choice(key)}>
        <b>{key==='all'?tr('All questions','Alla frågor'):name[key]+' · '+results.groups[key].cases[0].route}</b>
        <span>{key==='all'?tr('Three comparisons','Tre jämförelser'):results.groups[key].dates.map(printedDate).join(' → ')}</span>
      </button>)}
    </div>
    <div className="holiday-stats">
      <p>{tr('Answered','Besvarade')} <b>{scoped.decided} / {scoped.labelled}</b> · {tr('Open','Öppna')} <b>{scoped.labelled-scoped.decided}</b></p>
      <button type="button" onClick={()=>save(results,'christmas-2026.json')}><ArrowDownToLine size={16} aria-hidden/>{tr('Download all 430 results','Hämta alla 430 resultat')}</button>
    </div>
    <div className="acc-tools">
      <h2>{tr('Departure evidence','Underlag per avgång')} <small role="status">{matches.length} / {dated.length}</small></h2>
      <select aria-label={tr('Result','Resultat')} value={filter} onChange={e=>{reset();setFilter(e.target.value)}}>
        <option value="">{tr('All outcomes','Alla resultat')}</option>
        {Object.keys(description).map(k=><option key={k} value={k}>{description[k]} ({dated.filter(r=>r.c.outcome===k).length})</option>)}
      </select>
      <label><Search size={16} aria-hidden/><input type="search" maxLength={100} value={query} aria-label={tr('Find a departure','Sök avgång')}
        placeholder={tr('Stop, time or ID','Hållplats, tid eller ID')} onChange={e=>{reset();setQuery(e.target.value)}}/></label>
    </div>
    {c && group && entry ? <div className="acc-grid">
      <div className="acc-list">
        {matches.slice(offset,offset+pageSize).map(({c:item})=><button key={item.id} aria-pressed={c.id===item.id}
          onClick={()=>select(item.id)}><b>{item.route}</b><span>{item.from}<small>{item.before} · {item.id}</small></span>
          <span className={'acc-chip '+item.outcome}>{description[item.outcome]}</span></button>)}
        <div className="acc-step"><button disabled={!index} aria-label={tr('Previous departure','Föregående avgång')}
          onClick={()=>{select(matches[index-1].c.id)}}><ChevronLeft size={18}/></button>
          <span aria-live="polite">{index+1} / {matches.length}</span>
          <button disabled={index+1===matches.length} aria-label={tr('Next departure','Nästa avgång')}
           onClick={()=>{select(matches[index+1].c.id)}}><ChevronRight size={18}/></button></div>
      </div>
      <article key={c.id} className="acc-evidence">
        <div className="acc-tagline"><a href={resultsURL(lang)+'&case='+c.id}>{name[entry.key]} · {c.route} · {c.id} <Link2 size={15} aria-hidden/></a>
          <span className={'acc-chip '+c.outcome}>{description[c.outcome]}</span></div>
        <h3>{c.from} <span>→</span> {c.to}</h3>
        <div className="acc-clocks">
          <div>{printedDate(group.dates[0])}<strong>{c.before}</strong></div>
          <div>{printedDate(group.dates[1])} · {tr('Timetable','Tidtabell')}<strong>{c.retained?tr('Same minute','Samma tid'):tr('Changed','Ändrad')}</strong></div>
        </div>
        <p>{boardingExplanation(c.reason,lang)}</p>
        {c.split && <p>{tr('Two records meet at','Två turer möts vid')} <b>{c.split.stop} · {c.split.at}</b>.
          {' '}{tr('The first test could not verify the connection.','Första testet kunde inte bekräfta anslutningen.')}</p>}
        <p><b>{group.agency}</b> · {tr('First printed option from','Första tid enligt tidtabell från')} {c.before}
          {' · '}<b>{c.firstAfter??tr('None in scope','Ingen i urvalet')}</b></p>
        <div className="holiday-links">{group.dates.map((day,i)=><a {...linkProps} key={day} href={group.source.url+'#page='+c.pages[i]}>
          {printedDate(day)} · {en?'p.':'s.'} {c.pages[i]}<ArrowUpRight size={14} aria-hidden/></a>)}
          <a {...linkProps} href={results.notice}>{tr('Holiday service','Helgtrafik')}<ArrowUpRight size={14} aria-hidden/></a>
        </div>
        {followup&&<DatedEvidence entry={followup} lang={lang} compact/>}
        {regional&&<RegionalJourney entry={regional} lang={lang} compact/>}
        <NameReview id={c.id} lang={lang}/>
        <Replay key={c.id} lang={lang} period={entry.key} group={group} c={c}/>
      </article>
    </div>:<div className="holiday-empty"><p role="status">{tr('No departures match these filters.','Inga avgångar matchar filtren.')}</p>
      <button type="button" onClick={()=>choice('all')}>{tr('Show all departures','Visa alla avgångar')}</button></div>}
  </div>
}
