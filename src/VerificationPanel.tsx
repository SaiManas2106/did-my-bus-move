import { useEffect, useState } from 'react'
import type { Language } from './schedule.ts'
import type { MonitorData } from './monitor.ts'
import { checkedVerification, verificationState, type Verification } from './TransitionVerification.ts'
import './verification.css'

const copy={
  en:{
    title:'Second timetable check',
    how:'Two readers compare trip IDs, stops, times and boarding rules in the same file. Verification before departure requires a check on the travel date using a current file that matches the advertised edition.',
    file:'Stored file', timely:'Verified before departure', provisional:'Match so far · window open',
    historical:'Cross-checks in retained history', waiting:'Checking the recorded evidence…',
    error:'The second check could not be verified. Only the original timetable review is shown.',
    verified:'Both readers agree', disagrees:'Readers disagree', uncertain:'Ambiguous stop or time',
    outside:'Outside this file', unconfirmed:'No exact match', unavailable:'No usable file for this date',
    unverifiedSource:'Edition or publication date unverified', unmeasured:'No second check recorded',
    invalid:'Evidence could not be verified', mixed:'Inconsistent checks', pending:'Awaiting a travel-day check',
    partialHistory:'Earlier checks may be missing', late:'Only at or after departure', missed:'No check before departure',
    checks:'Matching checks', before:'Before departure', later:'At or after departure', records:'Exact records',
    nearby:'Other possible trips in this minute', noFile:'No cross-check of the stored file', day:'Travel date',
    last:'Last attempt', zip:'Filtered timetable ZIP',
  },
  sv:{
    title:'Andra kontrollen av tidtabellen',
    how:'Två läsningar av samma fil jämför tur-ID, hållplatser, tider och villkor för på- och avstigning. För verifiering före avgång krävs en kontroll på resdagen med en aktuell fil som stämmer med den aviserade versionen.',
    file:'Sparad fil', timely:'Verifierade före avgång', provisional:'Träff hittills · perioden pågår',
    historical:'Dubbelkontroller i sparad historik', waiting:'Kontrollerar sparade uppgifter…',
    error:'Den andra kontrollen kunde inte verifieras. Bara den ursprungliga granskningen visas.',
    verified:'Båda läsningarna stämmer', disagrees:'Läsningarna skiljer sig', uncertain:'Osäker hållplats eller tid',
    outside:'Utanför filens period', unconfirmed:'Ingen exakt träff', unavailable:'Ingen användbar fil för datumet',
    unverifiedSource:'Version eller publiceringsdatum ej verifierat', unmeasured:'Ingen andra kontroll sparad',
    invalid:'Underlaget kunde inte verifieras', mixed:'Motstridiga kontroller', pending:'Inväntar kontroll på resdagen',
    partialHistory:'Tidigare kontroller kan saknas', late:'Först vid eller efter avgång', missed:'Ingen kontroll före avgång',
    checks:'Antal träffar', before:'Före avgång', later:'Vid eller efter avgång', records:'Exakta poster',
    nearby:'Andra möjliga turer samma minut', noFile:'Ingen dubbelkontroll av den sparade filen', day:'Resdag',
    last:'Senaste försök', zip:'Filtrerad tidtabell i ZIP-format',
  },
}

type Window='upcoming'|'open'|'closed'
type Reading=Verification|null|'checking'|undefined

// Each poll creates a new immutable response. Do not keep a previous result
// on screen or in downloads while a new response is being checked.
export function useVerification(data:MonitorData,enabled:boolean):Reading{
  const [last,setLast]=useState<{data:MonitorData,verification:Verification|null}>()
  const available=enabled&&data.pilotVerification!==undefined
  useEffect(()=>{
    if(!available) return
    let active=true
    void checkedVerification(data).then(verification=>{
      if(active) setLast({data,verification})
    })
    return ()=>{active=false}
  },[available,data])
  return available ? last?.data===data ? last.verification : 'checking' : undefined
}

export function VerificationPanel({reading,windows,lang}:{
  reading:Reading,windows:{window:Window}[],lang:Language
}){
  const t=copy[lang]
  if(reading===undefined) return null
  if(reading===null) return <p className="lag-invalid verify-error" role="status">{t.error}</p>
  if(reading==='checking') return <p className="verify-progress">{t.waiting}</p>
  const count=reading.rows.length
  const states=reading.rows.map((r,i)=>verificationState(r,windows[i].window))
  const verified=states.filter(s=>s==='verified').length
  const provisional=states.filter(s=>s==='provisional').length
  const matches=reading.baseline?.rows.filter(r=>r.state==='verified').length
  return <div className="week-verify">
    <h2>{t.title}</h2>
    <div>
      <span>{t.file} <b className="verify-file">{matches===undefined?'—':matches+' / '+count}</b></span>
      <span>{t.timely} <b className="verify-timely">{verified} / {count}</b></span>
      {provisional>0&&<span>{t.provisional} · {provisional}</span>}
    </div>
    <p>{t.how}</p>
  </div>
}

function archiveText(reading:Verification,i:number,lang:Language){
  const t=copy[lang]
  const row=reading.baseline?.rows[i]
  return !row?t.noFile:[t.file,t[row.state],t.records+' '+row.trips,
    ...(row.nearby?[t.nearby+' '+row.nearby]:[])].join(' · ')
}

function attempts(reading:Verification,i:number,lang:Language){
  const t=copy[lang]
  const row=reading.rows[i]
  const notes=[t.checks+' · '+t.before+' '+row.beforeCount+' · '+t.later+' '+row.laterCount]
  if(row.lastBefore) notes.push(t.last+' · '+t.before+' · '+t[row.lastBefore.state])
  if(row.lastLater) notes.push(t.last+' · '+t.later+' · '+t[row.lastLater.state])
  return notes
}

export function VerificationDetail({reading,index,window,lang}:{
  reading:Verification,index:number,window:Window,lang:Language
}){
  const t=copy[lang]
  const state=verificationState(reading.rows[index],window)
  return <div className="verify-day" data-verification={state}>
    <b>{t.title} · {t.day} · {t[state]}</b>
    <div>{archiveText(reading,index,lang)}</div>
    {attempts(reading,index,lang).map(line=><div key={line}>{line}</div>)}
  </div>
}

// Keep the text report bound to the retained history just like pilot-week.json.
// The interactive window status uses the browser clock, never an exported verdict.
export function verificationText(reading:Verification,lang:Language){
  const t=copy[lang]
  return ['',t.historical,t.how,
    ...(reading.baseline?[t.zip+' · '+reading.baseline.version+' · SHA-256 '+reading.baseline.sha256]:[]),
    ...reading.rows.flatMap((r,i)=>[
      '',[r.date,r.route,r.departure+' → '+r.arrival,t[r.state]].join(' · '),
      archiveText(reading,i,lang),...attempts(reading,i,lang),
    ]),
  ]
}
