import {checkBoarding} from './boarding.ts'
import {parseReport, type ScheduleReport} from './report.ts'
import {clock} from './reviews.ts'
import {calendarIssue} from './serviceCalendar.ts'

export type HolidayQuestion={
  id:string, route:string, from:string, to:string, before:string, retained:boolean, sample:string,
  outcome:string, reason:string, decision:string, oldId:string|null, newId:string|null, anchors:number,
  originId:string|null, destinationId:string|null, sameMinute:number, pages:number[],
  earlier:string|null, later:string|null, firstAfter:string|null
}
export type HolidayGroup={agency:string,dates:string[],cases:HolidayQuestion[]}

export const question=(group:HolidayGroup,c:HolidayQuestion)=>{
  const [h,m]=c.before.split(':').map(Number)
  return {agency:group.agency,route:c.route,from:c.from,to:c.to,at:h*3600+m*60,
    oldDate:group.dates[0],newDate:group.dates[1]}
}

// Hash the complete archive report before reading any trip. A response for
// another corridor or release cannot verify a case with coincident times.
export async function readHolidayReport(response:Response,expected:string){
  if(!response.ok || response.redirected || !response.headers.get('content-type')?.includes('application/json') ||
     Number(response.headers.get('content-length'))>2000000) throw Error('Holiday file unavailable')
  const bytes=await response.arrayBuffer()
  if(bytes.byteLength>2000000)throw Error('Oversized report')
  // Match the release audit on Windows and Linux. Only the single final
  // newline of this one-line JSON file can differ across those platforms.
  const data=new Uint8Array(bytes)
  const crlf=data.at(-2)===13 && data.at(-1)===10
  const normalized=crlf?data.subarray(0,-1):data
  if(crlf)normalized[normalized.length-1]=10
  const digest=await crypto.subtle.digest('SHA-256',normalized)
  const hash=Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('')
  if(hash!==expected)throw Error('Different holiday comparison')
  return parseReport(JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(normalized)))
}

export function reproduce(report:ScheduleReport,group:HolidayGroup,c:HolidayQuestion){
  const q=question(group,c)
  if(report.source!=='archive'||report.pairs.length!==1||report.pairs[0][0]!==q.oldDate||
     report.pairs[0][1]!==q.newDate)throw Error('Different dates')
  const answer=checkBoarding(report,q)
  for(const field of ['reason','decision','originId','destinationId','oldId','newId','anchors','sameMinute'] as const){
    if(answer[field]!==c[field])throw Error('Evidence changed')
  }
  if((answer.earlier===null?null:clock(answer.earlier))!==c.earlier ||
     (answer.later===null?null:clock(answer.later))!==c.later)throw Error('Different options')
  if(answer.decision==='warn'||answer.decision==='quiet'){
    if((answer.decision==='quiet')!==c.retained || calendarIssue(q,answer))throw Error('Conflict')
  }
  return answer
}
