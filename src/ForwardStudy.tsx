import {useEffect,useRef,useState} from 'react'
import {ArrowDownToLine,ArrowUpRight,ChevronLeft,ChevronRight,Link2,Search} from 'lucide-react'
import type {Language} from './schedule.ts'
import {boardingExplanation} from './boardingText.ts'
import {readForwardReport,type ForwardGroup} from './reviewedSchedule.ts'
import {directionReplay} from './directionReplay.ts'
import {verifyForward} from './forwardReplay.ts'
import initial from '../validation/forward/result.json'
import revised from '../validation/forward/retest.json'
import './holidayStudy.css'
import './forward.css'

const params=new URLSearchParams(location.search)
const rerun=params.get('run')==='retest'
const report=rerun?revised:initial
const guide='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/forward/'
const outbound={target:'_blank',rel:'noopener noreferrer'}
const normalize=(s:string)=>s.normalize('NFC').trim().toLowerCase()
const keys=['weekend','holiday','control'] as const
const rows=keys.flatMap(key=>report.groups[key].cases.map(c=>({key,c})))
const address=(lang:Language,run:boolean,id='')=>'/?view=accuracy&lang='+lang+'&study=forward'+
  (run?'&run=retest':'')+(id?'&case='+encodeURIComponent(id):'')
const example=initial.groups.weekend.cases.find(c=>c.reason==='unknown_stop')!.id

function ForwardReplay({id,group,lang}:{id:string,group:ForwardGroup,lang:Language}){
  const en=lang==='en'
  const [state,set]=useState<'ready'|'checking'|'verified'|'failed'>('ready')
  const [detail,show]=useState<ReturnType<typeof directionReplay>>(null)
  const active=useRef<AbortController|null>(null)
  useEffect(()=>()=>{active.current?.abort();active.current=null},[])
  async function check(){
    active.current?.abort()
    const controller=new AbortController()
    active.current=controller
    const timer=setTimeout(()=>controller.abort(),15000)
    show(null)
    set('checking')
    try{
      const response=await fetch('/comparisons/forward'+group+'.json',{mode:'same-origin',cache:'no-store',redirect:'error',signal:controller.signal})
      const file=await readForwardReport(response,group)
      const first=initial.groups[group],after=revised.groups[group]
      const c=first.cases.find(item=>item.id===id),r=after.cases.find(item=>item.id===id)
      if(!c||!r)throw Error('Missing departure')
      verifyForward(file,first,c,r)
      const proof=directionReplay(file,after,r)
      if(active.current===controller&&!controller.signal.aborted){show(proof);set('verified')}
      else if(active.current===controller)set('failed')
    }catch{if(active.current===controller)set('failed')}
    finally{clearTimeout(timer)}
  }
  return <div className="holiday-replay">
    <button type="button" disabled={state==='checking'} onClick={()=>void check()}>
      {state==='checking'?(en?'Checking…':'Kontrollerar…'):(en?'Replay both tests':'Kör om båda testerna')}</button>
    <span role="status" data-replay={state}>
      {state==='verified'?(en?'Verified archive. Both results reproduced.':'Arkivet är verifierat. Båda resultaten återskapades.'):
        state==='failed'?(en?'Could not reproduce both results.':'Det gick inte att återskapa båda resultaten.'):''}
      {state==='verified'&&detail&&<strong data-direction={id}>
        {en?'Direction verified · boarding minute changed':'Riktning verifierad · ändrad avgångstid'}
      </strong>}
    </span>
    {state==='verified'&&detail&&<div className="holiday-scope">
      <b>{en?'19 Dec · Same minute, opposite directions':'19 dec · Samma minut, motsatta riktningar'}</b>
      <p>B · Spandelstorp {detail.direct.board} → Bastasjö {detail.direct.finish}</p>
      <p>A · Bastasjö {detail.opposite.from} → Spandelstorp {detail.opposite.board} → Karlskrona centrum</p>
      <p>{en?'26 Dec · The later timetable has no departure at that minute. Surrounding times':
        '26 dec · Ingen avgång vid den tiden i den senare tidtabellen. Tiderna närmast före och efter'} · {detail.preceding} / {detail.following}</p>
      <p>{en?'This follow-up leaves both original scores unchanged. No passenger alert.':
        'Uppföljningen ändrar inte de två tidigare resultaten. Ingen resenär får en varning.'}</p>
    </div>}
  </div>
}

export default function ForwardStudy({lang,save}:{lang:Language,save:(data:object,name:string)=>void}){
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const [route,setRoute]=useState('')
  const [scope,setScope]=useState('')
  const [selected,select]=useState(params.get('case')??'')
  const [term,setTerm]=useState('')
  const filtered=rows.filter(({c})=>(!route||route===c.route)&&(!scope||scope===c.outcome)&&
    normalize([c.id,c.from,c.to,c.before].join(' ')).includes(normalize(term)))
  const index=selected?filtered.findIndex(({c})=>c.id===selected):0
  const valid=index>=0&&index<filtered.length
  const row=valid?filtered[index]:undefined
  const c=row?.c
  const group=row&&report.groups[row.key]
  const source=group&&c?(group.sources as Record<string,{url:string}>)[c.route]:null
  const number=report.summary.scores
  const unsupported=initial.originalScope.unsupported
  const dates=(s:string)=>new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',
    {timeZone:'UTC',day:'numeric',month:'short',year:'numeric'}).format(new Date(s))
  const labels:Record<string,string>={hit:tr('Detected','Upptäckt'),correctQuiet:tr('Correctly quiet','Rätt utan varning'),
    held:tr('Held for review','För granskning'),missing:tr('Unavailable','Saknas')}
  function pick(id=''){
    select(id)
    history.replaceState(null,'',address(lang,rerun,id))
  }
  function filter(next:string,update:(s:string)=>void){update(next);pick()}
  const original=initial.summary.scores
  const revisedScores=revised.summary.scores
  const page=Math.floor(Math.max(index,0)/6)*6
  return <div className="wrap acc-main holiday-study forward-study">
    <section className="holiday-head" aria-labelledby="forward-title">
      <h2 id="forward-title">{tr('Did the checker recognise new stop pairs?','Kände kontrollen igen nya hållplatspar?')}</h2>
      <p>{tr('18 new stop pairs on four lines. We recorded the first answers before measuring accuracy. The retest uses the same questions after checking the stop names.',
        '18 nya hållplatspar på fyra linjer. Vi sparade de första svaren före jämförelsen. Omtestet använder samma frågor efter kontroll av hållplatsnamnen.')}</p>
      <nav className="forward-switch" aria-label={tr('Evaluation run','Testomgång')}>
        {[false,true].map(test=><a key={String(test)} href={address(lang,test,c?.id)} aria-current={test===rerun?'page':undefined}>
          {test?tr('Stop name retest','Omtest av hållplatsnamn'):tr('First test','Första testet')}
          <b>{(test?revisedScores:original).decided} / {original.labelled}</b></a>)}
      </nav>
      <dl>{[
        [tr('Changes found','Hittade ändringar'),number.hit+' / '+number.changed],
        [tr('Unchanged confirmed','Bekräftat oförändrade'),number.correctQuiet+' / '+number.retained],
        [tr('False warnings','Falsklarm'),number.falseWarning],
        [tr('Unanswered','Obesvarade'),number.labelled-number.decided],
      ].map(([label,n])=><div key={label}><dt>{label}</dt><dd>{n}</dd></div>)}</dl>
      <div className="holiday-scope">
        <b>{tr('Why the dates changed','Varför datumen ändrades')}</b>
        <p>{tr('The original plan answered only 19 of 467. The checker requires the same weekday and could not run '+unsupported+' questions. Before prediction we moved lines 3 and 6 to two Saturdays, 19 and 26 December. The second follows the Sunday timetable. The Tuesday controls stayed unchanged.',
          'Den ursprungliga planen gav bara 19 svar av 467. Kontrollen kräver samma veckodag och kunde inte köra '+unsupported+' frågor. Innan vi tog fram svaren bytte vi till två lördagar för linje 3 och 6, 19 och 26 december. Den andra följer söndagstidtabell. Tisdagskontrollerna är oförändrade.')}</p>
      </div>
      <div className="holiday-links">
        <a href={guide+'ORIGINAL_DATES.md'} {...outbound}>{tr('Check the 444 by date','Kontrollera de 444 per datum')}<ArrowUpRight size={14} aria-hidden/></a>
        <a href={address(lang,true,example)}>{tr('Check a stop name','Kontrollera ett namn')}</a>
        <a href={address(lang,true,'Y209')}>{tr('Review a hold','Granska ett öppet fall')}</a>
        <a href={guide+'AMENDMENT.md'} {...outbound}>{tr('Original dates','Ursprungliga datum')}<ArrowUpRight size={14} aria-hidden/></a>
        <a href={guide+'README.md'} {...outbound}>{tr('Sources and method','Källor och metod')}<ArrowUpRight size={14} aria-hidden/></a>
      </div>
    </section>
    <div className="holiday-stats">
      <p>{tr('Supported dates','Datum som stöds')} · {rerun?tr('Retest','Omtest'):tr('First test','Första testet')}</p>
      <button type="button" onClick={()=>save(report,'four-lines-'+(rerun?'retest':'first')+'.json')}>
        <ArrowDownToLine size={16} aria-hidden/>{tr('Download all 467','Hämta alla 467')}</button>
    </div>
    <div className="acc-tools">
      <h2>{tr('Boarding questions','Avgångsfrågor')} <small role="status">{filtered.length} / {number.labelled}</small></h2>
      <select aria-label={tr('Line','Linje')} value={route} onChange={e=>filter(e.target.value,setRoute)}>
        <option value="">{tr('All lines','Alla linjer')}</option>
        {['3','6','153','171'].map(n=><option key={n}>{n}</option>)}
      </select>
      <select aria-label={tr('Result','Resultat')} value={scope} onChange={e=>filter(e.target.value,setScope)}>
        <option value="">{tr('All outcomes','Alla resultat')}</option>
        {Object.keys(labels).filter(o=>rows.some(r=>r.c.outcome===o)).map(o=><option key={o} value={o}>{labels[o]}</option>)}
      </select>
      <label><Search size={16} aria-hidden/><input type="search" maxLength={100} value={term} aria-label={tr('Find a departure','Sök avgång')}
        placeholder={tr('Stop, time or ID','Hållplats, tid eller ID')} onChange={e=>filter(e.target.value,setTerm)}/></label>
    </div>
    {c&&group&&source?<div className="acc-grid">
      <div className="acc-list">
        {filtered.slice(page,page+6).map(({c:item})=><button key={item.id} aria-pressed={c.id===item.id}
          onClick={()=>pick(item.id)}><b>{item.route}</b><span>{item.from}<small>{item.before} · {item.id}</small></span>
          <span className={'acc-chip '+item.outcome}>{labels[item.outcome]}</span></button>)}
        <div className="acc-step">
          <button disabled={index===0} aria-label={tr('Previous departure','Föregående avgång')} onClick={()=>pick(filtered[index-1].c.id)}><ChevronLeft size={18}/></button>
          <span aria-live="polite">{index+1} / {filtered.length}</span>
          <button disabled={index===filtered.length-1} aria-label={tr('Next departure','Nästa avgång')} onClick={()=>pick(filtered[index+1].c.id)}><ChevronRight size={18}/></button>
        </div>
      </div>
      <article className="acc-evidence" key={c.id}>
        <div className="acc-tagline"><a href={address(lang,rerun,c.id)}>{tr('Line','Linje')} {c.route} · {c.id} <Link2 size={15} aria-hidden/></a>
          <span className={'acc-chip '+c.outcome}>{labels[c.outcome]}</span></div>
        <h3>{c.from} → {c.to}</h3>
        <div className="acc-clocks">
          <div>{dates(group.dates[0])}<strong>{c.before}</strong></div>
          <div>{dates(group.dates[1])} · {tr('Timetable','Tidtabell')}<strong>{c.retained?tr('Same minute','Samma tid'):tr('Changed','Ändrad')}</strong></div>
        </div>
        <p>{boardingExplanation(c.reason,lang)}</p>
        {c.reason==='partial'&&<div className="holiday-scope">
          <p>{tr('Two buses serve Spandelstorp at this minute. Replay both tests below to check their directions against the full timetable.',
            'Två bussar stannar i Spandelstorp samma minut. Kör om båda testerna nedan för att kontrollera riktningarna mot hela tidtabellen.')}</p>
          <div className="holiday-links"><a href={guide+'../remaining/README.md'} {...outbound}>{tr('Review the 18 cases','Granska de 18 fallen')}</a>
            <a href={guide+'SPANDEL.md'} {...outbound}>{tr('Check both directions','Granska båda riktningarna')}</a></div>
        </div>}
        {'mappedFrom' in c&&'mappedTo' in c&&typeof c.mappedFrom==='string'&&typeof c.mappedTo==='string'&&
          <p className="holiday-scope"><b>{tr('Verified names','Kontrollerade namn')}</b><br/>{c.mappedFrom} → {c.mappedTo}<br/>{c.originId} → {c.destinationId}</p>}
        <div className="holiday-links">{group.dates.map((day,i)=><a {...outbound} key={day} href={source.url+'#page='+c.pages[i]}>
          {dates(day)} · {tr('p. ','s. ')}{c.pages[i]}<ArrowUpRight size={14} aria-hidden/></a>)}
          <a href={address(lang,!rerun,c.id)}>{rerun?tr('See first result','Se första resultatet'):tr('See retest','Se omtestet')}</a>
        </div>
        <ForwardReplay key={c.id} id={c.id} group={row.key} lang={lang}/>
      </article>
    </div>:<div className="holiday-empty"><p role="status">{tr('No matching journey','Ingen matchande resa')}</p>
      <button type="button" onClick={()=>{setScope('');setRoute('');setTerm('');pick()}}>{tr('Show all departures','Visa alla avgångar')}</button></div>}
  </div>
}
