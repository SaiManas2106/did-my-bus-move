import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { ChevronDown, Download, History } from 'lucide-react'
import { checkedPublicationLag, type MonitorData } from './monitor.ts'
import { labels } from './monitorText.ts'
import { dateLabel, type Language } from './schedule.ts'
import './publicationLag.css'

const TransitionReview=lazy(()=>import('./TransitionReview.tsx').catch(()=>({
  default:({lang}:{lang:Language})=><p className="lag-invalid" role="status" id="transition">
    {lang==='sv'?'Försöksveckan kunde inte laddas.':'The pilot week could not be loaded.'}
  </p>,
})))

const copy={
  en:{
    title:'Publication timing', transition:'Timetable change', signal:'Advertised edition',
    invalid:'The timing report does not match the retained checks. Timing details are unavailable.',
    unknown:'Insufficient evidence', pending:'Awaiting a match', accepted:'Matched', superseded:'Newer file accepted',
    before:'Checks before', after:'On or after', coverage:'Covering this date', current:'Also up to date',
    scope:'We count accepted windows that include service on this date. Up to date means the check also read a publication signal and accepted that edition or a newer one.',
    first:'First signal', last:'Last older file', arrived:'First matching or newer file',
    behind:'Checks with an older file', span:'First signal to last older file', wait:'First signal to matching file',
    notSeen:'No reading', noSignals:'No publication date was recorded in the retained checks.',
    caveat:'Times mark completed checks. The exact publication and upload times are unknown. Gaps between checks can hide changes.',
    download:'Download timing report', log:'Retained checks', pruned:'Earlier checks have expired.',
    gaps:'Longest gap', missing:'Missing signals', unusable:'No accepted file',
    published:'Advertised', archive:'Accepted', none:'None', hour:'h',
  },
  sv:{
    title:'Publicering och arkiv', transition:'Tidtabellsskifte', signal:'Aviserad version',
    invalid:'Tidsrapporten stämmer inte med de sparade kontrollerna. Tidsuppgifterna kan inte visas.',
    unknown:'Otillräckligt underlag', pending:'Väntar på matchning', accepted:'Matchad', superseded:'Nyare fil godkänd',
    before:'Kontroller före', after:'Samma dag eller senare', coverage:'Med trafik detta datum', current:'Även aktuella',
    scope:'Vi räknar godkända filer med trafik detta datum. En fil räknas som aktuell om kontrollen även läste ett publiceringsbesked och godkände den versionen eller en nyare.',
    first:'Första beskedet', last:'Senaste äldre filen', arrived:'Första matchande eller nyare filen',
    behind:'Kontroller med äldre fil', span:'Från första besked till senaste äldre fil', wait:'Från första besked till matchande fil',
    notSeen:'Ingen uppgift', noSignals:'Inget publiceringsdatum registrerades i de sparade kontrollerna.',
    caveat:'Tiderna visar när kontrollerna slutfördes. Exakt tid för publicering och uppladdning är okänd. Ändringar kan ha skett mellan kontrollerna.',
    download:'Hämta tidsrapport', log:'Sparade kontroller', pruned:'Äldre kontroller har tagits bort.',
    gaps:'Längsta uppehåll', missing:'Uteblivna besked', unusable:'Ingen godkänd fil',
    published:'Aviserad', archive:'Godkänd', none:'Ingen', hour:'tim',
  },
}

function download(report:NonNullable<ReturnType<typeof checkedPublicationLag>>){
  const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+'\n'],{type:'application/json'}))
  const link=document.createElement('a')
  link.download='publication-lag.json'
  link.href=url
  link.click()
  window.setTimeout(()=>URL.revokeObjectURL(url),5000)
}

export function PublicationLag({data,lang}:{data:MonitorData, lang:Language}){
  const t=copy[lang]
  const report=useMemo(()=>checkedPublicationLag(data),[data])
  const [selected,select]=useState('')
  const panel=useRef<HTMLDetailsElement>(null)
  const valid=report!==null
  useEffect(()=>{
    function show(){
      const node=panel.current
      if(!node || location.hash!=='#publication') return
      node.open=true
      node.scrollIntoView()
    }
    show()
    window.addEventListener('hashchange',show)
    return ()=>window.removeEventListener('hashchange',show)
  },[valid])
  if(!report) return <p id="publication" role="status" className="lag-invalid">{t.invalid}</p>
  const {transition,editions}=report
  const edition=editions.find(e=>e.published===selected)??editions[0]
  const formatter=new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',{
    timeZone:'Europe/Stockholm',day:'numeric',month:'short',year:'numeric',
    hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23',
  })
  const stamp=(value:string|null)=>value?<time dateTime={value}>{formatter.format(new Date(value))}</time>:t.notSeen
  const date=(value:string|null)=>value?dateLabel(value,lang,true):t.none
  const duration=(seconds:number)=>{
    const hours=Math.floor(seconds/3600), minutes=Math.floor(seconds%3600/60)
    return [hours?hours+' '+t.hour:'',minutes?minutes+' min':'',seconds%60 || !seconds?seconds%60+' s':''].filter(Boolean).join(' ')
  }
  return <><details id="publication" ref={panel} className="lag">
    <summary><History aria-hidden size={20}/><strong>{t.title}</strong>
      <span>{editions.length?date(editions[0].published)+' · '+t[editions[0].outcome]:t.unknown}</span>
      <ChevronDown aria-hidden size={18}/></summary>
    <div className="lag-body">
      <div>
        <h2>{t.transition} · {date(transition.date)}</h2>
        <dl className="lag-grid">
          <div><dt>{t.before}</dt><dd>{transition.checksBefore}</dd></div>
          <div><dt>{t.after}</dt><dd>{transition.checksOnOrAfter}</dd></div>
          <div><dt>{t.coverage}</dt><dd>{transition.coveringChecks}</dd></div>
          <div><dt>{t.current}</dt><dd>{transition.currentChecks}</dd></div>
        </dl>
        <p>{t.scope}</p>
      </div>
      <div>
        {edition ? <>
          <div className="lag-edition">
            <label>{t.signal}
              {editions.length>1 ? <select value={edition.published} onChange={event=>select(event.target.value)}>
                {editions.map(e=><option key={e.published} value={e.published}>{date(e.published)}</option>)}
              </select> : <strong>{date(edition.published)}</strong>}
            </label>
            <b>{t[edition.outcome]}</b>
          </div>
          <dl className="lag-stamps" aria-live="polite">
            <div><dt>{t.first}</dt><dd>{stamp(edition.firstSignal)}</dd></div>
            <div><dt>{t.last}</dt><dd>{stamp(edition.lastBehind)}</dd></div>
            <div><dt>{t.arrived}</dt><dd>{stamp(edition.acceptedAt)}{edition.acceptedVersion && <small>{date(edition.acceptedVersion)}</small>}</dd></div>
            <div><dt>{t.behind}</dt><dd>{edition.behindChecks}</dd></div>
            {edition.spanSeconds!==null && <div><dt>{t.span}</dt><dd>{duration(edition.spanSeconds)}</dd></div>}
            {edition.waitSeconds!==null && <div><dt>{t.wait}</dt><dd>{duration(edition.waitSeconds)}</dd></div>}
          </dl>
        </>:<p>{t.noSignals}</p>}
        <p>{labels[lang].zone}. {t.caveat}</p>
      </div>
    </div>
    <div className="lag-actions">
      <p>{t.gaps} · {report.checks<2?'—':duration(report.longestGapSeconds)}<br/>
        {t.missing} · {report.missingSignals} &nbsp; {t.unusable} · {report.unusableChecks}</p>
      <button type="button" className="mon-secondary" onClick={()=>download(report)}>
        <Download size={16} aria-hidden/>{t.download} · JSON</button>
    </div>
    {report.historyPruned && <p className="lag-pruned">{t.pruned}</p>}
    {!!report.checks && <details className="lag-history">
      <summary>{t.log} · {report.checks} · {labels[lang].zone}<ChevronDown size={16} aria-hidden/></summary>
      <ol>{report.observations.map((row,i)=><li key={data.events[data.events.length-i-1].id}>
        <strong>{stamp(row.checked)}</strong>
        <span>{t.published} · {date(row.published)}</span>
        <span>{t.archive} · {date(row.acceptedVersion)}</span>
        <span>{labels[lang].tags[row.status]}</span>
      </li>)}</ol>
    </details>}
  </details>
    {data.pilotWeek!==undefined&&<Suspense fallback={null}><TransitionReview data={data} lang={lang}/></Suspense>}
  </>
}
