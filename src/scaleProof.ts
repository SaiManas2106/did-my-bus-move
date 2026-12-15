import type {BoardingQuery, BoardingResult} from './boarding.ts'
import {normalize} from './stopIdentity.ts'
import type {ScheduleReport, Side} from './report.ts'
import {calendarIssue} from './serviceCalendar.ts'
import {holidayConstraint} from './holidayConstraints.ts'
import {plannerVeto} from './plannerVeto.ts'
import {weekdayConflict} from './weekdayEvidence.ts'

// Complete line inventories (trips, calls) from the two pinned national files.
// Counts catch clipped exports. The caller must also authenticate both ZIPs
// and rebuild the reports. Report metadata alone cannot authenticate a file.
const inventories=new Map<string,number[]>([
  ['1/2026-12-18/2026-12-25',[423,11440,192,5326]],
  ['150/2026-12-18/2026-12-25',[38,1640,37,1536]],
  ['150/2026-12-19/2026-12-26',[25,1050,21,884]],
  ['150/2026-12-19/2027-01-02',[25,1050,25,1050]],
])

type Entry={trip:Side,duplicate:boolean}
type Projection={direct:Side[],reverse:Side|null,earlier:boolean,later:boolean}

// Every relevant trip must be simple, fully timed and regular. Some line
// numbers are shared between towns. Check both endpoints even on short turns.
function regular(t:Side) {
  const ids=t.stopIds!
  if(new Set(ids).size!==ids.length || t.headsign!==t.to ||
     t.time!==t.calls[0][2] || t.arrival!==t.calls.at(-1)![1])return false
  let last=0
  for(const [i,[,arr,dep,pickup,drop,exact]] of t.calls.entries()){
    if(!exact || arr===null || dep===null || arr%60!==0 || dep%60!==0 ||
       arr<last || dep<arr || pickup!==(i!==ids.length-1) || drop!==(i!==0))return false
    last=dep
  }
  return true
}

export function project(entries:Entry[],q:BoardingQuery,a:string,b:string):Projection|null {
  const ids=new Set<string>(), from=normalize(q.from), to=normalize(q.to)
  const groups=new Map<string,Entry[]>()
  for(const entry of entries){
    const t=entry.trip, stops=t.stopIds
    if(!stops || stops.length!==t.calls.length || t.agency!==q.agency || ids.has(t.id))return null
    ids.add(t.id)
    for(const [i,[name]] of t.calls.entries()){
      const text=normalize(name)
      if((text===from)!==(stops[i]===a) || (text===to)!==(stops[i]===b))return null
    }
    if((stops.includes(a)||stops.includes(b)) && !regular(t))return null
    const key=JSON.stringify([stops[0],stops.at(-1),t.time])
    const members=groups.get(key)??[]
    members.push(entry)
    groups.set(key,members)
  }

  const out:Projection={direct:[],reverse:null,earlier:false,later:false}
  for(const group of groups.values()){
    if(group.some(e=>e.duplicate!==(group.length>1)))return null
    // A connected review case can contain many different departures.
    // Require consensus within each true duplicate group on this side.
    // No majority vote, even if only one member disagrees.
    const trips=group.map(e=>e.trip)
    const projections=trips.map(t=>{
      const i=t.stopIds!.indexOf(a), j=t.stopIds!.indexOf(b)
      return [t.calls[i]??null,t.calls[j]??null,Math.sign(j-i)]
    })
    const key=JSON.stringify(projections[0])
    if(projections.some(p=>JSON.stringify(p)!==key))return null

    const t=trips[0], stops=t.stopIds!
    const i=stops.indexOf(a),j=stops.indexOf(b)
    if(i<0)continue
    const dep=t.calls[i][2]!
    if(j>i && t.calls[j][1]!>dep){
      if(dep===q.at){
        if(out.direct.length)return null
        out.direct=trips
      }else if(Math.abs(dep-q.at)<=7200){
        if(dep<q.at)out.earlier=true
        else out.later=true
      }
    }else if(dep===q.at){
      // A reverse service must already have left the destination, must
      // actually board here, and cannot have a simultaneous handoff.
      if(j<0 || j>=i || trips.length!==1 || out.reverse || !t.calls[i][3] ||
         t.calls[j][2]!>=t.calls[i][1]! || t.arrival<=dep ||
         entries.some(e=>e.trip.stopIds![0]===stops.at(-1) && e.trip.time===t.arrival))return null
      out.reverse=t
    }
  }
  return out
}

// For the separate offline retest only. Input is a parsed full report plus
// the original safety hold. The result does not select a vehicle or an option.
export function proveMinute(report:ScheduleReport,q:BoardingQuery,result:BoardingResult):'same'|'changed'|null {
  const {originId:a,destinationId:b}=result
  const expected=inventories.get([q.route,q.oldDate,q.newDate].join('/'))
  if(!expected || q.agency!=='Blekingetrafiken' || q.at%60!==0 || q.at<18000 || q.at>=82800 ||
     result.decision!=='held' || !['partial','uncertain'].includes(result.reason) ||
     !a || !b || a===b || result.split || result.through?.length || result.sameMinute ||
     report.source!=='archive' || report.board!==null || report.pairs.length!==1 ||
     report.pairs[0][0]!==q.oldDate || report.pairs[0][1]!==q.newDate || report.through?.length ||
     report.hashes[0]!=='3bc9bf5a83616e561fd9889eb67fb337fd60fb1f7e7a50a68cba763ba3dac8f6' ||
     report.hashes[1]!=='3211b8ec43041b3df397a44c22500cd7b17f5c39a3d100d49410a5dd3be17141' ||
     report.quality?.versions.join('/')!=='2026-12-06/2026-12-09' ||
     report.quality.cases.some(c=>!['ambiguous','conflict','duplicate'].includes(c.kind)) ||
     calendarIssue(q,result) || holidayConstraint(q,a,b) || plannerVeto(q,a,b))return null

  const before:Entry[]=[],after:Entry[]=[]
  for(const row of report.rows){
    if(row.route!==q.route || row.oldDate!==q.oldDate || row.newDate!==q.newDate ||
       (row.kind==='review' && row.reason!=='duplicate' &&
        (row.reason!=='uncertain_match'||!row.alternatives.length)))return null
    const duplicate=row.reason==='duplicate'
    if(row.before)before.push({trip:row.before,duplicate})
    if(row.after)after.push({trip:row.after,duplicate})
  }
  const counts=[before,after].flatMap(list=>[list.length,list.reduce((n,e)=>n+e.trip.calls.length,0)])
  if(counts.some((n,i)=>n!==expected[i]))return null
  const old=project(before,q,a,b), current=project(after,q,a,b)
  if(!old || !current || !old.direct.length || (old.reverse && current.reverse) ||
     (result.reason==='partial' && !old.reverse && !current.reverse) ||
     (result.oldId && result.oldId!==old.direct[0].id) ||
     weekdayConflict(q,a,b,old.direct,current.direct))return null

  if(current.direct.length){
    // Retention of a duplicated minute requires identical sets of complete
    // paths, including access and calls, across the two dates. Ignore trip IDs.
    if(old.reverse || current.reverse || old.direct.length<2)return null
    const paths=(trips:Side[])=>trips.map(t=>JSON.stringify([t.stopIds,t.calls])).sort()
    return JSON.stringify(paths(old.direct))===JSON.stringify(paths(current.direct))?'same':null
  }
  // No inference from a disputed duplicate anchor or from a service gap.
  return old.direct.length===1 && current.earlier && current.later?'changed':null
}
