import type { BoardingQuery } from './boarding.ts'
import type { Side } from './report.ts'
import { holidayService } from './serviceCalendar.ts'

// The first two weekday columns in the November edition both lack a date
// qualifier. The December feed calendars alternate between them. A missing
// minute in one file cannot overrule the published boarding by itself.
const grid='https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=3'
const calls:[string, number, number][]=[
  ['740032450',358,356], // City Gross
  ['740000073',367,365], // Karlshamn
  ['740010755',371,369], // Sjukhuset
  ['740032600',382,380], // Pukaviks rondell
  ['740010864',387,385], // Kylinge väg 121
  ['740000488',395,393], // Jämshög Bygatan
  ['740011176',403,401], // Olofström
  ['740032879',409,407], // Norra Vilboken
]

export type WeekdayConflict={grid:string, minutes:number[], missingOn:string[]}

function ordinary(agency:string,day:string) {
  const weekday=new Date(day+'T00:00:00Z').getUTCDay()
  return day>='2026-08-10' && day<='2027-06-13' && weekday>=1 && weekday<=5 && !holidayService(agency,day)
}

// This rule can only withhold a decision. It supplies neither a mapping
// nor a suggested time. Use the same rule for printed and full archive names.
export function weekdayConflict(q:BoardingQuery,from:string,to:string,old:Side[],current:Side[]):WeekdayConflict|null {
  if(q.agency!=='Blekingetrafiken' || q.route!=='630' || (old.length && current.length)) return null
  const i=calls.findIndex(([id])=>id===from)
  const j=calls.findIndex(([id])=>id===to)
  if(i<0 || j<=i) return null
  const [,first,second]=calls[i]
  const minutes=[first*60,second*60].sort((a,b)=>a-b)
  if(!minutes.includes(q.at)) return null
  const missingOn=[...new Set([q.oldDate,q.newDate].filter((day,index)=>
    !(index?current:old).length && ordinary(q.agency,day)))]
  return missingOn.length ? {grid,minutes,missingOn} : null
}
