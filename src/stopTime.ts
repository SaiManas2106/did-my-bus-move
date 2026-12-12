import type { BoardingQuery, BoardingResult } from './boarding.ts'
import type { ScheduleReport, Side } from './report.ts'

// This is evidence about one boarding stop across all directions. It can
// explain a hold, never promote it to a direct journey or a saved alert.
export type StopTime = {
  status:'listed'|'absent'
  before:string
  after:string|null
  terminal:string[]
}

function couldOverlap(t:Side,i:number,minute:number) {
  // Bound an estimated or untimed pickup by the surrounding exact calls.
  let start=0, end=360000
  for (let k=i-1;k>=0;k--) {
    const [,arr,dep,,,exact]=t.calls[k]
    if (exact && (dep??arr)!==null) { start=(dep??arr)!; break }
  }
  for (let k=i+1;k<t.calls.length;k++) {
    const [,arr,dep,,,exact]=t.calls[k]
    if (exact && (arr??dep)!==null) { end=(arr??dep)!; break }
  }
  return start<minute+60 && end>=minute
}

export function inspectStopTime(report:ScheduleReport,q:BoardingQuery,result:BoardingResult):StopTime|null {
  const {split,originId}=result
  if (result.decision!=='held' || result.reason!=='split' || split?.side!=='before' ||
      !originId || !report.quality || report.board!==null) return null
  const minute=q.at-q.at%60
  const matches=(e:{route:string,oldDate:string,newDate:string})=>e.route===q.route &&
    e.oldDate===q.oldDate && e.newDate===q.newDate
  const blocked=new Set<number>()
  for (const item of report.quality.cases) {
    if (item.agency!==q.agency || !matches(item)) continue
    if (item.kind==='coverage') return null
    if (item.kind!=='ambiguous') for (const i of item.rows) blocked.add(i)
  }
  const lookup=(side:'before'|'after')=>{
    let total=0
    const terminal:string[]=[]
    let trip:string|null=null
    for (const [index,row] of report.rows.entries()) {
      const t=row[side]
      if (!matches(row) || !t || t.agency!==q.agency) continue
      if (row.reason==='coverage_gap' || !t.stopIds) return null
      for (const [i,id] of t.stopIds.entries()) {
        if (id!==originId) continue
        const [,arr,dep,pickup,,exact]=t.calls[i]
        const suspect=blocked.has(index) || (row.kind==='review' &&
          (row.reason!=='uncertain_match' || !row.alternatives.length))
        if (i===t.calls.length-1) {
          if (!suspect && exact && arr!==null && arr>=minute && arr<minute+60) terminal.push(t.id)
          continue
        }
        if (!exact || dep===null) {
          if (couldOverlap(t,i,minute)) return null
          continue
        }
        if (pickup && !suspect) total++
        if (dep<minute || dep>=minute+60) continue
        if (!pickup || suspect || trip || t.stopIds.indexOf(id)!==t.stopIds.lastIndexOf(id)) return null
        if (side==='before' && dep!==q.at) return null
        trip=t.id
      }
    }
    // A file with no regular departures here cannot establish an absent minute.
    return total ? {trip,terminal:terminal.sort()} : null
  }
  const before=lookup('before'), after=lookup('after')
  if (!before?.trip || before.trip!==split.incoming || !after) return null
  return {status:after.trip?'listed':'absent',before:before.trip,after:after.trip,terminal:after.terminal}
}
