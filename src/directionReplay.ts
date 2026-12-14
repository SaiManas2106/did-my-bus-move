import {terminalDirection} from './terminalDirection.ts'
import {question, type HolidayGroup,type HolidayQuestion} from './holidayStudy.ts'
import type {ScheduleReport} from './report.ts'
import {clock} from './reviews.ts'
import record from '../validation/forward/spandel.json' with {type:'json'}

// Independent planner and endpoint records are checked after the blind path test.
// The old hold remains in both published studies, even on a successful replay.
export function directionReplay(file:ScheduleReport,group:HolidayGroup,c:HolidayQuestion){
  const found=terminalDirection(file,question(group,c))
  if(!Object.hasOwn(record.cases,c.id)){
    if(found)throw Error('Unexpected direction proof')
    return null
  }
  const row=record.cases[c.id as keyof typeof record.cases]
  const {direct,opposite}=row
  if(!found||c.reason!=='partial'||c.retained||group.dates.join('/')!==record.oldDate+'/'+record.date||
    direct.trip!==found.direct||opposite.trip!==found.reverse||direct.board!==c.before||opposite.board!==c.before||
    direct.platforms!=='BA'||opposite.platforms!=='AA'||clock(found.passed)!==opposite.from||
    clock(found.reaches)!==direct.finish||direct.segment.length!==found.stops||
    clock(found.earlier)!==row.preceding||clock(found.later)!==row.following)throw Error('Direction evidence changed')
  return row
}
