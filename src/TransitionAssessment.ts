import { sameEvidence } from './monitor.ts'
import type { checkedPilotWeek } from './Transition.ts'

type Week=NonNullable<ReturnType<typeof checkedPilotWeek>>
type Observation=Week['observations'][number]

const zone=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Stockholm',year:'numeric',month:'2-digit',
  day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23',timeZoneName:'longOffset'})
function stockholm(utc:string){
  const p=Object.fromEntries(zone.formatToParts(new Date(utc)).map(v=>[v.type,v.value]))
  return p.year+'-'+p.month+'-'+p.day+'T'+p.hour+':'+p.minute+':'+p.second+p.timeZoneName.slice(3)
}

function source(e:Observation){
  const ageDays=e.version?(Date.parse(e.localDate)-Date.parse(e.version))/86400000:null
  const state=!e.version ? e.status==='held'?'held':'failed'
    : !e.published ? 'noSignal'
    : e.version<e.published ? 'behind'
    : ageDays===null||ageDays<0||ageDays>7 ? 'stale'
    : e.version===e.published?'aligned':'newer'
  return {version:e.version,published:e.published,ageDays,state} as const
}

function assessment(e:Observation,i:number,day:string,cutoff:number) {
  const metadata=source(e)
  const recorded=e.evidence?.results[i].outcome
  const excluded=metadata.state!=='aligned'&&metadata.state!=='newer'?metadata.state
    : e.start!==day||e.end<day ? 'outsideWindow'
    : e.skipped.includes(day) ? 'skipped'
    : !recorded ? 'noCapture'
    : recorded==='outside' ? 'outside' : null
  return {id:e.id,at:stockholm(e.checked),...metadata,
    result:excluded??recorded!,eligible:!excluded,secondsToDeparture:(cutoff-Date.parse(e.checked))/1000} as const
}

type Reading=ReturnType<typeof assessment>
type Verdict=Reading['result']|'gap'|'pending'|'mixed'|'late'|'timely'|'interrupted'
function verdict(checks:Reading[],later:boolean):Verdict {
  if(!checks.length) return later?'gap':'pending'
  const outcomes=new Set(checks.filter(c=>c.eligible).map(c=>c.result))
  if(!outcomes.size) return checks.at(-1)!.result
  if(outcomes.size>1||outcomes.has('conflict')) return 'mixed'
  if(!outcomes.has('match')) return [...outcomes][0]
  const before=checks.filter(c=>c.secondsToDeparture>0)
  if(!before.some(c=>c.result==='match')) return 'late'
  return before.at(-1)!.result==='match'?'timely':'interrupted'
}

// Older monitor responses contain the observations but no assessment. Derive the
// same result from these. A supplied assessment must reconcile in full.
export function checkedAssessment(report:Week,raw:unknown){
  const events=report.observations
  const last=events.at(-1)
  const rows=report.rows.map(({date,route,departure,arrival},i)=>{
    const cutoff=Date.parse(date+'T'+departure+':00+01:00')
    const checks=events.filter(e=>e.localDate===date).map(e=>assessment(e,i,date,cutoff))
    const matches=checks.filter(c=>c.result==='match')
    const previous=events.filter(e=>Date.parse(e.checked)<cutoff).at(-1)?.checked
    const next=events.find(e=>Date.parse(e.checked)>=cutoff)?.checked
    return {date,route,departure,arrival,checks,verdict:verdict(checks,!!last&&last.localDate>date),
      beforeMatches:matches.filter(c=>c.secondsToDeparture>0).length,
      laterMatches:matches.filter(c=>c.secondsToDeparture<=0).length,
      firstMatch:matches[0]?.at??null,lastMatch:matches.at(-1)?.at??null,
      lastBefore:previous?stockholm(previous):null,firstLater:next?stockholm(next):null,
      gapSeconds:previous&&next?(Date.parse(next)-Date.parse(previous))/1000:null}
  })
  const summary={format:'pilot-assessment/1',historyPruned:report.historyPruned,
    latestSource:last?source(last):null,
    lastCheck:last?stockholm(last.checked):null,rows}
  return raw===undefined||sameEvidence(summary,raw)?summary:null
}

export type Assessment=NonNullable<ReturnType<typeof checkedAssessment>>
export type AssessmentRow=Assessment['rows'][number]
