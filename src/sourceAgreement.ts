import type {BoardingQuery, BoardingResult} from './boarding.ts'
import {calendarOptions} from './serviceCalendar.ts'
import {normalize} from './stopIdentity.ts'
import branch from '../validation/scale/branch.json' with {type:'json'}
import airport from '../validation/remaining/airport.json' with {type:'json'}
import short from '../validation/remaining/short.json' with {type:'json'}
import lineFive from '../validation/departures/line5.json' with {type:'json'}
import withheld from '../validation/departures/withheld.json' with {type:'json'}

export type Dispute = {id:string, kind:'airport'|'short'|'late'|'gap'|'evening'|'restricted'|'minute'|'clock'|'endpoint', day:string, minute:string}
export type CheckedResult = BoardingResult & {dispute?:Dispute}
const atMinute=(clock:string)=>Number(clock.slice(0,2))*60+Number(clock.slice(3))

// A veto only. The boarding checker must have resolved the two physical stops.
// A matching minute at a platform, on a different route or in the opposite
// direction is never evidence for this specific journey.
function originalDispute(q:BoardingQuery, result:BoardingResult):Dispute|null {
  const {originId:a,destinationId:b}=result
  const days=[q.oldDate,q.newDate]
  const at=Math.floor(q.at/60)
  // Four editions omit the entire daytime service across every line 8
  // variant. Do not let an apparently decisive import turn this into advice.
  // Leave existing missing or held records intact for the research replay.
  if(q.agency==='Blekingetrafiken' && q.route==='8' && at>=300 && at<1380 &&
     (result.decision==='warn'||result.decision==='quiet')){
    const day=days.find(d=>/^2026-12-(17|18|19|20)$/.test(d))
    if(day)return {id:'8',kind:'gap',day,minute:String(Math.floor(at/60)).padStart(2,'0')+':'+String(at%60).padStart(2,'0')}
  }
  if(q.agency==='Blekingetrafiken' && q.route==='1' && days.includes(airport.newDate) &&
    a==='740000104' && b==='740032204'){
    for(const [id,c] of Object.entries(airport.cases)){
      if(at===atMinute(c.boarding)) return {id,kind:'airport',day:airport.newDate,minute:c.boarding}
    }
  }
  // A single holiday footnote affects an entire branch. Include intermediate
  // stops and every downstream destination, even outside the five test pairs.
  if(q.agency==='Blekingetrafiken' && q.route==='150' && days.includes('2026-12-26')){
    const start=branch.findIndex(([id,time])=>id===a && atMinute(time)===at)
    if(start>=0 && branch.findIndex(([id])=>id===b)>start)
      return {id:'150',kind:'late',day:'2026-12-26',minute:branch[start][1]}
  }
  if(q.agency===short.agency && q.route===short.route && days.includes(short.date)){
    const {calls}=short.archiveOnly
    for(const [i,id] of short.holds.entries()){
      const [stop,minute]=calls[i]
      if(a===stop && b===calls[i+1][0] && at===atMinute(minute))
        return {id,kind:'short',day:short.date,minute}
    }
  }
  return null
}

// Imports can retain padding and casing from the source file. Recognise these
// variants only to withhold advice. Never use them to establish a stop match,
// change a stored identity, or alter the frozen evaluation.
function recordedDispute(query:BoardingQuery,raw:BoardingResult,expanded=false):Dispute|null {
  const label=normalize(query.agency)
  const agency=label==='blekingetrafiken'?'Blekingetrafiken':
    label==='länstrafiken kronoberg'?'Länstrafiken Kronoberg':query.agency
  const route=query.route.trim().replace(/^0+(?=[1-9]\d*$)/,'')
  const q={...query,agency,route}
  const result={...raw,originId:raw.originId?.trim()??null,destinationId:raw.destinationId?.trim()??null}
  const {originId:a,destinationId:b}=result
  const days=[q.oldDate,q.newDate],at=Math.floor(q.at/60)
  // The printed minute may not be selectable in an imported report. Withhold
  // both clocks on the disputed date and any proposed alternative at either
  // time. Keep a missing result with no advice as originally recorded.
  if(raw.decision==='warn'||raw.decision==='quiet'||raw.earlier!=null||raw.later!=null){
    for(const entry of withheld){
      if(entry.route!==route||normalize(entry.agency)!==label)continue
      const day=days.find(d=>entry.dates.includes(d))
      const minute=entry.times.find(t=>atMinute(t)===at)
      if(!day||!minute)continue
      const matches=(stop:typeof entry.from,id:string|null,name:string)=>
        stop.id===id||stop.names.some(n=>normalize(n)===normalize(name))
      if(!matches(entry.from,a,q.from))continue
      // The one-minute disagreement at Sturkövägen affects the entire
      // express boarding, including all intermediate destinations.
      const downstream=expanded&&route==='2'&&[
        ['740011210','Ramdala'],['740031895','Ekedalsvägen'],
        ['740000333','Jämjö centrum'],['740031896','Klakebäcksvägen'],
      ].some(([id,name])=>id===b||normalize(q.to)===normalize(name))
      if(downstream||entry.to.some(stop=>matches(stop,b,q.to)))
        return {id:entry.id,kind:route==='4'?'endpoint':'clock',day,minute}
    }
  }
  if(q.agency==='Blekingetrafiken'&&q.route==='5'){
    const day=days.find(d=>lineFive.days.includes(d))
    if(day){
      // Imports may use platform identifiers or the planner's labels. Both
      // endpoints, the downstream order and a disputed minute must match.
      const labels:Record<string,string[]>=lineFive.labels
      const estimates:Record<string,string>=lineFive.estimates
      const from=normalize(q.from),to=normalize(q.to)
      const named=(id:string,name:string)=>labels[id].some(s=>normalize(s)===name)
      for(const [i,[id,time]] of lineFive.calls.entries()){
        if(id!==a&&!named(id,from))continue
        const minute=atMinute(time)===at?time:estimates[id]
        if(minute&&atMinute(minute)===at&&lineFive.calls.slice(i+1).some(([end])=>end===b||named(end,to)))
          return {id:'D1921',kind:'evening',day,minute}
      }
    }
  }
  const day='2026-12-18'
  if(days.includes(day)){
    if(q.agency==='Blekingetrafiken'&&q.route==='174'&&a==='740010195'&&b==='740010909'&&at===1047)
      return {id:'S1687',kind:'restricted',day,minute:'17:27'}
    if(q.agency==='Länstrafiken Kronoberg'&&q.route==='240'){
      if(a==='740000152'&&b==='740000385'&&at===475)
        return {id:'S1727',kind:'restricted',day,minute:'07:55'}
      if(a==='740000385'&&at===350&&(b==='740001015'||b==='740000069'))
        return {id:b==='740001015'?'S1738':'S1740',kind:'minute',day,minute:'05:50'}
    }
  }
  return originalDispute(q,result)
}

export function disputeFor(query:BoardingQuery,raw:BoardingResult){
  return recordedDispute(query,raw,true)
}

// For the locked previous score only. Never use as a current decision.
export function priorAdvice(query:BoardingQuery,raw:BoardingResult){
  return review(query,raw,recordedDispute)
}

function findConflict(q:BoardingQuery,result:BoardingResult,check:typeof disputeFor){
  const primary=check(q,result)
  if(primary) return primary
  for(const at of [result.earlier,result.later]){
    if(at===null) continue
    const option=check({...q,oldDate:q.newDate,at},result)
    if(option) return option
  }
  return null
}

export function sourceConflict(q:BoardingQuery,result:BoardingResult){
  return findConflict(q,result,disputeFor)
}

// Only the frozen research comparison imports this. Keep its original errors observable.
export function scaleEvidence(q:BoardingQuery,raw:BoardingResult){
  return review(q,raw,originalDispute)
}

// Saved trips, imported comparisons and preview drafts share this boundary.
// Do not carry any suggestion, trip claim or supporting path into a hold.
export function checkedAdvice(q:BoardingQuery, raw:BoardingResult):CheckedResult {
  return review(q,raw,disputeFor)
}

function review(q:BoardingQuery,raw:BoardingResult,check:typeof disputeFor):CheckedResult {
  const result=calendarOptions(q,raw)
  const dispute=findConflict(q,result,check)
  if(!dispute) return result
  const reason=dispute.kind==='gap'?'coverage':dispute.kind==='airport'?'estimatedStop':
    dispute.kind==='short'?'driverAgreement':dispute.kind==='restricted'?'access':'plannerConflict'
  return {decision:'held',reason,
    dispute,earlier:null,later:null,split:null,mapping:result.mapping,
    originId:result.originId,destinationId:result.destinationId,
    oldId:null,newId:null,anchors:0,sameMinute:0}
}
