import {useState} from 'react'
import {ArrowDownToLine,ArrowUpRight,ChevronLeft,ChevronRight,Link2,Search} from 'lucide-react'
import type {Language} from './schedule.ts'
import {boardingExplanation} from './boardingText.ts'
import type original from '../validation/departures/result.json'
import packed from '../validation/departures/display.json'
import type reviewed from '../validation/departures/retest.json'
import follow from '../validation/departures/review-display.json'
import audit from '../validation/departures/followup.json'
import './holidayStudy.css'
import './departureStudy.css'

const first={...packed.data,groups:packed.data.groups.map(g=>({...g,cases:g.cases.map(values=>
  Object.fromEntries(packed.fields.map((k,i)=>[k,values[i]])))}))} as typeof original
const retest={...follow.data,cases:follow.data.cases.map(values=>
  Object.fromEntries(follow.fields.map((k,i)=>[k,values[i]])))} as typeof reviewed
const updates=new Map(retest.cases.map(c=>[c.id,c]))
const audited=new Map(audit.cases.map(c=>[c.id,c]))
const followupSwedish:Record<string,string>={
  'Matching Skånetrafiken timetable minute outside the bus checker’s scope.':
    'Samma avgångstid hos Skånetrafiken. Trafiken ingår inte i försöket.',
  'No boarding at this minute in either later timetable.':
    'Ingen påstigning vid den här tiden i någon av utgåvorna för det senare datumet.',
  'All 33 line 4 journeys bypass Amiralen on the target date.':
    'Ingen av de 33 turerna på linje 4 stannar vid Amiralen den dagen.',
  'Both releases confirm the earlier trip but no later direct boarding at that minute.':
    'Båda utgåvorna visar den tidigare resan men ingen direktresa vid samma tid på det senare datumet.',
  'An earlier service ends short of the destination.':'En tidigare tur slutar före målet.',
  'Conflicting sources for the 22:25 journey.':'Olika besked om turen 22:25.',
  'Both Skånetrafiken extracts show a minute later than print on both days.':
    'Båda utdragen för Skånetrafiken visar en minut senare än den tryckta tiden båda dagarna.',
  'Neither release confirms the original boarding minute.':'Ingen av utgåvorna bekräftar den ursprungliga tiden.',
  'Both releases show the same direct boarding minute.':'Båda utgåvorna visar samma avgångstid för direktresan.',
}
const all=first.groups.flatMap(group=>group.cases.map(c=>{
  const update=updates.get(c.id)!
  const error=c.answer!=='held'&&((c.answer==='same')!==c.retained)
  return {group,c,update,error,extra:audited.get(c.id)}
}))
const address=(lang:Language,id:string)=>'/?view=accuracy&lang='+lang+'&study=departures'+(id?'&case='+encodeURIComponent(id):'')
const docs='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/departures/'
const ext={target:'_blank',rel:'noopener noreferrer'}
const clean=(s:string)=>s.normalize('NFC').trim().toLowerCase()
const requested=new URLSearchParams(location.search).get('case')??''

export default function DepartureStudy({lang,save}:{lang:Language,save:(data:object,name:string)=>void}){
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const fmt=new Intl.NumberFormat(lang==='en'?'en-GB':'sv-SE',{maximumFractionDigits:2})
  const date=(s:string)=>new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',{
    day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(s))
  const [line,route]=useState(''),[filter,change]=useState(''),[term,search]=useState('')
  const [selected,select]=useState(requested||'D1921')
  function choose(id=''){
    select(id)
    history.replaceState(null,'',address(lang,id))
  }
  function reset(){route('');change('');search('');choose('D1921')}
  const entries=all.filter(({group,c,update,error,extra})=>{
    if(line&&group.route!==line)return false
    const matches=()=>{
      switch(filter){
        case '':return true
        case 'error':return error
        case 'guarded':return update.guarded==='held'
        case 'added':return update.guarded==='held'&&update.answer!=='held'
        case 'local':return extra&&!extra.external&&extra.answer!=='held'
        case 'outside':return extra?.external&&extra.answer!=='held'
        case 'open':return extra?.answer==='held'
        default:return update.answer===filter
      }
    }
    return matches()&&
      clean([c.id,c.from,c.to,c.time,group.area].join(' ')).includes(clean(term))
  })
  const index=selected?entries.findIndex(({c})=>c.id===selected):0
  const offset=Math.floor(Math.max(index,0)/5)*5
  const row=entries[index],c=row?.c,group=row?.group,update=row?.update
  const extra=row?.extra
  const status=(s:string,err=false)=>{
    const label=err?tr('False warning','Falsk varning'):s==='held'?tr('Held','Öppen'):
      s==='same'?tr('Same minute','Samma tid'):tr('Changed','Ändrad')
    return <span className={'acc-chip '+(err?'falseWarning':s==='held'?'held':'hit')}>{label}</span>
  }
  const metrics=[
    [tr('Original test','Första testet'),first.scores.answer],
    [tr('With current safeguards','Med dagens säkerhetskontroller'),retest.guarded],
    [tr('After schedule review','Efter tidtabellsgranskning'),retest.review],
  ] as const
  const explain=(reason:string)=>{
    const special:Record<string,string>={
      outsideAgency:tr('Line 562 is absent from both operator extracts. A shared line number cannot establish the operator.',
        'Linje 562 saknas i båda utdragen. Ett linjenummer räcker inte för att identifiera trafikföretaget.'),
      reverseOnly:tr('A bus at the same time had already passed the destination. Both files confirm the direction.',
        'En buss vid samma tid hade redan passerat målet. Båda filerna bekräftar riktningen.'),
      duplicateCheck:tr('The duplicate trips agree at these stops. The later timetable has an earlier and a later departure, with no direct boarding at this minute.',
        'Dubbletterna stämmer vid hållplatserna. Den nya tidtabellen har en tidigare och en senare avgång men ingen direktresa vid den här tiden.'),
      datedService:tr('The planner and timetable records were checked across the stop at Dalby.',
        'Reseplaneraren och tidtabellsuppgifterna kontrollerades för resan via Dalby.'),
    }
    return special[reason]??boardingExplanation(reason,lang)
  }
  return <div className="wrap acc-main holiday-study departure-study">
    <section className="holiday-head" aria-labelledby="departure-title">
      <h2 id="departure-title">{tr('One false warning on line 5','En falsk varning på linje 5')}</h2>
      <p>{tr('The checker flagged the 22:25 from Karlskrona centrum on 1 January. The printed timetable lists the trip. The dated planner and both timetable files leave it out.',
        'Kontrollen varnade för 22:25 från Karlskrona centrum den 1 januari. Den tryckta tabellen visar turen. Den saknas i reseplaneraren och i båda filerna för resdagen.')}</p>
      <div className="departure-metrics">{metrics.map(([title,s])=>
        <div key={title}><b>{title}</b><strong>{fmt.format(s.coverage)}%</strong>
          <span>{s.answered} / {s.questions} {tr('answered','besvarade')}</span>
          <span>{tr('False warnings','Falska varningar')} · {s.falseWarnings}</span>
        </div>)}</div>
      <p>{tr('The safeguard withholds disputed advice. The separate review reuses these questions and never issues alerts. Only the original test and the stop-name trial were locked before scoring.',
        'Vid motstridiga uppgifter visas inget råd. Den separata granskningen återanvänder frågorna och skickar inga varningar. Bara första testet och namnprovet låstes före utvärderingen.')}</p>
      <details className="departure-scope"><summary>{tr('What did we test?','Vad testade vi?')}</summary>
        <p>{tr('Nine timetables were selected in advance. Seven supplied eligible journeys. Lines 121 and 211 only had school runs. A bus can contribute more than one question.',
          'Nio tidtabeller valdes i förväg. Sju gav resor i urvalet. Linjerna 121 och 211 hade bara skolturer. En buss kan ge flera frågor.')}</p>
        <p>{tr('The earlier stop-name rules answered','De tidigare namnreglerna besvarade')} {first.scores.trial.answered} / {all.length}.
          {' '}{tr('They produced the same false warning. The goal is to answer 95% without any wrong advice.',
            'De gav samma falska varning. Målet är att besvara 95 % utan felaktiga råd.')}</p>
        <div className="departure-lines">{retest.lines.map(g=>
          <div key={g.route}><b>{tr('Line','Linje')} {g.route}</b>
            <span>{tr('Original','Första testet')} · {first.groups.find(x=>x.route===g.route)?.scores.answer.answered} / {g.review.questions}</span>
            <span>{tr('Review','Granskning')} · {g.review.answered} / {g.review.questions}</span>
          </div>)}</div>
      </details>
      <div className="departure-audit">
        <b>{tr('Follow-up on the','Uppföljning av')} {audit.reviewed} {tr('withheld answers','öppna frågor')}</b>
        <p>{tr('Additional timetable evidence supports','Ytterligare tidtabellsunderlag stöder')} {audit.added}
          {tr(' more answers within Blekingetrafiken, giving',' fler svar inom Blekingetrafiken, totalt')}
          {' '}<strong>{audit.supported} / {audit.questions} ({fmt.format(audit.coverage)}%)</strong>
          {tr(' with timetable support.',' med stöd i tidtabellen.')}
          {' '}{audit.outsideSupported} {tr('match another operator and','gäller en annan operatör och')} {audit.unresolved}
          {tr(' remain unresolved. The scores above stay unchanged.',' är fortfarande oklara. Resultaten ovan är oförändrade.')}</p>
        <button type="button" onClick={()=>{
          route('');change('open');search('');choose()
          document.getElementById('departure-filter')?.focus()
        }}>
          {tr('Show unresolved questions','Visa olösta frågor')} · {audit.unresolved}</button>
      </div>
      <div className="holiday-links">
        <a href={address(lang,'D1921')}>{tr('Review the 22:25','Granska turen 22:25')}</a>
        <a href={docs+'README.md'} {...ext}>{tr('Method and results','Metod och resultat')}<ArrowUpRight size={14} aria-hidden/></a>
      </div>
    </section>
    <div className="holiday-stats">
      <p>{tr('Schedule comparisons only. No passenger alerts.','Bara tidtabellsjämförelser. Inga varningar skickas.')}</p>
      <button type="button" onClick={()=>save({first,retest,followup:audit},'new-year-review.json')}>
        <ArrowDownToLine size={16} aria-hidden/>{tr('Download results','Hämta resultat')}</button>
    </div>
    <div className="acc-tools">
      <h2>{tr('Boarding questions','Avgångsfrågor')} <small role="status">{entries.length} / {all.length}</small></h2>
      <select aria-label={tr('Line','Linje')} value={line} onChange={e=>{route(e.target.value);choose()}}>
        <option value="">{tr('All lines','Alla linjer')}</option>
        {first.groups.filter(g=>g.cases.length).map(g=><option key={g.route} value={g.route}>{g.route}</option>)}
      </select>
      <select id="departure-filter" aria-label={tr('Result','Resultat')} value={filter} onChange={e=>{change(e.target.value);choose()}}>
        <option value="">{tr('All results','Alla resultat')}</option>
        <option value="error">{tr('Original error','Ursprungligt fel')}</option>
        <option value="guarded">{tr('Held by checker','Utan svar i kontrollen')}</option>
        <option value="added">{tr('Answered in review','Besvarad vid granskning')}</option>
        <option value="held">{tr('Held after review','Öppen efter granskning')}</option>
        <option value="local">{tr('Further evidence','Ytterligare belägg')}</option>
        <option value="outside">{tr('Other operator','Annan operatör')}</option>
        <option value="open">{tr('Unresolved','Olösta frågor')}</option>
        <option value="same">{tr('Same minute','Samma tid')}</option>
        <option value="changed">{tr('Changed minute','Ändrad tid')}</option>
      </select>
      <label><Search size={16} aria-hidden/><input type="search" value={term} maxLength={100}
        aria-label={tr('Find a departure','Sök avgång')} placeholder={tr('Stop, time or ID','Hållplats, tid eller ID')}
        onChange={e=>{search(e.target.value);choose()}}/></label>
    </div>
    {row?<div className="acc-grid">
      <div className="acc-list">
        {entries.slice(offset,offset+5).map(entry=><button type="button" key={entry.c.id}
          aria-pressed={entry.c.id===c.id} onClick={()=>choose(entry.c.id)}>
          <b>{entry.group.route}</b><span>{entry.c.from}<small>{entry.c.time} · {entry.c.id}</small></span>
          {status(((filter==='local'||filter==='outside')&&entry.extra)?entry.extra.answer:entry.update.answer)}</button>)}
        <div className="acc-step">
          <button type="button" disabled={index===0} aria-label={tr('Previous departure','Föregående avgång')}
            onClick={()=>choose(entries[index-1].c.id)}><ChevronLeft size={18}/></button>
          <span aria-live="polite">{index+1} / {entries.length}</span>
          <button type="button" disabled={index===entries.length-1} aria-label={tr('Next departure','Nästa avgång')}
            onClick={()=>choose(entries[index+1].c.id)}><ChevronRight size={18}/></button>
        </div>
      </div>
      <article className="acc-evidence" key={c.id}>
        <div className="acc-tagline"><a href={address(lang,c.id)}>{tr('Line','Linje')} {group.route} · {c.id} <Link2 size={15} aria-hidden/></a>
          <b>{c.time}</b></div>
        <h3>{c.from} → {c.to}</h3>
        <p>{date(group.dates[0])} → {date(group.dates[1])}</p>
        <div className="departure-outcomes">
          <div>{tr('Printed minute','Tryckt avgångstid')}{status(c.retained?'same':'changed')}</div>
          <div>{tr('Original test','Första testet')}{status(c.answer,row.error)}</div>
          <div>{tr('Stop-name trial','Namnprov')}{status(c.trial,c.trial!=='held'&&((c.trial==='same')!==c.retained))}</div>
          <div>{tr('Current checker','Dagens kontroll')}{status(update.guarded)}</div>
          <div>{tr('Separate review','Separat granskning')}{status(update.answer)}</div>
        </div>
        {update.method==='dispute'||row.error?<p className="acc-note">{tr('The sources disagree about this evening service. No warning, confirmation or suggested replacement.',
          'Källorna ger olika besked om kvällsturen. Ingen varning, bekräftelse eller föreslagen ersättningstur.')}</p>:
          <p>{explain(update.reason)}</p>}
        {extra&&<div className="departure-more">
          <strong>{tr('Follow-up','Uppföljning')}</strong>
          <p>{extra.answer==='held'?tr('Still unresolved.','Fortfarande oklart.'):tr('Research only.','Endast för granskning.')}
            {' '}{tr(extra.reason,followupSwedish[extra.reason])}
            {extra.archiveTime&&extra.answer==='held'&&<> {tr('Printed','Tryckt')} {c.time} · {tr('Archive','Arkiv')} {extra.archiveTime}</>}</p>
          <a href={docs+(extra.external?'EXTERNAL':group.route==='5'?'EVENING':'EARLY')+'.md'} {...ext}>
            {tr('Check the evidence','Granska underlaget')} <ArrowUpRight size={14} aria-hidden/></a>
        </div>}
        <div className="holiday-links">
          <a href={group.source.url+'#page='+c.page} {...ext}>{tr('Timetable','Tidtabell')} · {c.page}<ArrowUpRight size={15} aria-hidden/></a>
          <a href={docs+(update.method==='dalby'?'DALBY.md':update.method==='station'?'LOCATIONS.md':'READINGS.md')} {...ext}>
            {tr('Source notes','Källanteckningar')}<ArrowUpRight size={15} aria-hidden/></a>
        </div>
      </article>
    </div>:<div className="holiday-empty"><p role="status">{tr('No matching journey','Ingen matchande resa')}</p>
      <button type="button" onClick={reset}>{tr('Reset filters','Återställ filter')}</button></div>}
  </div>
}
