import type {ScheduleReport} from './report.ts'
import {reproduce,question,type HolidayGroup,type HolidayQuestion} from './holidayStudy.ts'
import {resolveForward} from './forwardStops.ts'

// The caller verifies the exact archive bytes before asking for either run.
// Compare both results, even if only one is selected. Never use a saved
// mapping as input to the live stop resolver.
export function verifyForward(file:ScheduleReport,group:HolidayGroup,c:HolidayQuestion,
  next:HolidayQuestion&{mappedFrom?:string,mappedTo?:string}){
  if(c.id!==next.id||c.route!==next.route||c.before!==next.before||c.from!==next.from||
     c.to!==next.to||c.retained!==next.retained)throw Error('Question changed')
  const original=reproduce(file,group,c)
  const mapped=resolveForward(file,question(group,c))
  if(mapped?.from!==next.mappedFrom||mapped?.to!==next.mappedTo||
    (mapped&&original.reason!=='unknown_stop'))throw Error('Stop proof changed')
  const current=reproduce(file,group,mapped?{...next,from:mapped.from,to:mapped.to}:next)
  return {original,current}
}
