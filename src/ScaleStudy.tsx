import {useEffect,useRef,useState} from 'react'
import {ArrowDownToLine,ArrowUpRight,ChevronLeft,ChevronRight,Link2,Search} from 'lucide-react'
import type {Language} from './schedule.ts'
import {boardingExplanation} from './boardingText.ts'
import {scalePath,readScale,followUp,scaleQuestion} from './scaleStudy.ts'
import type original from '../validation/scale/result.json'
import packed from '../validation/scale/display.json'
import second from '../validation/scale/retest.json'
import './holidayStudy.css'
import './forward.css'
import './scaleStudy.css'

const first={...packed.data,groups:packed.data.groups.map(g=>({...g,cases:g.cases.map(values=>
  Object.fromEntries(packed.fields.map((k,i)=>[k,values[i]])))}))} as typeof original
const guide='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/scale/'
const external={target:'_blank',rel:'noopener noreferrer'}
const changes=new Map(second.changes.map(r=>[r.id,r]))
const rows=first.groups.flatMap((group,i)=>group.cases.map(c=>{
  const update=changes.get(c.id)
  const answer=update?.answer??(c.decision==='quiet'?'same':c.decision==='warn'?'changed':'held')
  return {i,group,c,answer,update}
}))
type Row=typeof rows[number]
const url=(lang:Language,id:string)=>'/?view=accuracy&lang='+lang+'&study=scale'+(id?'&case='+encodeURIComponent(id):'')
const clean=(s:string)=>s.normalize('NFC').trim().toLowerCase()
const requested=new URLSearchParams(location.search).get('case')??''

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
  const [selected,select]=useState(requested)
  const filtered=rows.filter(({group,c,answer,update})=>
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
  function reset(){setTerm('');setFilter('');setLine('');pick()}
  const date=(day:string)=>new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',
    {timeZone:'UTC',day:'numeric',month:'short',year:'numeric'}).format(new Date(day))
  const status=(answer:string)=> <span className={'acc-chip '+(answer==='changed'?'hit':answer==='same'?'correctQuiet':'missing')}>
    {names[answer]}</span>
  const percent=(n:number)=>new Intl.NumberFormat(lang==='en'?'en-GB':'sv-SE',{maximumFractionDigits:2}).format(n)+'%'
  const title=tr('How many journeys could we check?','Hur många resor kunde vi kontrollera?')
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
    <div className="holiday-stats">
      <p>{tr('Results after review','Resultat efter granskning')}</p>
      <button type="button" onClick={()=>save({first,retest:second},'timetable-checks.json')}><ArrowDownToLine size={16} aria-hidden/>{tr('Download both tests','Hämta båda testerna')}</button>
    </div>
    <div className="acc-tools">
      <h2>{tr('Boarding questions','Avgångsfrågor')} <small role="status">{filtered.length} / {rows.length}</small></h2>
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
          {status(row.answer)}</div>
        <h3>{c.from} → {c.to}</h3>
        <div className="acc-clocks">
          <div>{date(row.group.dates[0])}<strong>{c.time}</strong></div>
          <div>{date(row.group.dates[1])} · {tr('Timetable','Tidtabell')}<strong>{c.retained===null?tr('Unclear','Oklart'):names[c.retained?'same':'changed']}</strong></div>
        </div>
        <p>{tr('First answer','Första svar')} · {c.decision==='warn'?tr('Warning','Varning'):names[c.decision==='quiet'?'same':'held']}</p>
        {row.update&&<p><b>{methods[row.update.method]}</b></p>}
        {c.retained===null?<p>{tr('The 22:15 service has a holiday footnote. The printed Sunday column and the dated journey search do not establish the same service for 26 December.',
          'Turen kl. 22:15 har en helgnot. Söndagskolumnen och resesökningen ger olika besked för den 26 december.')}</p>:
         row.group.route==='8'?<p>{tr('Three December editions omit daytime line 8 trips on 17–20 December. The planner lists service on the 19th. The missing records cannot establish a cancellation.',
          'Tre decemberutgåvor saknar dagturer på linje 8 den 17–20 december. Reseplaneraren visar trafik den 19 december. Luckan visar inte att turen är inställd.')}</p>:
         row.answer==='held'&&<p>{c.reason==='emptyDay'?tr('No journeys on the later day in the selected file. A missing day cannot prove cancellation.',
           'Inga turer på den senare dagen i filen. En tom dag bevisar inte att turen är inställd.'):
          c.reason==='outsideAgency'?tr('The selected operator’s files contain no line 240.','Det valda trafikföretagets filer saknar linje 240.'):
          boardingExplanation(row.update?.reason??c.reason,lang)}</p>}
        <div className="holiday-links">
          <a href={row.group.source.url+'#page='+c.page} {...external}>{tr('Timetable','Tidtabell')} · {c.page}<ArrowUpRight size={14} aria-hidden/></a>
          {row.group.route==='8'&&<a href={guide+'EIGHT.md'} {...external}>{tr('Compare editions','Jämför utgåvor')}<ArrowUpRight size={14} aria-hidden/></a>}
          {c.retained===null&&<a href={guide+'LATE.md'} {...external}>{tr('Dated searches','Sökningar per datum')}<ArrowUpRight size={14} aria-hidden/></a>}
          <a href={guide+(row.group.area==='Regional'?'REGIONAL':'URBAN')+'_READINGS.md'} {...external}>{tr('Source notes','Källanteckningar')}<ArrowUpRight size={14} aria-hidden/></a>
        </div>
        <Replay row={row} lang={lang}/>
      </article>
    </div>:<div className="holiday-empty"><p role="status">{tr('No matching journey','Ingen matchande resa')}</p>
      <button type="button" onClick={reset}>{tr('Show all departures','Visa alla avgångar')}</button></div>}
  </div>
}
