import { useEffect, useMemo, useRef } from 'react'
import { CalendarCheck, ChevronDown, Download } from 'lucide-react'
import { type MonitorData } from './monitor.ts'
import { dateLabel, type Language } from './schedule.ts'
import { checkedPilotWeek } from './Transition.ts'

const copy={
  en:{
    title:'Pilot week · 14–20 December',invalid:'The pilot week could not be verified against the retained checks.',
    edition:'Stored timetable',file:'Time pairs in file',day:'Current matches on the day',none:'No accepted timetable',
    scope:'The file check compares the scheduled departure and arrival. The day check also requires a current edition within the monitored dates. Neither confirms that a bus ran.',
    pending:'No check on this date yet',outsideWindow:'No accepted window covering this date',
    behind:'No current edition observed',noCapture:'No journey evidence retained',review:'Review required',
    late:'Only at or after departure',early:'Before departure',prior:'Earlier checks',after:'On or after the date',
    labels:['All checks','Covering date','Also current','With trip evidence','Times matched','Before departure'],
    download:'Download pilot week',expired:'Older checks have expired.',trips:'Records at this minute',
    note:'Counts refer to retained checks. Several records may describe the same departure. Times use Stockholm time.',
    match:'Times match',different:'Different arrival',access:'Restricted boarding or exit',identity:'Stop name differs',
    repeated:'Repeated stop',approximate:'Time uncertain',conflict:'Records disagree',
    outside:'Outside this file',noService:'No line records',missing:'No matching stop pair at this minute',
  },
  sv:{
    title:'Försöksvecka · 14–20 december',invalid:'Det gick inte att verifiera försöksveckan mot de sparade kontrollerna.',
    edition:'Sparad tidtabell',file:'Tidspar i filen',day:'Aktuella träffar på resdagen',none:'Ingen godkänd tidtabell',
    scope:'Filkontrollen jämför planerad avgång och ankomst. För träff på resdagen krävs också en aktuell version inom bevakningsperioden. Kontrollerna visar inte om bussen faktiskt gick.',
    pending:'Ingen kontroll på resdagen än',outsideWindow:'Ingen godkänd period täcker dagen',
    behind:'Ingen aktuell version observerad',noCapture:'Inga turuppgifter sparade',review:'Behöver granskas',
    late:'Först vid eller efter avgång',early:'Före avgång',prior:'Tidigare kontroller',after:'På resdagen eller senare',
    labels:['Alla kontroller','Täcker dagen','Även aktuella','Med turuppgifter','Tiderna stämmer','Före avgång'],
    download:'Hämta försöksveckan',expired:'Tidigare kontroller har tagits bort.',trips:'Poster vid denna tid',
    note:'Antalen gäller sparade kontroller. Flera poster kan avse samma avgång. Tider visas i svensk tid.',
    match:'Tiderna stämmer',different:'Annan ankomst',access:'Begränsad på- eller avstigning',identity:'Annat hållplatsnamn',
    repeated:'Upprepad hållplats',approximate:'Osäker tid',conflict:'Motstridiga poster',
    outside:'Utanför filens period',noService:'Linjeuppgifter saknas',missing:'Hållplatsparet saknas vid denna tid',
  },
}

function clock(seconds:number){
  return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60].map(n=>String(n).padStart(2,'0')).join(':')
}

export default function TransitionReview({data,lang}:{data:MonitorData,lang:Language}){
  const t=copy[lang]
  const panel=useRef<HTMLDetailsElement>(null)
  const report=useMemo(()=>checkedPilotWeek(data),[data])
  const valid=report!==null
  useEffect(()=>{
    function show(){
      const node=panel.current
      if(!node||location.hash!=='#transition') return
      node.open=true
      node.scrollIntoView()
    }
    show()
    window.addEventListener('hashchange',show)
    return ()=>window.removeEventListener('hashchange',show)
  },[valid])
  if(!report) return <p className="lag-invalid" role="status" id="transition">{t.invalid}</p>
  const {baseline,rows}=report
  const matched=baseline?.evidence.results.filter(r=>r.outcome==='match').length
  const counts=['checks','covered','current','measured','matched','beforeDeparture'] as const
  const formatter=new Intl.DateTimeFormat(lang==='sv'?'sv-SE':'en-GB',{
    timeZone:'Europe/Stockholm',dateStyle:'medium',timeStyle:'short',hourCycle:'h23',
  })
  function download(){
    const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+'\n'],{type:'application/json'}))
    const link=document.createElement('a')
    link.download='pilot-week.json'
    link.href=url
    link.click()
    window.setTimeout(()=>URL.revokeObjectURL(url),5000)
  }
  return <details id="transition" ref={panel} className="lag pilot-week">
    <summary><CalendarCheck aria-hidden size={20}/><strong>{t.title}</strong>
      <span>{baseline?t.file+' · '+matched+' / '+rows.length:t.none}</span>
      <ChevronDown aria-hidden size={18}/></summary>
    <div className="week-content">
      <div className="week-head">
        <div><h2>{t.edition}</h2><b>{baseline?dateLabel(baseline.version,lang,true):t.none}</b>
          {baseline&&<time dateTime={baseline.checked}>{formatter.format(new Date(baseline.checked))}</time>}</div>
        <div><h2>{t.day}</h2><b>{rows.filter(row=>row.onOrAfter.matched).length} / {rows.length}</b></div>
      </div>
      <p>{t.scope}</p>
      {rows.map(({route,date,from,to,fromId,toId,departure,arrival,before,onOrAfter:after},i)=>{
        const result=baseline?.evidence.results[i]
        const timing=!after.checks?t.pending:!after.covered?t.outsideWindow:!after.current?t.behind:
          !after.measured?t.noCapture:after.measured!==after.matched?t.review:after.beforeDeparture?t.early:t.late
        return <details key={route+date} className="week-row">
          <summary>
            <b>{dateLabel(date,lang)} · {route}</b><b>{departure} → {arrival}</b>
            <strong className={result?.outcome==='match'?'':'week-warn'}>{result?t[result.outcome]:t.none}</strong>
            <small>{timing}</small><ChevronDown size={16} aria-hidden/>
          </summary>
          <div className="week-more">
            <b>{from} ({fromId}) → {to} ({toId})</b>
            <dl>{counts.map((key,j)=><div key={key}><dt>{t.labels[j]}</dt>
              <dd>{t.prior} · {before[key]}</dd><dd>{t.after} · {after[key]}</dd>
            </div>)}</dl>
            {!!result?.records.length&&<div>{t.trips}
              <ul>{result.records.map(c=><li key={c.trip}><code>{c.trip}</code> · {t[c.reason]}
                {c.arrival!==null&&' · '+clock(c.arrival)}</li>)}</ul>
            </div>}
          </div>
        </details>
      })}
    </div>
    <div className="lag-actions">
      <p>{t.note} {report.historyPruned&&t.expired}</p>
      <button className="mon-secondary" type="button" onClick={download}>
        <Download size={16} aria-hidden/>{t.download} · JSON</button>
    </div>
  </details>
}
