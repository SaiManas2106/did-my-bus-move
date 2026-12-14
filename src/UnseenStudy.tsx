import {useEffect,useRef,useState} from 'react'
import {ArrowDownToLine,ArrowUpRight,ChevronLeft,ChevronRight,Link2,Search} from 'lucide-react'
import type {Language} from './schedule.ts'
import {comparison,readUnseen,replayUnseen} from './unseen.ts'
import report from '../validation/unseen/result.json'
import './holidayStudy.css'
import './forward.css'

const guide='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/unseen/'
const outgoing={target:'_blank',rel:'noopener noreferrer'}
const rows=Object.values(report.lines).flatMap(group=>group.cases.map(c=>({group,c})))
const address=(lang:Language,id:string)=>'/?view=accuracy&lang='+lang+'&study=unseen'+(id?'&case='+encodeURIComponent(id):'')
const clean=(s:string)=>s.normalize('NFC').trim().toLowerCase()
const start=new URLSearchParams(location.search).get('case')??''
type Row=typeof rows[number]

function Replay({row,lang}:{row:Row,lang:Language}){
  const en=lang==='en'
  const {group,c}=row
  const [state,set]=useState<'ready'|'checking'|'verified'|'failed'>('ready')
  const active=useRef<AbortController|null>(null)
  useEffect(()=>()=>{active.current?.abort();active.current=null},[])
  async function check(){
    active.current?.abort()
    const job=new AbortController()
    active.current=job
    const timer=setTimeout(()=>job.abort(),15000)
    set('checking')
    try{
      const response=await fetch('/'+comparison(c.route),{mode:'same-origin',cache:'no-store',signal:job.signal,redirect:'error'})
      const file=await readUnseen(response,c.route)
      const {diagnostic}=replayUnseen(file,group,c)
      if(diagnostic||job.signal.aborted)throw Error('Different result')
      if(active.current===job)set('verified')
    }catch{if(active.current===job)set('failed')}
    finally{clearTimeout(timer)}
  }
  return <div className="holiday-replay">
    <button type="button" disabled={state==='checking'} onClick={()=>void check()}>
      {state==='checking'?(en?'Checking…':'Kontrollerar…'):(en?'Replay this question':'Kör om frågan')}</button>
    <span role="status" data-replay={state}>
      {state==='verified'?(en?'Verified archive. First result reproduced.':'Verifierat arkiv. Första resultatet återskapat.'):
        state==='failed'?(en?'The archive or result could not be verified.':'Arkivet eller resultatet kunde inte verifieras.'):''}
      {state==='verified'&&c.route==='630'&&<strong data-control={c.id}>
        {en?'Separate stop check · same boarding minute':'Separat hållplatskontroll · samma avgångstid'}
      </strong>}
    </span>
  </div>
}

export default function UnseenStudy({lang,save}:{lang:Language,save:(data:object,name:string)=>void}){
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const [line,setLine]=useState('')
  const [term,setTerm]=useState('')
  const [selected,select]=useState(start)
  const filtered=rows.filter(({c})=>(!line||c.route===line)&&clean([c.id,c.from,c.to,c.before].join(' ')).includes(clean(term)))
  const index=selected?filtered.findIndex(({c})=>c.id===selected):0
  const row=filtered[index], c=row?.c
  const page=Math.floor(Math.max(index,0)/6)*6
  const scores=report.primary
  const names:Record<string,string>={hit:tr('Detected','Upptäckt'),correctQuiet:tr('Correctly quiet','Rätt utan varning'),
    missing:tr('Unanswered','Utan svar')}
  function pick(id=''){
    select(id)
    history.replaceState(null,'',address(lang,id))
  }
  function reset(){setTerm('');setLine('');pick()}
  const date=(day:string)=>new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',
    {timeZone:'UTC',day:'numeric',month:'short',year:'numeric'}).format(new Date(day))
  return <div className="wrap acc-main holiday-study forward-study unseen-study">
    <section className="holiday-head" aria-labelledby="pairs-title">
      <h2 id="pairs-title">{tr('Did the usual bus still serve both stops?','Gick den vanliga bussen fortfarande mellan hållplatserna?')}</h2>
      <p>{tr('Lines 3 and 6 · 19 and 26 December 2026. Five new stop pairs in both directions. The predictions were saved before scoring.',
        'Linje 3 och 6 · 19 och 26 december 2026. Fem nya hållplatspar i båda riktningarna. Svaren sparades före rättningen.')}</p>
      <dl>
        <div><dt>{tr('Answered','Besvarade')}</dt><dd>{scores.decided} / {scores.labelled}</dd></div>
        <div><dt>{tr('Changes found','Hittade ändringar')}</dt><dd>{scores.hit}</dd></div>
        <div><dt>{tr('Same minute','Samma minut')}</dt><dd>{scores.correctQuiet}</dd></div>
        <div><dt>{tr('False warnings','Falska varningar')}</dt><dd>{scores.falseWarning}</dd></div>
      </dl>
      <p>{tr('These questions share 111 printed trips. The test checks scheduled times only. No passenger alerts.',
        'Frågorna delar på 111 tryckta turer. Testet gäller bara tidtabellen. Inga varningar skickas.')}</p>
      <div className="holiday-scope">
        <b>{tr('Separate controls · Line 630','Separata kontroller · Linje 630')}</b>
        <p>{tr('The first run left all 14 unanswered. A separate stop check confirmed 14 unchanged minutes. Line 682 had no qualifying Saturday journey.',
          'I första testet saknades svar på alla 14. En separat hållplatskontroll bekräftade 14 oförändrade tider. Ingen lördagstur på linje 682 uppfyllde villkoren.')}</p>
      </div>
      <div className="holiday-links">
        <a href={address(lang,'U281')}>{tr('Check Kylinge','Kontrollera Kylinge')}</a>
        <a href={guide+'README.md'} {...outgoing}>{tr('Method and results','Metod och resultat')}<ArrowUpRight size={14} aria-hidden/></a>
        <a href={guide+'READINGS.md'} {...outgoing}>{tr('Printed evidence','Tryckta tidtabeller')}<ArrowUpRight size={14} aria-hidden/></a>
      </div>
    </section>
    <div className="holiday-stats">
      <p>{tr('First results · controls included below','Första resultat · kontroller ingår nedan')}</p>
      <button type="button" onClick={()=>save(report,'new-pairs.json')}><ArrowDownToLine size={16} aria-hidden/>{tr('Download first results','Hämta första resultaten')}</button>
    </div>
    <div className="acc-tools">
      <h2>{tr('Boarding questions','Avgångsfrågor')} <small role="status">{filtered.length} / {rows.length}</small></h2>
      <select aria-label={tr('Line','Linje')} value={line} onChange={e=>{setLine(e.target.value);pick()}}>
        <option value="">{tr('All lines','Alla linjer')}</option>
        {Object.keys(report.lines).map(k=><option key={k} value={k}>{k}</option>)}
      </select>
      <label><Search size={16} aria-hidden/><input type="search" value={term} maxLength={100} aria-label={tr('Find a departure','Sök avgång')}
        placeholder={tr('Stop, time or ID','Hållplats, tid eller ID')} onChange={e=>{setTerm(e.target.value);pick()}}/></label>
    </div>
    {row&&c?<div className="acc-grid">
      <div className="acc-list">
        {filtered.slice(page,page+6).map(({c:item})=><button type="button" key={item.id} aria-pressed={item.id===c.id} onClick={()=>pick(item.id)}>
          <b>{item.route}</b><span>{item.from}<small>{item.before} · {item.id}</small></span>
          <span className={'acc-chip '+item.outcome}>{names[item.outcome]}</span></button>)}
        <div className="acc-step">
          <button type="button" disabled={index===0} aria-label={tr('Previous departure','Föregående avgång')} onClick={()=>pick(filtered[index-1].c.id)}><ChevronLeft size={18}/></button>
          <span aria-live="polite">{index+1} / {filtered.length}</span>
          <button type="button" disabled={index===filtered.length-1} aria-label={tr('Next departure','Nästa avgång')} onClick={()=>pick(filtered[index+1].c.id)}><ChevronRight size={18}/></button>
        </div>
      </div>
      <article className="acc-evidence" key={c.id}>
        <div className="acc-tagline"><a href={address(lang,c.id)}>{tr('Line','Linje')} {c.route} · {c.id} <Link2 size={15} aria-hidden/></a>
          <span className={'acc-chip '+c.outcome}>{names[c.outcome]}</span></div>
        <h3>{c.from} → {c.to}</h3>
        <div className="acc-clocks">
          <div>{date(row.group.dates[0])}<strong>{c.before}</strong></div>
          <div>{date(row.group.dates[1])} · {tr('Timetable','Tidtabell')}<strong>{c.retained?tr('Same minute','Samma tid'):tr('Changed','Ändrad')}</strong></div>
        </div>
        {c.route==='630'?<div className="holiday-scope"><b>{tr('Control · names differ','Kontroll · olika namn')}</b>
          <p>{tr('The name Kylinge alone could point to a different stop. The follow-up checks all 17 calls between the two stops, then checks S Kylinge separately.',
            'Namnet Kylinge kan peka på fel hållplats. Uppföljningen granskar alla 17 stopp på sträckan och kontrollerar S Kylinge separat.')}</p>
          <p>Kylinge → Kylinge väg 121 · 740010864<br/>Olofströms resecentrum → Olofström Resecentrum · 740011176</p>
        </div>:<p>{c.retained?tr('A journey at the original minute still serves both stops in order.','En tur vid samma tid går fortfarande mellan hållplatserna i rätt ordning.'):
          tr('The later timetable has no journey between these stops at that minute.','Den senare tidtabellen saknar en tur mellan hållplatserna vid den tiden.')}</p>}
        <div className="holiday-links">{row.group.dates.map((day,i)=><a {...outgoing} key={day} href={row.group.source.url+'#page='+c.pages[i]}>
          {date(day)} · {tr('p. ','s. ')}{c.pages[i]}<ArrowUpRight size={14} aria-hidden/></a>)}</div>
        <Replay row={row} lang={lang}/>
      </article>
    </div>:<div className="holiday-empty"><p role="status">{tr('No matching journey','Ingen matchande resa')}</p>
      <button type="button" onClick={reset}>{tr('Show all departures','Visa alla avgångar')}</button></div>}
  </div>
}
