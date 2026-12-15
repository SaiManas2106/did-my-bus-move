import {normalize} from '../../src/stopIdentity.ts'
import {sourceConflict} from '../../src/sourceAgreement.ts'
import {calendarIssue} from '../../src/serviceCalendar.ts'
import {project} from '../../src/scaleProof.ts'

// Apply only to the independently rebuilt dated comparisons below. The Python
// runner also compares both complete service dates in both national releases.
const totals={
  '1':[408,11127,268,7518],
  '2':[306,6337,145,3417],
  '4':[116,2589,33,809],
}
function scan(trips,q,a,b){
  const seen=new Set(),orig=normalize(q.from),dest=normalize(q.to)
  let direct=0,reverse=0,earlier=false,later=false
  for(const trip of trips){
    const ids=trip.stopIds
    if(trip.agency!==q.agency||!trip.id||seen.has(trip.id)||!ids||ids.length!==trip.calls.length)return null
    seen.add(trip.id)
    for(const [i,[name]] of trip.calls.entries()){
      const label=normalize(name)
      if(!ids[i]||(ids[i]===a)!==(label===orig)||(ids[i]===b)!==(label===dest))return null
    }
    const i=ids.indexOf(a),j=ids.indexOf(b)
    if(i<0)continue
    if(new Set(ids).size!==ids.length)return null
    let time=0
    for(const [k,[,arr,dep,board,exit,exact]] of trip.calls.entries()){
      if(!exact||!Number.isInteger(arr)||!Number.isInteger(dep)||arr%60||dep%60||
        arr<time||dep<arr||board!==(k<ids.length-1)||exit!==(k>0))return null
      time=dep
    }
    const at=trip.calls[i][2]
    if(i<j&&trip.calls[j][1]>at){
      if(at===q.at)direct++
      else if(Math.abs(at-q.at)<=7200){
        if(at<q.at)earlier=true
        else later=true
      }
    }else if(at===q.at){
      if(j<0||j>=i||!trip.calls[i][3]||trip.calls[j][2]>=trip.calls[i][1]||
        trips.some(t=>t.time===trip.arrival&&t.stopIds?.[0]===ids.at(-1)))return null
      reverse++
    }
  }
  return {direct,reverse,earlier,later}
}

// A simultaneous departure in the other direction cannot replace the trip.
// A short turn, split, uncertain time or unknown identity remains unanswered.
export function direction(report,q,r){
  const {originId:a,destinationId:b}=r
  if(!Object.hasOwn(totals,q.route)||q.agency!=='Blekingetrafiken'||!a||!b||a===b||
     q.at<18000||q.at>=82800||!Number.isInteger(q.at)||q.at%60||
     r.decision!=='held'||r.split||r.through?.length||
     !(r.reason==='partial'&&r.anchors===1||q.route==='4'&&r.reason==='uncertain')||
     r.sameMinute!==0||calendarIssue(q,r)||sourceConflict(q,r)||
     report.source!=='archive'||report.board!==null||report.through?.length||
     report.hashes.join('/')!=='7d306c11d31902fc4a42beff9ca1f2d2e760609dcab0cb612e263b167dcef380/7c9d5aef5a386d7c3e1aaca8949f3db51487b5aacf69b489b866d37cba4f8588'||
     report.quality?.versions.join('/')!=='2026-12-12/2026-12-14'||
     q.oldDate+'/'+q.newDate!==(q.route==='4'?'2026-12-18/2027-01-01':'2026-12-17/2026-12-31')||
     report.rows.some(row=>row.route!==q.route||row.newDate!==q.newDate||row.oldDate!==q.oldDate||
        row.reason==='coverage_gap'))return null
  const days=['before','after'].map(key=>report.rows.flatMap(row=>row[key]?[row[key]]:[]))
  const counts=days.flatMap(trips=>[trips.length,trips.reduce((n,t)=>n+t.calls.length,0)])
  if(counts.some((v,i)=>totals[q.route][i]!==v))return null
  // A connected review group includes other minutes. Require consensus
  // within the actual duplicates and one exact original at this minute.
  if(r.reason==='uncertain'){
    const kinds=report.quality.cases.map(item=>item.kind)
    if(kinds.length!==1||kinds[0]!=='duplicate')return null
    const [start,end]=['before','after'].map(key=>project(report.rows.flatMap(row=>
      row[key]?[{trip:row[key],duplicate:row.reason==='duplicate'}]:[]),q,a,b))
    if(!start||!end||start.direct.length!==1||end.direct.length||!end.earlier||!end.later)return null
    return 'changed'
  }
  const [old,next]=days.map(ts=>scan(ts,q,a,b))
  return old&&next&&old.direct===1&&next.direct===0&&old.reverse<=1&&next.reverse<=1&&
    (old.reverse||next.reverse)&&next.earlier&&next.later?'changed':null
}
