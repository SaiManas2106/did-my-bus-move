import type { ScheduleReport } from './report.ts'

type Shift = { day:string, route:string, position:number, origin:string, at:number,
  before:number, after:number, arrival:boolean }
type Stop = { id:string, name:string, shifts:Shift[] }

// Pair only stable stop IDs on aligned journeys. At a call with both changes,
// prefer a regular pickup. Arrival changes require permitted drop-off.
export function stopChanges(report:ScheduleReport, route:string) {
  const calls = new Map<string,Stop>()
  for (const row of report.rows) {
    if (route && row.route!==route) continue
    const a=row.before, b=row.after
    if (!a || !b || !['earlier','later','changed'].includes(row.kind)) continue
    for (const [i,old] of a.calls.entries()) {
      const current=b.calls[i]
      const id=a.stopIds?.[i]
      if (!id || id!==b.stopIds?.[i] || !current || !old[5] || !current[5]) continue
      const departure = i<a.calls.length-1 && old[3] && current[3] &&
        old[2]!==null && current[2]!==null && old[2]!==current[2]
      if (!departure && !(i>0 && old[4] && current[4] && old[1]!==null &&
          current[1]!==null && old[1]!==current[1])) continue
      const stop = calls.get(id) ?? {id,name:current[0],shifts:[]}
      const field=departure?2:1
      stop.shifts.push({day:row.newDate,route:row.route,position:i+1,origin:a.from,at:a.time,
        before:old[field]!,after:current[field]!,arrival:!departure})
      calls.set(id,stop)
    }
  }
  return [...calls.values()].sort((a,b)=>b.shifts.length-a.shifts.length ||
    a.name.localeCompare(b.name,'sv') || a.id.localeCompare(b.id))
}
