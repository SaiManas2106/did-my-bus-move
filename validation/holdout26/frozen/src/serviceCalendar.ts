import type { BoardingQuery, BoardingResult } from './boarding.ts'

const hour = 3600000
const dayMs = 24 * hour
const stockholm = new Intl.DateTimeFormat('sv-SE',{
  timeZone:'Europe/Stockholm', year:'numeric', month:'2-digit', day:'2-digit',
  hour:'2-digit', minute:'2-digit', second:'2-digit', hourCycle:'h23', numberingSystem:'latn',
})

// Return the hours on the Stockholm clock as a timezone-free numeric value.
// Comparing them to a UTC midnight avoids using the browser's own time zone.
function wallTime(epoch:number) {
  const fields:Record<string,string>={}
  for (const part of stockholm.formatToParts(epoch)) fields[part.type]=part.value
  const {year,month,day,hour,minute,second}=fields
  return Date.parse(year.padStart(4,'0')+'-'+month+'-'+day+'T'+hour+':'+minute+':'+second+'Z')
}

// Source age changes at civil midnight, independently of GTFS service time.
// The offset at midnight can differ from the offset at noon on a clock-change day.
export function nextStockholmMidnight(now:number) {
  const midnight=(Math.floor(wallTime(now)/dayMs)+1)*dayMs
  return midnight-(wallTime(midnight)-midnight)
}

export type ServiceMoment = {day:string, clock:string, instant:number|null}

/** GTFS time is elapsed time from local noon minus 12 hours on the service date.
 * The day and clock are the nominal passenger reading. Withhold an instant for
 * missing, repeated or shifted wall times until local operating rules are known.
 */
export function serviceMoment(date:string, seconds:number):ServiceMoment {
  const invalid = {day:'',clock:'',instant:null}
  if (typeof date!=='string' || date.startsWith('0000') || !/^\d{4}-\d\d-\d\d$/.test(date) ||
      !Number.isInteger(seconds) || seconds<0 || seconds>=360000) return invalid
  const midnight=Date.parse(date+'T00:00:00Z')
  if (!Number.isFinite(midnight) || new Date(midnight).toISOString().slice(0,10)!==date) return invalid
  const nominal=midnight+seconds*1000
  const stamp=new Date(nominal).toISOString()
  if (stamp.startsWith('+')) return invalid
  const day=stamp.slice(0,10), clock=stamp.slice(11,seconds%60 ? 19 : 16)
  const noon=midnight+dayMs/2
  const localNoon=noon-(wallTime(noon)-noon)
  const instant=localNoon-dayMs/2+seconds*1000
  const reliable=Number.isFinite(instant) && wallTime(localNoon)===noon &&
    wallTime(instant)===nominal && wallTime(instant-hour)!==nominal && wallTime(instant+hour)!==nominal
  return {day,clock,instant:reliable ? instant : null}
}

// Only service dates covered by the operator's 9 December 2026 notice.
// These are descriptions, never a request to copy a different day's trips.
type Pattern = 'saturdayNoNight'|'sundayWithNight'|'sunday'|'saturday'
const exceptions = new Map<string,Pattern>([
  ['2026-12-24','saturdayNoNight'], ['2026-12-25','sundayWithNight'],
  ['2026-12-26','sunday'], ['2026-12-31','saturday'],
  ['2027-01-01','sunday'], ['2027-01-06','sunday'],
])

export function holidayService(agency:string, date:string) {
  return agency==='Blekingetrafiken' ? exceptions.get(date) : undefined
}

// A 25:05 boarding can still occur today even when its service date was
// yesterday. This bound never expands the dates supplied by the monitor.
export function earliestServiceDay(today:string, at:number) {
  const n=Date.parse(today+'T00:00:00Z')-Math.floor(at/86400)*dayMs
  return new Date(n).toISOString().slice(0,10)
}

// An independently documented exception, scoped to the printed boarding,
// verified stop IDs, direction, service date and operator. See validation/calendar.
export function schoolConflict(q:BoardingQuery, ids:{originId:string|null,destinationId:string|null}) {
  return q.agency==='Blekingetrafiken' && q.route==='250' && q.at===7*3600+24*60 &&
    ids.originId==='740000368' && ids.destinationId==='740000069' &&
    (q.oldDate==='2026-11-27' || q.newDate==='2026-11-27')
}

export type CalendarHold = 'school' | 'clock' | 'holiday'

// Auxiliary suggestions must pass the same checks as a primary boarding. A
// questionable late-night option cannot invalidate a separately proven trip.
export function calendarOptions(q:BoardingQuery, raw:BoardingResult):BoardingResult {
  if (q.agency!=='Blekingetrafiken' || (raw.decision!=='warn' && raw.decision!=='quiet')) return raw
  const eligible=(at:number|null)=>{
    if (at===null) return null
    const option={...q,oldDate:q.newDate,at}
    return calendarIssue(option,{...raw,earlier:null,later:null}) ? null : at
  }
  const earlier=eligible(raw.earlier), later=eligible(raw.later)
  if (earlier===raw.earlier && later===raw.later) return raw
  // Keep the reason for the hold when every proposed alternative is blocked.
  if (raw.decision==='warn' && earlier===null && later===null) return raw
  const result={...raw,earlier,later}
  if (raw.through) result.through=raw.through.filter(link=>
    link.side==='before' || link.boarding===q.at || link.boarding===earlier || link.boarding===later)
  return result
}

// The dated report still determines whether a departure is listed. Extra
// conditions may withhold a result, but cannot create or promote a departure.
export function calendarIssue(q:BoardingQuery, result:BoardingResult):CalendarHold|null {
  if (q.agency!=='Blekingetrafiken') return null
  if (schoolConflict(q,result)) return 'school'
  const times=[q.at,result.earlier,result.later].filter((v):v is number=>v!==null)
  if (serviceMoment(q.oldDate,q.at).instant===null ||
      times.some(at=>serviceMoment(q.newDate,at).instant===null)) return 'clock'
  if (times.some(at=>schoolConflict({...q,oldDate:q.newDate,at},result))) return 'school'
  // An after-midnight pickup can be an ordinary trip continuing past midnight.
  // A no-night-bus notice alone cannot establish that the bus was cancelled.
  if ((holidayService(q.agency,q.oldDate)==='saturdayNoNight' && q.at>=86400) ||
      (holidayService(q.agency,q.newDate)==='saturdayNoNight' && times.some(at=>at>=86400))) return 'holiday'
  return null
}
