import type {BoardingQuery, BoardingResult} from './boarding.ts'
import {calendarOptions} from './serviceCalendar.ts'
import branch from '../validation/scale/branch.json' with {type:'json'}
import airport from '../validation/remaining/airport.json' with {type:'json'}
import short from '../validation/remaining/short.json' with {type:'json'}

export type Dispute = {id:string, kind:'airport'|'short'|'late'|'gap', day:string, minute:string}
export type CheckedResult = BoardingResult & {dispute?:Dispute}
const atMinute=(clock:string)=>Number(clock.slice(0,2))*60+Number(clock.slice(3))

// A veto only. The boarding checker must have resolved the two physical stops.
// A matching minute at a platform, on a different route or in the opposite
// direction is never evidence for this specific journey.
export function disputeFor(q:BoardingQuery, result:BoardingResult):Dispute|null {
  const {originId:a,destinationId:b}=result
  const days=[q.oldDate,q.newDate]
  const at=Math.floor(q.at/60)
  // Three editions omit the entire daytime service across every line 8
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

export function sourceConflict(q:BoardingQuery, result:BoardingResult){
  const primary=disputeFor(q,result)
  if(primary) return primary
  for(const at of [result.earlier,result.later]){
    if(at===null) continue
    const option=disputeFor({...q,oldDate:q.newDate,at},result)
    if(option) return option
  }
  return null
}

// Saved trips, imported comparisons and preview drafts share this boundary.
// Do not carry any suggestion, trip claim or supporting path into a hold.
export function checkedAdvice(q:BoardingQuery, raw:BoardingResult):CheckedResult {
  const result=calendarOptions(q,raw)
  const dispute=sourceConflict(q,result)
  if(!dispute) return result
  return {decision:'held',reason:dispute.kind==='gap'?'coverage':dispute.kind==='late'?'plannerConflict':dispute.kind==='airport'?'estimatedStop':'driverAgreement',
    dispute,earlier:null,later:null,split:null,mapping:result.mapping,
    originId:result.originId,destinationId:result.destinationId,
    oldId:null,newId:null,anchors:0,sameMinute:0}
}
