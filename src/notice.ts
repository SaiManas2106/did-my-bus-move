import type { Finding, SavedJourney } from './savedJourneys.ts'
import { sourceConflict } from './sourceAgreement.ts'
import { journeyKey } from './savedJourneys.ts'
import type { Mode } from './monitor.ts'
import { calendarIssue, serviceMoment } from './serviceCalendar.ts'

// One slot per saved journey. A slot is derived from the latest validated
// comparison. There is deliberately no delivery adapter or browser permission.
type Call = {day:string, clock:string, instant:number}
export type Draft = {
  key:string, revision:string, at:Call, options:Call[], deadline:Call,
  mode:Mode, date:string, journey:SavedJourney
}
export type Preview = {draft:Draft|null, state:
  'new'|'duplicate'|'revised'|'quiet'|'cancelled'|'expired'|'blocked'|'removed'}

function call(date:string, seconds:number):Call|null {
  const {day,clock,instant} = serviceMoment(date,seconds)
  return instant===null ? null : {day,clock,instant}
}

// The key intentionally ignores the release hash, report ID, UI language
// and observation time. A reissue that leaves the advice intact is a repeat.
export function preview(previous:Draft|null, journey:SavedJourney|null, mode:Mode,
  finding:Finding, now:number):Preview {
  const empty = (state:Preview['state']):Preview=>({state,draft:null})
  if (!journey) return empty('removed')
  const {date,decision,issue,result}=finding
  if (!date || issue || !result || decision==='held' || result.decision!==decision ||
      !Number.isFinite(now) || result.anchors!==1 || !result.oldId || result.split ||
      journey.originId!==result.originId || journey.destinationId!==result.destinationId ||
      new Date(date+'T00:00:00Z').getUTCDay()!==journey.weekday ||
      sourceConflict({...journey,oldDate:date,newDate:date},result) ||
      calendarIssue({...journey,oldDate:date,newDate:date},result)) return empty('blocked')
  const key=JSON.stringify([mode,journeyKey(journey),date])
  const prior=previous?.key===key ? previous : null
  if (decision==='quiet') {
    if (result.reason!=='retained' || result.sameMinute!==1 || !result.newId) return empty('blocked')
    return empty(prior?'cancelled':'quiet')
  }
  const {earlier,later}=result
  if (result.reason!=='absent' || result.sameMinute!==0 || result.newId ||
      (earlier!==null && earlier>=journey.at) || (later!==null && later<=journey.at)) return empty('blocked')
  const at=call(date,journey.at)
  const options:Call[]=[]
  for (const value of [earlier,later]) {
    if (value===null) continue
    const option=call(date,value)
    if (!option || Math.abs(journey.at-value)>7200) return empty('blocked')
    options.push(option)
  }
  if (!at || !options.length) return empty('blocked')
  // An earlier option is only useful before it leaves. A later one cannot
  // extend the preview beyond the passenger's originally saved departure.
  const deadline=options[0].instant<at.instant ? options[0] : at
  if (now>=deadline.instant) return empty('expired')
  const revision=JSON.stringify([key,earlier,later,journey.from,journey.to])
  if (prior?.revision===revision) return {state:'duplicate',draft:prior}
  return {state:prior?'revised':'new',draft:{key,revision,at,options,deadline,mode,date,journey}}
}

export const exampleJourney:SavedJourney={
  agency:'Blekingetrafiken',route:'150',weekday:1,at:6*3600+42*60,
  originId:'740020510',destinationId:'740023372',from:'Karlskrona Kungsplan',to:'Karlskrona centrum',
}

export type Scenario='repeat'|'restore'|'unverified'|'expire'|'remove'

// The archive-only simulator alters a copy of the input, never a trusted
// comparison, a saved journey or a monitor event. All states use the real rule.
export function simulate(draft:Draft, finding:Finding, scenario:Scenario, now:number):Preview {
  if (draft.mode!=='demo' || !finding.result) return {state:'blocked',draft:null}
  const input:Finding=scenario==='restore' ? {
    decision:'quiet',date:finding.date,issue:null,
    result:{...finding.result,decision:'quiet',reason:'retained',sameMinute:1,newId:'simulated',
      earlier:null,later:null},
  } : scenario==='unverified' ? {decision:'held',date:null,issue:'blocked',result:null} : finding
  return preview(draft,scenario==='remove'?null:draft.journey,'demo',input,
    scenario==='expire'?draft.deadline.instant:now)
}
