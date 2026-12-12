import type { ReportRow, ScheduleReport, Side } from './report.ts'

export type BoardingQuery = {
  route:string, agency:string, oldDate:string, newDate:string, from:string, to:string, at:number
}
type File = 'before' | 'after'
type RecordSide = { trip:Side, row:ReportRow, index:number }
type Split = { side:File, stop:string, at:number, incoming:string, outgoing:string }
export type BoardingDecision = 'warn'|'quiet'|'held'|'missing'
export type BoardingReason = 'scope'|'incomplete'|'coverage'|'identity'|'unknown_stop'|'unavailable'|
  'multiple'|'repeated'|'access'|'uncertain'|'partial'|'split'|'no_nearby'|'retained'|'absent'
export type BoardingResult = {
  decision:BoardingDecision, reason:BoardingReason, earlier:number|null, later:number|null,
  mapping:string|null, split:Split|null, originId:string|null, destinationId:string|null,
  oldId:string|null, newId:string|null, anchors:number, sameMinute:number
}

export const normalize = (s:string) => s.normalize('NFC').trim().replace(/\s+/gu,' ').toLowerCase()
const windowSeconds = 120 * 60

// Publication-specific names require corroborating IDs and ordered calls in
// each source, independent of any departure time. See LINE5.md and LINE123.md.
function dalby(trips:RecordSide[]) {
  return trips.some(({trip:t})=>t.calls.some(([name],i)=>
    normalize(name)==='nättraby dalby' && t.stopIds?.[i]==='740011165' &&
    t.stopIds[i+1]==='740025541' && normalize(t.calls[i+1][0])==='nättraby kyrka' &&
    t.stopIds.indexOf('740023372',i+2)>=0))
}

function kvarnen(trips:RecordSide[], reverse:boolean) {
  // Orient the evidence in the Sanda to Kvarnen direction. Some journeys
  // continue round a loop via Sturkö skola and some skip Bredavik brygga.
  return trips.some(({trip})=>{
    const ids=trip.stopIds!
    const step=reverse?-1:1
    const i=sole(trip,'740031984'), j=sole(trip,'740000469')
    if (i<0 || j<0 || (j-i)*step<4) return false
    const matches=(k:number,id:string,name:string)=>ids[k]===id && normalize(trip.calls[k][0])===name
    const direct=(j-i)*step===4
    return matches(i,'740031984','sanda') &&
      matches(i+step,'740031983','tockatorp') &&
      matches(i+2*step,'740031982','sturköhallen') &&
      matches(i+3*step,'740031977','hålan') &&
      (direct || matches(j-step,'740031978','sturkö skola')) &&
      matches(j,'740000469','sturkö kvarnen') &&
      (matches(j+step,'740031976','bredavik') || matches(j+step,'740072446','bredavik brygga'))
  })
}

// A public name must map to one raw stop identifier in each file and back again.
function identity(trips:RecordSide[], name:string) {
  let id:string|null=null
  for (const {trip} of trips) {
    for (const [i,c] of trip.calls.entries()) {
      if (normalize(c[0])!==name) continue
      const next = trip.stopIds?.[i]
      if (!next || (id && next!==id)) return false
      id = next
    }
  }
  if (id && trips.some(({trip:t})=>t.calls.some(([n],i)=>t.stopIds?.[i]===id && normalize(n)!==name))) return false
  return id
}

const sole = (trip:Side,id:string) => {
  const pos = trip.stopIds!.indexOf(id)
  return pos===trip.stopIds!.lastIndexOf(id) ? pos : -2
}

// An exact handoff can explain a missing direct trip. It never counts as one.
// Only describe a single incident where both records and the boundary are clear.
function handoff(incoming:Side, trips:RecordSide[], side:File, from:string, to:string):Split|null {
  const end = incoming.calls.at(-1)!
  const id = incoming.stopIds!.at(-1)!
  if (id===from || id===to || !end[5] || end[1]===null || sole(incoming,id)<0) return null
  const at = end[1]
  const starts = trips.filter(({trip})=>trip.stopIds![0]===id && trip.time===at)
  const ends = trips.filter(({trip})=>trip.stopIds!.at(-1)===id && trip.arrival===at)
  if (starts.length!==1 || ends.length!==1) return null
  const next = starts[0].trip
  const j = sole(next,to), back = sole(next,from)
  // An onward record can return to the origin after the requested destination.
  if (next.id===incoming.id || (back!==-1 && back<=j) || sole(next,id)!==0 || j<=0 ||
      !next.calls[0][5] || normalize(next.from)!==normalize(end[0]) ||
      !next.calls[j][4] || !next.calls[j][5] || next.calls[j][1]===null) return null
  return {side,stop:end[0],at,incoming:incoming.id,outgoing:next.id}
}

function touches(t:Side,i:number,at:number) {
  const c=t.calls[i]
  if (c[2]===at) return true
  if (c[5] && c[2]!==null) return false
  // Use surrounding exact calls to bound an unknown boarding time.
  let min=t.calls[0][5]?t.time:0, max=t.calls.at(-1)![5]?t.arrival:360000
  for (let k=i-1;k>=0;k--) {
    const [ ,arr,dep,,,exact]=t.calls[k]
    if (exact && (dep??arr)!==null) { min=(dep??arr)!; break }
  }
  for (let k=i+1;k<t.calls.length;k++) {
    const [ ,arr,dep,,,exact]=t.calls[k]
    if (exact && (arr??dep)!==null) { max=(arr??dep)!; break }
  }
  return at>=min && at<=max
}

// Scan the entire line rather than the chosen counterpart. An unresolved
// assignment between whole trips need not make a boarding time ambiguous.
function scan(trips:RecordSide[], from:string, to:string, at:number, blocked:Set<number>) {
  const times = new Map<number,Side[]>()
  const unsafe = new Set<number>()
  let partial:Side|null=null
  let reason:BoardingReason|null=null
  for (const {trip:t,row,index} of trips) {
    const ids = t.stopIds!
    const i = sole(t,from), j = sole(t,to)
    if (i===-1 || i===ids.length-1) continue
    if (i===-2 || j===-2) {
      t.calls.forEach((c,k)=>{
        if (ids[k]!==from || k===ids.length-1) return
        if (touches(t,k,at)) reason='repeated'
        if (c[2]!==null) unsafe.add(c[2])
      })
      continue
    }
    const start = t.calls[i]
    const dep = start[2]
    if (dep===null || !start[5]) {
      if (touches(t,i,at)) reason='uncertain'
      if (dep!==null) unsafe.add(dep)
      continue
    }
    if (Math.abs(dep-at)>windowSeconds) continue
    const reviewed = blocked.has(index) || (row.kind==='review' &&
      (row.reason!=='uncertain_match' || !row.alternatives.length))
    if (reviewed || !start[3]) {
      if (dep===at) reason=reviewed?'uncertain':'access'
      unsafe.add(dep)
      continue
    }
    if (j<=i) {
      if (dep===at) {
        if (partial) reason='multiple'
        partial=t
      }
      continue
    }
    const end=t.calls[j]
    if (!end[4] || !end[5] || end[1]===null || end[1]<dep) {
      if (dep===at) reason='access'
      unsafe.add(dep)
      continue
    }
    const matches=times.get(dep)??[]
    matches.push(t)
    times.set(dep,matches)
  }
  const exact=times.get(at)??[]
  if (exact.length>1) reason='multiple'
  const options = [...times.keys()].filter(time=>time!==at && times.get(time)!.length===1 && !unsafe.has(time))
  return {exact,options,partial,reason}
}

/** For full reports validated by parseReport. Outcomes describe only these schedule files. */
export function checkBoarding(report:ScheduleReport, q:BoardingQuery):BoardingResult {
  const result = {
    earlier:null, later:null, mapping:null, split:null, originId:null, destinationId:null,
    oldId:null, newId:null, anchors:0, sameMinute:0
  } as Omit<BoardingResult,'decision'|'reason'>
  const finish = (decision:BoardingDecision, reason:BoardingReason):BoardingResult=>({...result,decision,reason})
  const {agency,route,oldDate,newDate,at}=q
  let from=normalize(q.from), to=normalize(q.to)
  if (!agency.trim() || !route.trim() || !from || !to || from===to ||
      !Number.isInteger(at) || at<0 || at>=360000 ||
      !report.pairs.some(([a,b])=>a===oldDate && b===newDate)) return finish('held','scope')
  if (report.board!==null || !report.quality) return finish('held','incomplete')
  const before:RecordSide[]=[], after:RecordSide[]=[]
  for (const [index,row] of report.rows.entries()) {
    if (row.route!==route || row.oldDate!==oldDate || row.newDate!==newDate) continue
    for (const side of ['before','after'] as const) {
      const trip=row[side]
      if (!trip || trip.agency!==agency) continue
      if (row.reason==='coverage_gap') return finish('held','coverage')
      if (!trip.stopIds || trip.stopIds.length!==trip.calls.length) return finish('held','incomplete')
      const list=side==='before'?before:after
      list.push({trip,row,index})
    }
  }
  if (!before.length || !after.length) return finish('held','coverage')
  const blocked=new Set<number>()
  for (const item of report.quality.cases) {
    if (item.agency!==agency || item.route!==route || item.oldDate!==oldDate || item.newDate!==newDate) continue
    if (item.kind==='coverage') return finish('held','coverage')
    if (item.kind!=='ambiguous') for (const index of item.rows) blocked.add(index)
  }
  if (from==='dalby' && agency==='Blekingetrafiken' && route==='5' && to==='karlskrona centrum' &&
      [before,after].every(trips=>identity(trips,from)===null && dalby(trips))) {
    result.mapping='Nättraby Dalby'
    from=normalize(result.mapping)
  }
  if (agency==='Blekingetrafiken' && route==='123' &&
      ((from==='sanda' && to==='kvarnen') || (from==='kvarnen' && to==='sanda')) &&
      [before,after].every(trips=>identity(trips,'kvarnen')===null && kvarnen(trips,from==='kvarnen'))) {
    result.mapping='Sturkö Kvarnen'
    if (from==='kvarnen') from=normalize(result.mapping)
    else to=normalize(result.mapping)
  }
  for (const field of ['originId','destinationId'] as const) {
    const name=field==='originId'?from:to
    const left=identity(before,name), right=identity(after,name)
    if (left===null || right===null) return finish('missing','unknown_stop')
    if (!left || left!==right) return finish('held','identity')
    result[field]=left
  }
  const a=result.originId!, b=result.destinationId!
  if (a===b || (result.mapping==='Nättraby Dalby' && (a!=='740011165' || b!=='740023372')) ||
      (result.mapping==='Sturkö Kvarnen' && ![a,b].every(id=>['740031984','740000469'].includes(id))))
    return finish('held','identity')
  const old=scan(before,a,b,at,blocked), current=scan(after,a,b,at,blocked)
  result.anchors=old.exact.length
  result.sameMinute=current.exact.length
  if (old.exact.length===1) result.oldId=old.exact[0].id
  if (current.exact.length===1) result.newId=current.exact[0].id
  if (old.reason) return finish('held',old.reason)
  // A separate short turn cannot remove a direct departure proven on both
  // dates. Never infer absence from a record ending short of the destination.
  const retained=old.exact.length===1 && current.exact.length===1
  if (old.partial && !retained) {
    result.split=handoff(old.partial,before,'before',a,b)
    return finish('held',result.split?'split':'partial')
  }
  if (!old.exact.length) return finish('missing','unavailable')
  if (current.reason) return finish('held',current.reason)
  if (current.partial && !retained) {
    result.split=handoff(current.partial,after,'after',a,b)
    return finish('held',result.split?'split':'partial')
  }
  for (const time of current.options) {
    if (time<at && (result.earlier===null || time>result.earlier)) result.earlier=time
    if (time>at && (result.later===null || time<result.later)) result.later=time
  }
  if (current.exact.length) return finish('quiet','retained')
  if (result.earlier===null && result.later===null) return finish('held','no_nearby')
  return finish('warn','absent')
}
