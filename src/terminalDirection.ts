import {checkBoarding, type BoardingQuery} from './boarding.ts'
import type {ScheduleReport,Side} from './report.ts'
import {calendarIssue} from './serviceCalendar.ts'
import {plannerVeto} from './plannerVeto.ts'
import {weekdayConflict} from './weekdayEvidence.ts'

export type TerminalProof={
  direct:string, reverse:string, reaches:number, passed:number, stops:number,
  earlier:number, later:number, passengerAlert:false
}

function complete(t:Side) {
  const ids=t.stopIds
  if(!ids || ids.length!==t.calls.length || new Set(ids).size!==ids.length)return false
  let last=t.time
  for(const [,arr,dep,,,exact] of t.calls){
    if(!exact||arr===null||dep===null||arr%60||dep%60||arr<last||dep<arr)return false
    last=dep
  }
  return t.time===t.calls[0][2] && t.arrival===last
}

// A schedule-only explanation for one type of hold. Callers must authenticate
// the complete archive bytes first. Never rewrite a call or drop an opposing trip.
export function terminalDirection(file:ScheduleReport,q:BoardingQuery):TerminalProof|null{
  if(file.source!=='archive'||file.board!==null||!file.quality||file.pairs.length!==1||
    q.agency!=='Blekingetrafiken'||q.at%60!==0||q.at<18000||q.at>=82800||
    file.through?.some(l=>l.route===q.route&&l.agency===q.agency)||
    file.quality.cases.some(c=>c.route===q.route&&c.agency===q.agency&&c.kind!=='ambiguous'))return null
  const base=checkBoarding(file,q)
  const {originId:a,destinationId:b}=base
  if(!a||!b||base.decision!=='held'||base.reason!=='partial'||!base.oldId||base.anchors!==1||
    base.sameMinute||base.split||plannerVeto(q,a,b))return null
  const before:Side[]=[],after:Side[]=[]
  for(const row of file.rows){
    if(row.route!==q.route)continue
    for(const side of ['before','after'] as const){
      const trip=row[side]
      if(!trip||trip.agency!==q.agency)continue
      if(row.oldDate!==q.oldDate||row.newDate!==q.newDate||!trip.stopIds)return null
      if(!trip.stopIds.includes(a)&&!trip.stopIds.includes(b))continue
      if(!complete(trip)||row.kind==='review'&&(row.reason!=='uncertain_match'||!row.alternatives.length))return null
      const list=side==='before'?before:after
      list.push(trip)
    }
  }
  for(const trips of [before,after]){
    if(new Set(trips.map(t=>t.id)).size!==trips.length)return null
  }
  const simultaneous=before.filter(t=>t.calls[t.stopIds!.indexOf(a)]?.[2]===q.at)
  if(simultaneous.length!==2)return null
  const direct=simultaneous.find(t=>t.id===base.oldId)
  const reverse=simultaneous.find(t=>t.id!==base.oldId)
  if(!direct||!reverse)return null
  const path=direct.stopIds!.slice(direct.stopIds!.indexOf(a))
  const back=reverse.stopIds!
  const j=back.indexOf(a)
  if(path.length<3||j!==path.length-1||j===back.length-1||path.at(-1)!==b||
     path.some((id,i)=>back[j-i]!==id)||reverse.stopIds!.at(-1)!==direct.stopIds![0])return null
  const first=reverse.calls[0],last=direct.calls.at(-1)!,other=reverse.calls[j]
  if(!first[3]||first[4]||last[3]||!last[4]||!other[3]||!other[4]||
    reverse.time>=other[1]!||direct.arrival<=q.at||reverse.arrival<=q.at||
    weekdayConflict(q,a,b,[direct],[]))return null
  // A continuation could take the opposing bus back towards the destination.
  if(file.rows.some(({before:t})=>t&&t.agency===q.agency&&t.time===reverse.arrival&&
    t.stopIds?.[0]===back.at(-1)))return null
  const available=new Set<number>()
  for(const t of after){
    const i=t.stopIds!.indexOf(a)
    if(i<0)continue
    const call=t.calls[i],time=call[2]!
    if(time===q.at)return null
    if(t.stopIds!.indexOf(b)<=i)continue
    if(!call[3]||!t.calls.at(-1)![4]||t.arrival<=time||available.has(time)||
       t.stopIds!.length-i!==path.length||path.some((id,k)=>t.stopIds![i+k]!==id))return null
    available.add(time)
  }
  const earlier=Math.max(...[...available].filter(t=>t<q.at))
  const later=Math.min(...[...available].filter(t=>t>q.at))
  if(q.at-earlier>7200||later-q.at>7200||calendarIssue(q,{...base,earlier,later}))return null
  return {direct:direct.id,reverse:reverse.id,reaches:direct.arrival,passed:reverse.time,
    stops:path.length,earlier,later,passengerAlert:false}
}
