import type { BoardingQuery } from './boarding.ts'
import type { ScheduleReport, Side } from './report.ts'
import { holidayService } from './serviceCalendar.ts'
import { normalize } from './stopIdentity.ts'

type Observation={id:string,at:number,arrival:number}
export type MondayEvidence={grid:string,before:Observation[],after:Observation[]}

const grid='https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_2_260810_270613.pdf'
const segment=[
  ['740032616','Hanöhus'],['740000584','Hällevik hamn'],['740032615','Hälleviks skola'],
  ['740011491','Stiby Backe'],['740023362','Stiby vsk'],['740032625','Hagalund'],
  ['740032626','Tallparken'],['740032627','Hannetorp'],['740010614','Hosaby'],
  ['740059479','Österbo'],['740000588','Mjällby centrum'],
]
const hanohus=segment[0], mjallby=segment.at(-1)!
const endpoints=[hanohus,mjallby]

// All published Monday boardings on this pair. Page 2 has Monday and
// Thursday columns followed by separate Thursday-only columns. Page 5
// includes a short journey ending at Hanöhus. See holdout26/GAPS.md.
function published(side:'before'|'after',reverse:boolean) {
  const clocks=reverse
    ? '06:06 07:06 08:06 09:06 10:06 11:06 12:06 13:20 14:20 15:20 16:20 17:20 17:43 18:20 19:20 21:20 22:23'
    : (side==='before'?'05:27':'05:19')+
      ' 06:27 07:27 08:27 09:27 10:27 11:27 12:27 13:41 14:41 15:41 16:41 17:41 18:41 19:41 21:07 21:17'
  return new Set(clocks.split(' ').map(value=>{
    const [hour,minute]=value.split(':').map(Number)
    return hour*3600+minute*60
  }))
}

function calls(trips:Side[],side:'before'|'after',reverse:boolean,at:number) {
  const remaining=[published(side,false),published(side,true)]
  const seen=new Set<string>()
  const nearby:Observation[]=[]
  let local=0
  for (const t of trips) {
    if (!t.stopIds || t.stopIds.length!==t.calls.length || seen.has(t.id)) return null
    seen.add(t.id)
    for (const [i,id] of t.stopIds.entries()) {
      for (const [code,name] of endpoints) {
        if ((id===code)!==(normalize(t.calls[i][0])===normalize(name))) return null
      }
    }
    const a=t.stopIds.indexOf(hanohus[0]), b=t.stopIds.indexOf(mjallby[0])
    if (b<0 && a<0) continue
    local++
    if (a!==t.stopIds.lastIndexOf(hanohus[0]) || b!==t.stopIds.lastIndexOf(mjallby[0]) || b<0) return null
    const origin=reverse?b:a
    if (origin>=0 && (!t.calls[origin][5] || t.calls[origin][2]===null || t.calls[origin][2]===at)) return null
    if (a<0) continue // A short or express record does not serve the pair.
    const returning=b<a
    const step=returning?-1:1
    if (a+(segment.length-1)*step!==b) return null
    for (const [i,[id,name]] of segment.entries()) {
      const k=a+i*step
      const [label,arr,dep,pickup,dropoff,exact]=t.calls[k]
      if (t.stopIds[k]!==id || normalize(label)!==normalize(name) || arr===null || dep!==arr ||
          !pickup || !dropoff || !exact) return null
    }
    const start=t.calls[Math.min(a,b)][2]!, arrival=t.calls[Math.max(a,b)][1]!
    if (!remaining[Number(returning)].delete(start) || arrival-start!==(returning?9:11)*60) return null
    if (returning===reverse && Math.abs(start-at)<=7200) nearby.push({id:t.id,at:start,arrival})
  }
  // Withhold even the source comparison if the corridor inventory changes.
  if (trips.length!==306 || local!==63 || remaining[0].size!==2 || remaining[1].size!==1 ||
      !remaining[Number(reverse)].has(at) || !nearby.length) return null
  return nearby.sort((a,b)=>a.at-b.at)
}

/** A discrepancy between two published sources. Nearby records are for
 * inspection only. They never supply a missing original boarding. */
export function mondayEvidence(report:ScheduleReport,q:BoardingQuery,originId:string,
                               destinationId:string):MondayEvidence|null {
  const {quality}=report
  if (q.agency!=='Blekingetrafiken' || q.route!=='2' || q.oldDate!=='2026-12-07' ||
      q.newDate!=='2026-12-14' || holidayService(q.agency,q.oldDate) || holidayService(q.agency,q.newDate) ||
      report.source!=='archive' || report.board!==null || report.hashes[0]===report.hashes[1] ||
      report.pairs.length!==1 || report.pairs[0][0]!==q.oldDate || report.pairs[0][1]!==q.newDate ||
      !quality || quality.versions[0]!=='2026-11-25' || quality.versions[1]!=='2026-12-09' ||
      quality.cases.some(c=>c.route===q.route) || report.through?.some(l=>l.route===q.route)) return null
  for (const [i,date] of [q.oldDate,q.newDate].entries()) {
    const [lo,hi]=quality.coverage[i]
    if ((lo && lo>date) || (hi && hi<date)) return null
  }
  const reverse=originId===mjallby[0]
  const [from,to]=reverse?[mjallby,hanohus]:[hanohus,mjallby]
  if (originId!==from[0] || destinationId!==to[0] || normalize(q.from)!==normalize(from[1]) ||
      normalize(q.to)!==normalize(to[1]) || !published('before',reverse).has(q.at)) return null
  const trips={before:[] as Side[],after:[] as Side[]}
  for (const row of report.rows) {
    if (row.route!==q.route) continue
    if (row.oldDate!==q.oldDate || row.newDate!==q.newDate || row.kind==='review' ||
        (row.reason!=='same_stops' && row.reason!=='shared_stops') ||
        row.alternatives.length || row.before?.agency!==q.agency || row.after?.agency!==q.agency) return null
    trips.before.push(row.before)
    trips.after.push(row.after)
  }
  const before=calls(trips.before,'before',reverse,q.at)
  const after=calls(trips.after,'after',reverse,q.at)
  if (!before || !after) return null
  return {grid:grid+'#page='+(reverse?5:2),before,after}
}
