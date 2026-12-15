import { useEffect, useMemo, useRef, useState } from 'react'
import { CalendarCheck, ChevronDown, Download } from 'lucide-react'
import { type MonitorData } from './monitor.ts'
import { dateLabel, type Language } from './schedule.ts'
import { checkedPilotWeek } from './Transition.ts'
import { checkedAssessment, type Assessment, type AssessmentRow } from './TransitionAssessment.ts'
import { clockReview, retryNotes } from './TransitionClock.ts'
import { VerificationPanel, VerificationDetail, useVerification, verificationText } from './VerificationPanel.tsx'

const copy={
  en:{
    title:'Pilot week · 14–20 December',invalid:'The pilot week could not be verified against the retained checks.',
    edition:'Stored timetable',file:'Time pairs in file',day:'Matched before departure',none:'No accepted timetable',
    scope:'The stored file can match even when a newer edition is pending. A timely match requires current evidence on the travel date before departure. Checks cannot establish that a bus ran or that a rider received a warning.',
    pending:'No check on this date yet',gap:'No retained check on this day',outsideWindow:'Different service window',
    waiting:'Window open · awaiting a check',provisional:'Match so far · window open',
    missed:'No check before departure',partialHistory:'Earlier checks may have expired',
    skew:'The latest check is ahead of this device’s clock. Check the clock before reviewing deadlines.',
    window:'Next window in Stockholm',open:'Open now in Stockholm',closed:'All nine departure windows have closed.',
    deadline:'A check must finish before departure.',schedule:'Next scheduled check',
    noSchedule:'No next check reported.',overdue:'The scheduled time has passed. Check the monitor status.',
    tooLate:'The next scheduled check is at or after departure.',
    risk:'The interval between checks can skip this window.',attempts:'Attempts on this date',
    history:'The downloads describe retained observations. The live view also uses this device’s clock.',
    behind:'Archive behind the advertised edition',noCapture:'No journey evidence retained',noSignal:'No publication date',
    skipped:'No service records on this date',stale:'Edition too old',held:'File withheld',failed:'Check failed',
    aligned:'Editions agree',newer:'Accepted file newer than listed',
    late:'Only at or after departure',timely:'Before departure · times matched',prior:'Earlier checks',after:'On or after the date',
    mixed:'Checks disagree',interrupted:'Later check before departure inconclusive',
    checkTime:'Latest observation',asOf:'Check on travel date',cutoff:'At or after departure',early:'Before departure',
    firstMatch:'First match',lastMatch:'Last match',times:'Same-day matches',interval:'Checks around departure',
    unseen:'No reading',excluded:'Excluded',accepted:'Accepted',listed:'Advertised',readable:'Download summary',
    details:'Window counts and stored trip records',pendingCount:'Awaiting checks',review:'Needs review',
    error:'The service-day summary does not match the recorded evidence.',
    gapNote:'The interval measures time between checks. Changes within that gap may have gone unseen.',
    labels:['All checks','Covering date','Also current','With trip evidence','Times matched','Before departure'],
    download:'Download pilot week',expired:'Older checks have expired.',trips:'Records at this minute',
    note:'Counts refer to retained checks. Several records may describe the same departure. Times use Stockholm time.',
    match:'Times match',different:'Different arrival',access:'Restricted boarding or exit',identity:'Stop name differs',
    repeated:'Repeated stop',approximate:'Time uncertain',conflict:'Records disagree',
    outside:'Outside this file',noService:'No line records',missing:'No matching stop pair at this minute',
  },
  sv:{
    title:'Försöksvecka · 14–20 december',invalid:'Det gick inte att verifiera försöksveckan mot de sparade kontrollerna.',
    edition:'Sparad tidtabell',file:'Tidspar i filen',day:'Träff före avgång',none:'Ingen godkänd tidtabell',
    scope:'Tiderna kan stämma i den sparade filen även om en nyare version saknas. För en träff i tid krävs aktuella uppgifter på resdagen före avgång. Kontrollerna visar varken om bussen gick eller om någon fick en varning.',
    pending:'Ingen kontroll på resdagen än',gap:'Ingen sparad kontroll denna dag',outsideWindow:'Annan rapportperiod',
    waiting:'Perioden pågår · inväntar kontroll',provisional:'Träff hittills · perioden pågår',
    missed:'Ingen kontroll före avgång',partialHistory:'Tidigare kontroller kan ha tagits bort',
    skew:'Den senaste kontrollen ligger efter enhetens klockslag. Kontrollera klockan innan du granskar tiderna.',
    window:'Nästa kontrollperiod i svensk tid',open:'Pågår nu i svensk tid',closed:'Alla nio kontrollperioder har avslutats.',
    deadline:'Kontrollen måste vara klar före avgång.',schedule:'Nästa planerade kontroll',
    noSchedule:'Ingen nästa kontroll angiven.',overdue:'Den planerade tiden har passerat. Kontrollera bevakningens status.',
    tooLate:'Nästa planerade kontroll sker vid eller efter avgång.',
    risk:'Intervallet mellan kontrollerna kan göra att perioden missas.',attempts:'Kontrollförsök denna dag',
    history:'Nedladdningarna visar sparade kontroller. Den här vyn använder även enhetens klocka.',
    behind:'Arkivet ligger efter den aviserade versionen',noCapture:'Inga turuppgifter sparade',noSignal:'Publiceringsdatum saknas',
    skipped:'Inga trafikuppgifter för datumet',stale:'För gammal version',held:'Filen har hållits inne',failed:'Kontrollen misslyckades',
    aligned:'Versionerna stämmer överens',newer:'Godkänd fil nyare än aviserad',
    late:'Först vid eller efter avgång',timely:'Före avgång · tiderna stämmer',prior:'Tidigare kontroller',after:'På resdagen eller senare',
    mixed:'Motstridiga kontroller',interrupted:'Senare kontroll före avgång är osäker',
    checkTime:'Senaste observation',asOf:'Kontroll på resdagen',cutoff:'Vid eller efter avgång',early:'Före avgång',
    firstMatch:'Första träff',lastMatch:'Senaste träff',times:'Träffar på resdagen',interval:'Kontroller kring avgång',
    unseen:'Ingen uppgift',excluded:'Räknas inte',accepted:'Godkänd',listed:'Aviserad',readable:'Hämta sammanfattning',
    details:'Antal kontroller och sparade turer',pendingCount:'Inväntar kontroll',review:'Behöver granskas',
    error:'Sammanfattningen av resdagen stämmer inte med de sparade uppgifterna.',
    gapNote:'Intervallet visar tiden mellan kontrollerna. Ändringar under den tiden kan ha missats.',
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

function describe(row:AssessmentRow,lang:Language,stamp:(at:string|null)=>string){
  const t=copy[lang]
  const facts=[t.times+' · '+t.early+' '+row.beforeMatches+' · '+t.cutoff+' '+row.laterMatches]
  if(row.firstMatch) facts.push(t.firstMatch+' · '+stamp(row.firstMatch)+' · '+t.lastMatch+' · '+stamp(row.lastMatch))
  if(row.checks.length||row.verdict!=='pending'){
    const gap=row.gapSeconds===null?'':' · '+clock(row.gapSeconds)+' (h:mm:ss)'
    facts.push(t.interval+' · '+stamp(row.lastBefore)+' → '+stamp(row.firstLater)+gap)
  }
  const readings=row.checks.map(c=>[
    stamp(c.at),c.secondsToDeparture>0?t.early:t.cutoff,
    t[c.result]+(c.eligible?'':' ('+t.excluded+')'),
    t.accepted+' '+(c.version??'—')+' · '+t.listed+' '+(c.published??'—'),
  ])
  return {facts,readings}
}

export function useReviewTime(assessment:Assessment|null, next:string|null){
  const [now,setNow]=useState(Date.now)
  useEffect(()=>{
    // The local service can go quiet overnight. Roll the displayed status
    // forward at midnight and at each cutoff even without a fresh response.
    const boundaries=assessment?.rows.flatMap(r=>['00:00',r.departure].map(t=>Date.parse(r.date+'T'+t+':00+01:00')))??[]
    if(next) boundaries.push(Date.parse(next)+1000)
    let timer:number
    function update(){
      window.clearTimeout(timer)
      const current=Date.now()
      setNow(current)
      const delay=Math.min(60000,...boundaries.filter(b=>b>current).map(b=>b-current))
      timer=window.setTimeout(update,delay)
    }
    update()
    document.addEventListener('visibilitychange',update)
    return ()=>{
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange',update)
    }
  },[assessment,next])
  return now
}

export default function TransitionReview({data,lang}:{data:MonitorData,lang:Language}){
  const t=copy[lang]
  const panel=useRef<HTMLDetailsElement>(null)
  const report=useMemo(()=>checkedPilotWeek(data),[data])
  const assessment=useMemo(()=>report&&checkedAssessment(report,data.pilotAssessment),[report,data])
  const now=useReviewTime(assessment,data.nextCheck)
  const crossCheck=useVerification(data,!!assessment)
  const verification=crossCheck&&crossCheck!=='checking'?crossCheck:null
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
    timeZone:'Europe/Stockholm',dateStyle:'medium',timeStyle:'medium',hourCycle:'h23',
  })
  const stamp=(at:string|null)=>at?formatter.format(new Date(at)):t.unseen
  const numberOf=(verdict:AssessmentRow['verdict'])=>assessment?.rows.filter(r=>r.verdict===verdict).length??0
  const timely=numberOf('timely'),late=numberOf('late'),waiting=numberOf('pending')
  const tally=[t.day+' '+timely,t.late+' '+late,t.review+' '+(rows.length-timely-late-waiting),t.pendingCount+' '+waiting]
  const live=assessment&&clockReview(assessment,data.events.at(-1)?.checked??null,now,data.intervalMinutes,data.nextCheck)
  const next=live?.filter(r=>r.window!=='closed').sort((a,b)=>
    (a.date+a.departure).localeCompare(b.date+b.departure))[0]
  const onTime=live?.filter(r=>r.state==='timely').length??0
  const awaiting=live?.filter(r=>r.state==='pending'||r.state==='waiting').length??0
  const provisional=live?.filter(r=>r.state==='provisional').length??0
  const lateCount=live?.filter(r=>r.state==='late').length??0
  const reviewCount=rows.length-onTime-lateCount-awaiting-provisional
  const summaries=assessment?.rows.map(r=>describe(r,lang,stamp))
  const retries=rows.map(row=>retryNotes(data.events,row,lang,stamp))
  const source=assessment?.latestSource
  const latest=source?[t.checkTime,stamp(assessment?.lastCheck??null),t[source.state],t.accepted+' '+(source.version??'—'),
    t.listed+' '+(source.published??'—')].join(' · '):t.checkTime+' · '+t.unseen
  const summary=assessment&&summaries?[
    t.title+' 2026',latest,tally.join('   /   '),t.scope,t.note,t.gapNote,
    ...(assessment.historyPruned?[t.expired]:[]),
    t.edition+' · '+(baseline?baseline.version+' · '+t.file+' '+matched+' / '+rows.length:t.none),
    ...rows.flatMap(({date,route,from,to,departure,arrival},i)=>[
      '',date+' · '+route+' · '+from+' '+departure+' → '+to+' '+arrival,
      t.file+' · '+(baseline?t[baseline.evidence.results[i].outcome]:t.none),
      t.asOf+' · '+t[assessment.rows[i].verdict],...summaries[i].facts,
      ...summaries[i].readings.map(parts=>parts.join(' · ')),
      ...retries[i],
    ]),
    ...(verification?verificationText(verification,lang):[]),
  ].join('\n')+'\n':null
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
        <div><h2>{t.day}</h2><b>{live?onTime+' / '+rows.length:'—'}</b>
          {live&&<div className="day-counts">
            <span>{t.late} {lateCount}</span><span>{t.review} {reviewCount}</span>
            <span>{t.pendingCount} {awaiting}</span>{provisional>0&&<span>{t.provisional} {provisional}</span>}
          </div>}</div>
      </div>
      {assessment?<p>{latest}</p>:<p role="status" className="lag-invalid">{t.error}</p>}
      {assessment&&!live&&<p role="status" className="lag-invalid">{t.skew}</p>}
      {live&&<div className="week-clock">
        {next?<><b>{next.window==='open'?t.open:t.window} · {dateLabel(next.date,lang)} · {next.route} · 00:00–{next.departure}</b>
          <span>{t.deadline} {data.nextCheck?t.schedule+' · '+stamp(data.nextCheck):t.noSchedule}</span>
          {next.nextSlot==='overdue'?<strong>{t.overdue}</strong>:next.nextSlot==='tooLate'?<strong>{t.tooLate}</strong>:
            next.intervalRisk&&next.nextSlot==='beforeWindow'&&<span>{t.risk}</span>}</>:<b>{t.closed}</b>}
        <span>{t.history}</span>
      </div>}
      <p>{t.scope}</p>
      {live&&<VerificationPanel reading={crossCheck} windows={live} lang={lang}/>}
      {rows.map(({route,date,from,to,fromId,toId,departure,arrival,before,onOrAfter:after},i)=>{
        const result=baseline?.evidence.results[i]
        const status=live?.[i]
        const timing=status?t[status.state]:t.unseen
        const summary=summaries?.[i]
        return <details key={route+date} className="week-row">
          <summary>
            <b>{dateLabel(date,lang)} · {route}</b><b>{departure} → {arrival}</b>
            <strong className={result?.outcome==='match'?'':'week-warn'}>{result?t[result.outcome]:t.none}</strong>
            <small>{timing}</small><ChevronDown size={16} aria-hidden/>
          </summary>
          <div className="week-more">
            <b>{from} ({fromId}) → {to} ({toId})</b>
            {summary&&<div className="day-evidence">
              {status&&<div>{t.attempts} · {t.early} {status.beforeAttempts} · {t.cutoff} {status.laterAttempts}</div>}
              {summary.facts.map(line=><div key={line}>{line}</div>)}
              {retries[i].map((line,j)=><div className="retry-note" key={j}>{line}</div>)}
              {summary.readings.map((parts,k)=><div className="day-reading" key={k}>
                <b>{parts[0]} · {parts[1]}</b><span>{parts[2]}</span><span>{parts[3]}</span>
              </div>)}
            </div>}
            {verification&&status&&<VerificationDetail reading={verification} index={i} window={status.window} lang={lang}/>}
            <b>{t.details}</b>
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
      <p>{t.note} {t.gapNote} {report.historyPruned&&t.expired}</p>
      {summary&&<a className="mon-secondary" download={'pilot-assessment-'+lang+'.txt'}
        href={'data:text/plain;charset=utf-8,'+encodeURIComponent(summary)}>
        <Download size={16} aria-hidden/>{t.readable} · TXT</a>}
      <button className="mon-secondary" type="button" onClick={download}>
        <Download size={16} aria-hidden/>{t.download} · JSON</button>
    </div>
  </details>
}
