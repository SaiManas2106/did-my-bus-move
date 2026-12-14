import { normalize, resolveStops, sole, type IdentityPolicy } from './stopIdentity.ts'
import { distantBoarding, type DistantEvidence } from './distantBoarding.ts'
import { throughReview, competingDirection, type ThroughReview, type CompetingDirection } from './throughReview.ts'
import { mondayEvidence, type MondayEvidence } from './mondayEvidence.ts'
import { pairedLoop, type LoopEvidence } from './pairedLoop.ts'
import { weekdayConflict, type WeekdayConflict } from './weekdayEvidence.ts'
import { schoolConflict } from './serviceCalendar.ts'
import { holidayConstraint } from './holidayConstraints.ts'
import { plannerVeto } from './plannerVeto.ts'
export { normalize } from './stopIdentity.ts'
import type { ReportRow, ScheduleReport, Side } from './report.ts'

export type BoardingQuery = {
  route:string, agency:string, oldDate:string, newDate:string, from:string, to:string, at:number
}
type File = 'before' | 'after'
type RecordSide = { trip:Side, row:ReportRow, index:number }
type Split = { side:File, stop:string, at:number, incoming:string, outgoing:string }
type Continuation = Split & {boarding:number, onward:number}
export type BoardingDecision = 'warn'|'quiet'|'held'|'missing'
export type BoardingReason = 'scope'|'incomplete'|'coverage'|'identity'|'unknown_stop'|'unavailable'|'school'|
  'multiple'|'repeated'|'access'|'uncertain'|'partial'|'split'|'no_nearby'|'retained'|'absent'|'publication'|'distant'|'estimatedStop'|'driverAgreement'|'plannerConflict'
export type BoardingResult = {
  decision:BoardingDecision, reason:BoardingReason, earlier:number|null, later:number|null,
  mapping:string|null, split:Split|null, originId:string|null, destinationId:string|null,
  oldId:string|null, newId:string|null, anchors:number, sameMinute:number
  through?:Continuation[]
  loop?:LoopEvidence
  distant?:DistantEvidence
  monday?:MondayEvidence
  throughReview?:ThroughReview
  competingDirection?:CompetingDirection
  publication?:WeekdayConflict
  opposite?:{towards:string, alreadyPassed:string, reachesAt:number, passedAt:number}
}

const windowSeconds = 120 * 60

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

function touches(t:Side,i:number,at:number,until=at) {
  const c=t.calls[i]
  if (c[2]!==null && c[2]>=at && c[2]<=until) return true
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
  return until>=min && at<=max
}

// Scan the entire line rather than the chosen counterpart. An unresolved
// assignment between whole trips need not make a boarding time ambiguous.
function scan(trips:RecordSide[], from:string, to:string, at:number, blocked:Set<number>,
  report:ScheduleReport, side:File, q:BoardingQuery) {
  const confirmed = new Map<number,Continuation[]>()
  const onward = new Map<string,Side>()
  if (report.through?.length) {
    const legs = new Map(trips.map(r=>[r.trip.id,r]))
    for (const link of report.through) {
      if (link.side!==side || link.agency!==q.agency || link.route!==q.route ||
          link.oldDate!==q.oldDate || link.newDate!==q.newDate) continue
      const next = legs.get(link.outgoing)
      if (next && !blocked.has(next.index)) onward.set(link.incoming,next.trip)
    }
  }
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
    // Follow only explicit links in this date pair. A chain is evidence only
    // after reaching the requested drop-off. Never bridge a missing edge or
    // use an earlier arrival as permission to board at the junction.
    let leg=t, dest=j
    const path:Continuation[]=[]
    const boundaries=new Set<string>()
    while (dest===-1) {
      const next=onward.get(leg.id)
      if (!next) break
      const boundary=leg.stopIds!.at(-1)!
      // In an explicitly linked circuit the requested destination must be
      // on the first pass. Do not follow a second edge or reuse an origin.
      const back=next.stopIds!.indexOf(boundary,1)
      if (back!==-1) {
        const target=sole(next,to)
        if (leg!==t || target<=0 || target>=back ||
            next.stopIds!.slice(0,back).includes(from) || onward.has(next.id)) {
          dest=-2
          break
        }
      }
      if (boundaries.has(boundary) || (back===-1 && sole(next,from)!==-1) ||
          next.stopIds!.some(id=>boundaries.has(id))) {
        dest=-2
        break
      }
      boundaries.add(boundary)
      path.push({side,stop:leg.to,at:leg.arrival,onward:next.time,boarding:dep,
        incoming:leg.id,outgoing:next.id})
      leg=next
      dest=sole(leg,to)
    }
    if (dest===-2) {
      if (dep===at) reason='repeated'
      unsafe.add(dep)
      continue
    }
    if (dest<=(leg===t?i:0)) {
      if (dep===at) {
        if (partial) reason='multiple'
        partial=t
      }
      continue
    }
    const end=leg.calls[dest]
    if (!end[4] || !end[5] || end[1]===null || end[1]<dep) {
      if (dep===at) reason='access'
      unsafe.add(dep)
      continue
    }
    const matches=times.get(dep)??[]
    matches.push(t)
    times.set(dep,matches)
    if (path.length) confirmed.set(dep,path)
  }
  const exact=times.get(at)??[]
  if (exact.length>1) reason='multiple'
  const options = [...times.keys()].filter(time=>time!==at && times.get(time)!.length===1 && !unsafe.has(time))
  return {exact,options,partial,reason,confirmed}
}

// Two old records can share the boarding minute in opposite directions. Only
// resolve this particular collision. A short turn, a lone reverse record in
// the later file, or a trip that might continue back cannot prove absence.
function oppositeDeparture(direct:Side, reverse:Side, trips:RecordSide[], report:ScheduleReport,
  query:BoardingQuery, from:string, to:string):BoardingResult['opposite'] {
  if (direct.id===reverse.id) return
  for (const t of [direct,reverse]) {
    const ids=t.stopIds!
    if (new Set(ids).size!==ids.length || trips.filter(r=>r.trip.id===t.id).length!==1) return
    if (report.through?.some(l=>l.side==='before' && l.oldDate===query.oldDate && l.newDate===query.newDate &&
        (l.incoming===t.id || l.outgoing===t.id))) return
  }
  const i=sole(direct,from), j=sole(direct,to)
  const a=sole(reverse,to), b=sole(reverse,from)
  if (i<0 || j<=i || a<0 || b<=a) return
  const finish=direct.calls[j], passed=reverse.calls[a], boarding=reverse.calls[b]
  // The scan has already checked exact pickup at the same second on both
  // records and exact alighting on the direct ride. Require a timed and
  // permitted reverse segment too, with no simultaneous or missing endpoint.
  if (finish[1]===null || finish[1]<=query.at || !passed[5] || !passed[3] || !passed[4] ||
      passed[1]===null || passed[2]===null || !boarding[4] || boarding[1]===null ||
      passed[2]>=boarding[1] || !reverse.calls.at(-1)![5]) return
  if (trips.some(({trip})=>trip.stopIds![0]===reverse.stopIds!.at(-1) && trip.time===reverse.arrival)) return
  return {towards:direct.id,alreadyPassed:reverse.id,reachesAt:finish[1],passedAt:passed[2]}
}

/** For full reports validated by parseReport. Outcomes describe only these schedule files. */
export function checkBoarding(report:ScheduleReport, q:BoardingQuery, policy:IdentityPolicy = 'current'):BoardingResult {
  const result = {
    earlier:null, later:null, mapping:null, split:null, originId:null, destinationId:null,
    oldId:null, newId:null, anchors:0, sameMinute:0
  } as Omit<BoardingResult,'decision'|'reason'>
  const finish = (decision:BoardingDecision, reason:BoardingReason):BoardingResult=>({...result,decision,reason})
  const {agency,route,oldDate,newDate,at}=q
  const from=normalize(q.from), to=normalize(q.to)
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
  const stops=resolveStops(before,after,agency,route,from,to,policy)
  Object.assign(result,stops.ids)
  if (stops.issue) return finish(stops.issue==='identity'?'held':'missing',stops.issue)
  const directionCheck=policy==='current' || policy==='pre-north' || policy==='pre-west'
  if (directionCheck && schoolConflict(q,stops.ids)) return finish('held','school')
  const a=result.originId!, b=result.destinationId!
  const constraint=holidayConstraint(q,a,b)
  if (constraint) return finish('held',constraint)
  const old=scan(before,a,b,at,blocked,report,'before',q)
  const current=scan(after,a,b,at,blocked,report,'after',q)
  result.anchors=old.exact.length
  result.sameMinute=current.exact.length
  if (old.exact.length===1) result.oldId=old.exact[0].id
  if (current.exact.length===1) result.newId=current.exact[0].id
  if (policy==='current' && old.reason==='repeated' && current.reason==='repeated' &&
      !old.partial && !current.partial && !result.anchors && !result.sameMinute) {
    const proof=pairedLoop(report,q,a,b,before,after)
    if(proof) {
      Object.assign(result,proof,{anchors:1,sameMinute:1})
      return finish('quiet','retained')
    }
  }
  if (old.reason) return finish('held',old.reason)
  // A separate short turn cannot remove a direct departure proven on both
  // dates. Never infer absence from a record ending short of the destination.
  const retained=old.exact.length===1 && current.exact.length===1
  if (old.partial && old.exact.length===1 && directionCheck) {
    const opposite=oppositeDeparture(old.exact[0],old.partial,before,report,q,a,b)
    if (opposite) result.opposite=opposite
  }
  if (policy==='current' && old.partial && !result.opposite) {
    if (!old.exact.length) {
      const evidence=throughReview(report,q,a,b,old.partial,before)
      if (evidence) result.throughReview=evidence
    } else if (old.exact.length===1 && !current.reason && !current.partial && !current.exact.length) {
      const evidence=competingDirection(report,q,a,b,old.exact[0],old.partial,before,after)
      if (evidence) result.competingDirection=evidence
    }
  }
  if (old.partial && !retained && !result.opposite && !result.competingDirection) {
    result.split=handoff(old.partial,before,'before',a,b)
    return finish('held',result.split?'split':'partial')
  }
  if (policy==='current' && !current.reason && !current.partial) {
    const conflict=weekdayConflict(q,a,b,old.exact,current.exact)
    if(conflict) {
      result.publication=conflict
      return finish('held','publication')
    }
  }
  if (!old.exact.length) {
    if (policy==='current' && !current.reason && !current.partial && !current.exact.length) {
      const evidence=mondayEvidence(report,q,a,b)
      if (evidence) result.monday=evidence
    }
    return finish('missing','unavailable')
  }
  if (current.reason) return finish('held',current.reason)
  // A passenger checking a printed HH:MM cannot distinguish a different
  // second in that minute. It cannot prove exact retention or absence.
  const minute=at-at%60
  if (policy==='current' && !current.exact.length && after.some(({trip})=>
    trip.calls.some((c,i)=>trip.stopIds![i]===a && i<trip.calls.length-1 &&
      c[2]!==at && touches(trip,i,minute,minute+59)))) {
    return finish('held','uncertain')
  }
  if (current.partial && !retained) {
    result.split=handoff(current.partial,after,'after',a,b)
    return finish('held',result.split?'split':'partial')
  }
  for (const time of current.options) {
    if (time<at && (result.earlier===null || time>result.earlier)) result.earlier=time
    if (time>at && (result.later===null || time<result.later)) result.later=time
  }
  const links=[old.confirmed.get(at),current.confirmed.get(at),
    current.confirmed.get(result.earlier??-1),current.confirmed.get(result.later??-1)]
    .flatMap(path=>path??[])
  if (links.length) result.through=links
  if (current.exact.length) return finish('quiet','retained')
  if (result.earlier===null && result.later===null) {
    const evidence=policy==='current' && !old.partial && !links.length && distantBoarding(report,q,a,b)
    if(!evidence) return finish('held','no_nearby')
    result.distant=evidence
  }
  // Only an otherwise warranted warning can reach this point. A dated
  // contradiction neither confirms retention nor recommends alternatives.
  if (plannerVeto(q,a,b)) {
    result.earlier=result.later=null
    delete result.distant
    delete result.through
    delete result.competingDirection
    return finish('held','plannerConflict')
  }
  return finish('warn',result.distant?'distant':'absent')
}
