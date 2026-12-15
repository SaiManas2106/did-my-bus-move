import {useEffect,useRef,useState} from 'react'
import {ArrowDownToLine,ArrowUpRight,ChevronLeft,ChevronRight,Link2,Search} from 'lucide-react'
import type {Language} from './schedule.ts'
import {boardingExplanation} from './boardingText.ts'
import {scalePath,readScale,followUp,scaleQuestion} from './scaleStudy.ts'
import type original from '../validation/scale/result.json'
import packed from '../validation/scale/display.json'
import second from '../validation/scale/retest.json'
import review from '../validation/scale/review.json'
import './holidayStudy.css'
import './forward.css'
import './scaleStudy.css'

const first={...packed.data,groups:packed.data.groups.map(g=>({...g,cases:g.cases.map(values=>
  Object.fromEntries(packed.fields.map((k,i)=>[k,values[i]])))}))} as typeof original
const guide='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/scale/'
const external={target:'_blank',rel:'noopener noreferrer'}
const changes=new Map(second.changes.map(r=>[r.id,r]))
const findings=new Map(review.cases.map(r=>[r.id,r]))
type Finding=typeof review.cases[number]
type Scope='study'|'external'|'unresolved'
const scopes:Record<Scope,(finding:Finding)=>boolean>={
  study:f=>!f.external&&f.answer!=='held',
  external:f=>f.external,
  unresolved:f=>f.answer==='held',
}
const other=review.external.changed+review.external.same
const rows=first.groups.flatMap((group,i)=>group.cases.map(c=>{
  const update=changes.get(c.id)
  const answer=update?.answer??(c.decision==='quiet'?'same':c.decision==='warn'?'changed':'held')
  return {i,group,c,answer,update,finding:findings.get(c.id)}
}))
type Row=typeof rows[number]
const url=(lang:Language,id:string)=>'/?view=accuracy&lang='+lang+'&study=scale'+(id?'&case='+encodeURIComponent(id):'')
const clean=(s:string)=>s.normalize('NFC').trim().toLowerCase()
const requested=new URLSearchParams(location.search).get('case')??''

function ReviewNote({finding,lang}:{finding:Finding,lang:Language}){
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const notes:Record<string,string>={
    planner:tr('Direct planner searches confirm the original boarding. Four national editions and the planner agree on the later timetable.',
      'Direktsökningar i reseplaneraren bekräftar den ursprungliga avgången. Fyra nationella utgåvor och reseplaneraren stämmer överens för det senare datumet.'),
    reverseOnly:tr('The bus at this minute on the later date has already passed the destination.',
      'Bussen vid samma minut på det senare datumet har redan passerat resmålet.'),
    weekdayOnly:tr('The holiday follows the Sunday timetable. The operator lists no Sunday service for this journey.',
      'På helgdagen gäller söndagstidtabellen. Trafikföretaget anger att resan saknar söndagstrafik.'),
    eveningOnly:tr('The later timetable shows evening service only. The morning minute is absent.',
      'Den senare tidtabellen visar bara kvällstrafik. Morgonavgången saknas.'),
    externalSchedule:tr('Two editions agree on this direct journey. It is excluded from Blekingetrafiken’s coverage.',
      'Två utgåvor ger samma besked om direktresan. Den räknas inte in i Blekingetrafikens täckning.'),
    originalMissing:tr('The original timetable shows 05:50 from Tingsryd. Both files and the planner show 05:55.',
      'Den ursprungliga tidtabellen visar 05:50 från Tingsryd. Båda filerna och reseplaneraren visar 05:55.'),
    boardingRestricted:tr('The files prohibit boarding here at the printed time. A listed call alone cannot confirm a journey.',
      'Enligt filerna är påstigning inte tillåten här vid den tryckta tiden. En angiven hållplatstid räcker inte för att bekräfta en resa.'),
    footnote:tr('All five questions about this departure remain open. No advice is issued.',
      'Alla fem frågor om den här turen är fortfarande öppna. Inga råd ges.'),
  }
  const outcome=finding.answer==='held'?tr('Unresolved','Olöst'):finding.answer==='same'?
    tr('Same minute','Samma minut'):tr('Minute missing','Avgångsminuten saknas')
  return <div className="scale-note" data-reason={finding.reason} data-unresolved={finding.answer==='held'}>
    <strong>{finding.external?tr('Kronoberg only','Endast Kronoberg'):tr('Follow-up','Uppföljning')} · {outcome}</strong>
    <p>{notes[finding.reason]}</p>
    <a href={guide+(finding.reason==='planner'?'RECOVERY':'RESIDUAL')+'.md'} {...external}>
      {tr('Follow-up evidence','Underlag för uppföljningen')} <ArrowUpRight size={14} aria-hidden/></a>
  </div>
}

function Replay({row,lang}:{row:Row,lang:Language}){
  const {group,c,i,update,answer}=row
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const [status,set]=useState<'ready'|'checking'|'verified'|'failed'>('ready')
  const [names,show]=useState('')
  const active=useRef<AbortController|null>(null)
  useEffect(()=>()=>{active.current?.abort();active.current=null},[])
  if(['outsideAgency','emptyDay'].includes(c.reason))return null
  async function run(){
    active.current?.abort()
    const job=new AbortController()
    active.current=job
    const timeout=setTimeout(()=>job.abort(),15000)
    set('checking')
    show('')
    try{
      const response=await fetch('/'+scalePath(i),{mode:'same-origin',cache:'no-store',redirect:'error',signal:job.signal})
      const r=followUp(await readScale(response,i),scaleQuestion(group,c))
      if(r.original.reason!==c.reason||r.original.decision!==c.decision||r.answer!==answer||
         r.method!==(update?.method??'first')||r.reason!==(update?.reason??c.reason)||
         r.translated!==!!update?.translated||job.signal.aborted)throw Error('Different answer')
      if(active.current===job){
        set('verified')
        if(r.translated)show(r.from+' → '+r.to)
      }
    }catch{if(active.current===job)set('failed')}
    finally{clearTimeout(timeout)}
  }
  return <div className="holiday-replay">
    <button type="button" disabled={status==='checking'} onClick={()=>void run()}>
      {status==='checking'?tr('Checking…','Kontrollerar…'):tr('Replay both checks','Kör båda kontrollerna')}</button>
    <span role="status" data-replay={status}>
      {status==='verified'?tr('Verified file. Both results reproduced.','Verifierad fil. Båda resultaten återskapades.'):
       status==='failed'?tr('Could not verify the file or results.','Filen eller resultaten kunde inte verifieras.'):''}
      {names&&<strong>{names}</strong>}
    </span>
  </div>
}

export default function ScaleStudy({lang,save}:{lang:Language,save:(data:object,name:string)=>void}){
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const [line,setLine]=useState('')
  const [term,setTerm]=useState('')
  const [filter,setFilter]=useState('')
  const [scope,setScope]=useState<Scope|''>('')
  const [selected,select]=useState(requested)
  const filtered=rows.filter(({group,c,answer,update,finding})=>
    (!scope||(finding&&scopes[scope](finding)))&&
    (!line||group.route===line)&&(!filter||answer===filter||update?.method===filter)&&
    clean([c.id,c.from,c.to,c.time,group.area].join(' ')).includes(clean(term)))
  const index=selected?filtered.findIndex(({c})=>c.id===selected):0
  const page=Math.floor(Math.max(index,0)/6)*6
  const row=filtered[index],c=row?.c
  const names:Record<string,string>={changed:tr('Changed','Ändrad'),same:tr('Same minute','Samma tid'),held:tr('Held','Öppen')}
  const score=second.scores
  function pick(id=''){
    select(id)
    history.replaceState(null,'',url(lang,id))
  }
  function reset(next:Scope|''=''){setScope(next);setTerm('');setFilter('');setLine('');pick()}
  const date=(day:string)=>new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',
    {timeZone:'UTC',day:'numeric',month:'short',year:'numeric'}).format(new Date(day))
  const status=(answer:string)=> <span className={'acc-chip '+(answer==='changed'?'hit':answer==='same'?'correctQuiet':'missing')}>
    {names[answer]}</span>
  const percent=(n:number)=>new Intl.NumberFormat(lang==='en'?'en-GB':'sv-SE',{maximumFractionDigits:2}).format(n)+'%'
  const title=tr('How many journeys could we check?','Hur många resor kunde vi kontrollera?')
  const views:[Scope,string,string][]=[
    ['study',tr('Additional answers','Fler svar'),String(review.added)],
    ['external',tr('Kronoberg · line 240','Kronoberg · linje 240'),String(other+review.external.held)],
    ['unresolved',tr('Unresolved in total','Olösta totalt'),String(review.unresolved)],
  ]
  const methods:Record<string,string>={
    name:tr('Verified stop names','Kontrollerade hållplatsnamn'),
    proof:tr('Checked every direction and duplicate','Granskade båda riktningarna och dubbletter'),
    veto:tr('Unclear holiday service · no advice','Oklar helgtrafik · inget råd')}
  return <div className="wrap acc-main holiday-study forward-study scale-study">
    <section className="holiday-head" aria-labelledby="scale-title">
      <h2 id="scale-title">{title}</h2>
      <p>{tr('68 new stop pairs across 12 timetables. Each question checks one boarding minute. Several questions can refer to the same bus.',
        '68 nya hållplatspar i 12 tidtabeller. Varje fråga gäller en avgångsminut. Flera frågor kan gälla samma buss.')}</p>
      <div className="scale-bars">{[first.scores,score].map((s,i)=><div key={i}>
        <span>{i?tr('Retest on the same questions','Omtest med samma frågor'):tr('First test','Första testet')}</span>
        <b>{s.answered} / {s.questions} · {percent(s.coverage)}</b>
        <meter min={0} max={s.questions} value={s.answered} aria-label={i?tr('Retest coverage','Täckning vid omtest'):tr('First coverage','Första testets täckning')}/>
      </div>)}</div>
      <p>{tr('The first run produced five additional warnings that the holiday note could not verify. All five are withheld in the retest.',
        'Första testet gav ytterligare fem varningar som inte kunde bekräftas med helgnoten. Alla fem hålls tillbaka i omtestet.')}</p>
      <dl>
        <div><dt>{tr('Changes found','Hittade ändringar')}</dt><dd>{score.detected} / {first.scores.changed}</dd></div>
        <div><dt>{tr('Same minute','Samma minut')}</dt><dd>{score.confirmed} / {first.scores.retained}</dd></div>
        <div><dt>{tr('False warnings','Falska varningar')}</dt><dd>{score.falseWarnings}</dd></div>
        <div><dt>{tr('Wrong confirmations','Felaktiga besked')}</dt><dd>{score.falseConfirmations}</dd></div>
      </dl>
      <div className="holiday-scope">
        <b>{tr('Still below the 95% target','Fortfarande under målet på 95 %')} · {score.held} {tr('unanswered','utan svar')}</b>
        <p>{tr('The retest reuses these journeys. It cannot predict accuracy on other routes. This is schedule research only. No passenger alerts.',
          'Omtestet använder samma resor. Det visar inte träffsäkerheten på andra linjer. Testet gäller bara tidtabeller. Inga varningar skickas.')}</p>
      </div>
      <div className="holiday-links">
        <a href={url(lang,'S2304')}>{tr('Review the 22:15','Granska turen kl. 22:15')}</a>
        <a href={guide+'README.md'} {...external}>{tr('Method and results','Metod och resultat')}<ArrowUpRight size={14} aria-hidden/></a>
      </div>
    </section>
    <section className="scale-review" aria-labelledby="review-title">
      <div className="holiday-stats">
        <h2 id="review-title">{tr('Separate review of','Separat granskning av')} {review.reviewed} {tr('held questions','öppna frågor')}</h2>
        <button type="button" onClick={()=>save(review,'timetable-follow-up.json')}>
          <ArrowDownToLine size={16} aria-hidden/>{tr('Download follow-up','Hämta uppföljning')}</button>
      </div>
      <p><strong>{review.supported} / {review.questions} · {percent(review.coverage)}</strong> {tr(
        'have timetable support after checking additional sources. The automated retest stays at',
        'har stöd i tidtabellerna efter granskning av fler källor. Det automatiska omtestet ligger kvar på')} {percent(score.coverage)}.</p>
      <p>{review.held} {tr('remain outside Blekingetrafiken’s coverage or unconfirmed. A separate check of Kronoberg line 240 answered',
        'frågor gäller en annan operatör eller saknar bekräftelse. En separat kontroll av Kronobergs linje 240 gav svar på')}{' '}
        {other} / {other+review.external.held}. {tr('The nine unresolved questions include three on that line.',
        'Tre av de nio olösta frågorna gäller den linjen.')}</p>
      <div className="scale-views" role="group" aria-label={tr('Filter by follow-up','Filtrera efter uppföljning')}>
        {views.map(([key,label,total])=><button type="button" key={key} aria-pressed={scope===key}
          aria-controls="scale-results" onClick={()=>reset(scope===key?'':key)}>
          <b>{total}</b>{label}</button>)}
      </div>
    </section>
    <div className="holiday-stats">
      {scope?<button type="button" onClick={()=>reset()}>{tr('Clear follow-up filter','Rensa uppföljningsfilter')}</button>:
        <p>{tr('Automated retest results','Resultat från det automatiska omtestet')}</p>}
      <button type="button" onClick={()=>save({first,retest:second},'timetable-checks.json')}><ArrowDownToLine size={16} aria-hidden/>{tr('Download both tests','Hämta båda testerna')}</button>
    </div>
    <div className="acc-tools">
      <h2>{tr('Boarding questions','Avgångsfrågor')} <small role="status" id="scale-results">{filtered.length} / {rows.length}</small></h2>
      <select aria-label={tr('Line','Linje')} value={line} onChange={e=>{setLine(e.target.value);pick()}}>
        <option value="">{tr('All lines','Alla linjer')}</option>
        {[...new Set(first.groups.map(g=>g.route))].sort((a,b)=>Number(a)-Number(b)).map(k=><option key={k}>{k}</option>)}
      </select>
      <select aria-label={tr('Retest result','Omtestets resultat')} value={filter} onChange={e=>{setFilter(e.target.value);pick()}}>
        <option value="">{tr('All results','Alla resultat')}</option>
        {Object.keys(names).map(k=><option key={k} value={k}>{names[k]}</option>)}
        <option value="veto">{tr('Holiday dispute','Oklar helgtrafik')}</option>
      </select>
      <label><Search size={16} aria-hidden/><input type="search" value={term} maxLength={100} aria-label={tr('Find a departure','Sök avgång')}
        placeholder={tr('Stop, time or ID','Hållplats, tid eller ID')} onChange={e=>{setTerm(e.target.value);pick()}}/></label>
    </div>
    {row&&c?<div className="acc-grid">
      <div className="acc-list">
        {filtered.slice(page,page+6).map(({c:item,group,answer})=><button type="button" key={item.id} aria-pressed={item.id===c.id} onClick={()=>pick(item.id)}>
          <b>{group.route}</b><span>{item.from}<small>{item.time} · {item.id}</small></span>{status(answer)}</button>)}
        <div className="acc-step">
          <button type="button" disabled={index===0} aria-label={tr('Previous departure','Föregående avgång')} onClick={()=>pick(filtered[index-1].c.id)}><ChevronLeft size={18}/></button>
          <span aria-live="polite">{index+1} / {filtered.length}</span>
          <button type="button" disabled={index===filtered.length-1} aria-label={tr('Next departure','Nästa avgång')} onClick={()=>pick(filtered[index+1].c.id)}><ChevronRight size={18}/></button>
        </div>
      </div>
      <article className="acc-evidence" key={c.id}>
        <div className="acc-tagline"><a href={url(lang,c.id)}>{tr('Line','Linje')} {row.group.route} · {c.id} <Link2 size={15} aria-hidden/></a>
          <span className="scale-outcome">{tr('Retest','Omtest')} {status(row.answer)}</span></div>
        <h3>{c.from} → {c.to}</h3>
        <div className="acc-clocks">
          <div>{date(row.group.dates[0])}<strong>{c.time}</strong></div>
          <div>{date(row.group.dates[1])} · {tr('Timetable','Tidtabell')}<strong>{c.retained===null?tr('Unclear','Oklart'):names[c.retained?'same':'changed']}</strong></div>
        </div>
        <p>{tr('First answer','Första svar')} · {c.decision==='warn'?tr('Warning','Varning'):names[c.decision==='quiet'?'same':'held']}</p>
        {row.update&&<p><b>{methods[row.update.method]}</b></p>}
        {c.retained===null?<p>{tr('The 22:15 service has a holiday footnote. The printed Sunday column and the dated journey search do not establish the same service for 26 December.',
          'Turen kl. 22:15 har en helgnot. Söndagskolumnen och resesökningen ger olika besked för den 26 december.')}</p>:
         row.group.route==='8'?<p>{tr('Four December editions omit daytime line 8 trips on 17–20 December. The planner lists service on the 19th. The missing records cannot establish a cancellation.',
          'Fyra decemberutgåvor saknar dagturer på linje 8 den 17–20 december. Reseplaneraren visar trafik den 19 december. Luckan visar inte att turen är inställd.')}</p>:
         row.answer==='held'&&<p>{c.reason==='emptyDay'?tr('No journeys on the later day in the selected file. A missing day cannot prove cancellation.',
           'Inga turer på den senare dagen i filen. En tom dag bevisar inte att turen är inställd.'):
          c.reason==='outsideAgency'?tr('The selected operator’s files contain no line 240.','Det valda trafikföretagets filer saknar linje 240.'):
          boardingExplanation(row.update?.reason??c.reason,lang)}</p>}
        {row.finding&&<ReviewNote finding={row.finding} lang={lang}/>}
        <div className="holiday-links">
          <a href={row.group.source.url+'#page='+c.page} {...external}>{tr('Timetable','Tidtabell')} · {c.page}<ArrowUpRight size={14} aria-hidden/></a>
          {row.group.route==='8'&&<a href={guide+'EIGHT.md'} {...external}>{tr('Compare editions','Jämför utgåvor')}<ArrowUpRight size={14} aria-hidden/></a>}
          {c.retained===null&&<a href={guide+'LATE.md'} {...external}>{tr('Dated searches','Sökningar per datum')}<ArrowUpRight size={14} aria-hidden/></a>}
          <a href={guide+(row.group.area==='Regional'?'REGIONAL':'URBAN')+'_READINGS.md'} {...external}>{tr('Source notes','Källanteckningar')}<ArrowUpRight size={14} aria-hidden/></a>
        </div>
        <Replay row={row} lang={lang}/>
      </article>
    </div>:<div className="holiday-empty"><p role="status">{tr('No matching journey','Ingen matchande resa')}</p>
      <button type="button" onClick={()=>reset()}>{tr('Show all departures','Visa alla avgångar')}</button></div>}
  </div>
}
