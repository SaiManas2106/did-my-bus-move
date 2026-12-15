import {checkBoarding, type BoardingQuery} from './boarding.ts'
import {calendarIssue} from './serviceCalendar.ts'
import {scaleEvidence} from './sourceAgreement.ts'
import {resolvedQuery} from './scaleStops.ts'
import {proveMinute} from './scaleProof.ts'
import type {ScheduleReport} from './report.ts'
export {scalePath,readScale} from './reviewedSchedule.ts'

type Input={from:string,to:string,time:string}
export function scaleQuestion(group:{route:string,dates:string[]},c:Input):BoardingQuery {
  const [h,m]=c.time.split(':').map(Number)
  return {agency:'Blekingetrafiken',route:group.route,oldDate:group.dates[0],newDate:group.dates[1],
    from:c.from,to:c.to,at:h*3600+m*60}
}

// Dated research only. No expected outcome or label is passed to the rules.
// Never expose alternatives or make a preview from this comparison.
export function followUp(report:ScheduleReport,q:BoardingQuery) {
  if(report.source!=='archive'||report.pairs.length!==1||report.pairs[0][0]!==q.oldDate||
     report.pairs[0][1]!==q.newDate)throw Error('Unexpected scale scope')
  const original=checkBoarding(report,q)
  const translated=original.reason==='unknown_stop'?resolvedQuery(report,q):null
  const query=translated??q
  const raw=translated?checkBoarding(report,query):original
  const safe=scaleEvidence(query,raw)
  const blocked=safe.dispute||calendarIssue(query,safe)
  const proof=!blocked && safe.decision==='held' && (safe.reason==='partial'||safe.reason==='uncertain')
    ?proveMinute(report,query,safe):null
  const answer=blocked?'held':proof??(safe.decision==='warn'?'changed':safe.decision==='quiet'?'same':'held')
  const method=blocked?'veto':proof?'proof':translated?'name':'first'
  return {original,answer,method,translated:!!translated,
    reason:blocked?'conflict':safe.reason,from:query.from,to:query.to}
}
