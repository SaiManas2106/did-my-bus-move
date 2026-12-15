import {checkBoarding,normalize,type BoardingQuery,type BoardingResult} from './boarding.ts'
import {parseReport,type ScheduleReport,type Side} from './report.ts'
import {archiveSignature} from './archiveSignature.ts'
import {calendarIssue} from './serviceCalendar.ts'
import {checkedAdvice,disputeFor,priorAdvice} from './sourceAgreement.ts'
import {holidayConstraint} from './holidayConstraints.ts'
import {plannerVeto} from './plannerVeto.ts'
import inventory from '../validation/departures/inventory.json' with {type:'json'}
import observations from '../validation/departures/dalby.json' with {type:'json'}

type Answer='same'|'changed'|'held'
export type AutomaticResult={
  answer:Answer,previous:Answer,reason:string,
  method:'original'|'station'|'direct'|'planner'|'withheld'
  originId:string|null,destinationId:string|null,from:string,to:string
}
export type AutomaticChecker=(q:BoardingQuery)=>AutomaticResult
type Stop={id:string,name:string}
type Day={trips:Side[],links:Map<string,Side>}
const agency='Blekingetrafiken'
const verdict=(r:BoardingResult):Answer=>r.decision==='quiet'?'same':r.decision==='warn'?'changed':'held'

// These are station identities corroborated in LOCATIONS.md, DALBY.md and
// ../scale/STOPS.md. The entire signed inventory must match, including all
// neighbouring calls on every branch. A time is never used to infer a name.
const names:[string,string,string,string[]][]=[
  ['Amiralen','Karlskrona Amiralen','740031800',['1','2','4']],
  ['Kungsplan','Karlskrona Kungsplan','740020510',['1','2']],
  ['Sturkövägen','Sturkövägen vägskäl E22','740022583',['2']],
  ['Uranvägen','Uranvägen Torskors','740031859',['4']],
  ['Dalby','Nättraby Dalby','740011165',['5']],
  ['Holmsjö','Holmsjö station','740000771',['175']],
]

function stations(route:string,days:Day[]){
  const labels=new Map<string,Stop|null>()
  const byId=new Map<string,Set<string>>()
  for(const {trips} of days)for(const t of trips){
    t.calls.forEach(([name],i)=>{
      const key=normalize(name),id=t.stopIds![i]
      const existing=labels.get(key)
      if(!existing&&existing!==null)labels.set(key,{name,id})
      else if(existing?.id!==id)labels.set(key,null)
      const aliases=byId.get(id)??new Set<string>()
      aliases.add(key)
      byId.set(id,aliases)
    })
  }
  for(const [key,stop] of labels)if(stop&&byId.get(stop.id)?.size!==1)labels.set(key,null)
  for(const [printed,full,id,lines] of names){
    if(!lines.includes(route))continue
    const stop=labels.get(normalize(full)),key=normalize(printed)
    if(stop?.id===id&&!labels.has(key))labels.set(key,stop)
  }
  return (text:string)=>labels.get(normalize(text))
}

const boundary='740011165'
const landmarks=['740001537','740032192',boundary,'740032099','740000564']
function seconds(text:string){
  const [h,m]=text.split(':').map(Number)
  return (h*60+m)*60
}

// Positive, dated zero-change itineraries only. Simultaneous records alone
// cannot establish a through journey. A changed or partial inventory fails
// authentication before any of these links can be used.
function joins(trips:Side[],date:string){
  const links=new Map<string,Side>(),used=new Set<string>()
  for(const window of observations.searches){
    if(window.day!==date||window.origin==='D')continue
    for(const entry of window.journeys){
      const times=(entry[1] as string[]).map(seconds)
      const at=times[2]
      const left=trips.filter(t=>t.stopIds!.at(-1)===boundary&&t.arrival===at)
      const right=trips.filter(t=>t.stopIds![0]===boundary&&t.time===at)
      if(left.length!==1||right.length!==1||links.has(left[0].id)||used.has(right[0].id))
        throw Error('Indeterminate through journey')
      const a=left[0],b=right[0]
      const ids=[...a.stopIds!.slice(0,-1),...b.stopIds!.slice(0,7)]
      const calls=[...a.calls.slice(0,-1),...b.calls.slice(0,7)]
      let last=-1
      for(const [i,id] of landmarks.entries()){
        const pos=ids.indexOf(id),call=calls[pos]
        if(pos<=last||!call[5]||call[2]!==times[i]||!(i===4?call[4]:call[3]))
          throw Error('Unconfirmed planner path')
        last=pos
      }
      links.set(a.id,b)
      used.add(b.id)
    }
  }
  return links
}

type Evidence={exists:boolean,planner:boolean}
function inspect(day:Day,a:string,b:string,at:number):Evidence|null{
  const paths=new Set<string>()
  let planner=false,short=false
  for(const t of day.trips){
    const ids=t.stopIds!,i=ids.indexOf(a)
    if(i<0)continue
    const c=t.calls[i]
    if(c[2]!==at)continue
    if(!c[3])continue
    if(!c[5]||ids.lastIndexOf(a)!==i)return null
    const j=ids.indexOf(b)
    if(j!==ids.lastIndexOf(b))return null
    const onward=day.links.get(t.id)
    if(j>i){
      if(!t.calls[j][4]||!t.calls[j][5]||(t.calls[j][1]??0)<=at)return null
      // Only a consensus of the complete segment counts as one boarding.
      paths.add(JSON.stringify([c[2],ids.slice(i,j+1),t.calls.slice(i+1,j+1)]))
      continue
    }
    const terminal=ids.at(-1)
    const connects=day.trips.some(v=>v.stopIds![0]===terminal&&v.time===t.arrival)
    if(j>=0){
      if((t.calls[j][2]??Infinity)>=(c[1]??0)||connects)return null
      continue
    }
    if(!connects){short=true;continue}
    // Only the directly observed part of the second record can corroborate
    // this crossing. The return section cannot extend the selected journey.
    const dest=onward?.stopIds!.indexOf(b)??-1
    if(!onward||dest<1||dest>6||!onward.calls[dest][4]||!onward.calls[dest][5]||
       (onward.calls[dest][1]??0)<=at||!landmarks.slice(0,2).includes(a)||
       !landmarks.slice(3).includes(b))return null
    planner=true
    paths.add(JSON.stringify([ids.slice(i),t.calls.slice(i),onward.calls.slice(0,dest+1)]))
  }
  if(paths.size>1||(!paths.size&&short))return null
  return {exists:paths.size===1,planner}
}

export function candidate(report:ScheduleReport){
  const route=report.rows[0]?.route
  return !!route&&Object.hasOwn(inventory,route)&&report.source==='archive'&&report.pairs.length===1&&
    inventory[route as keyof typeof inventory].oldDate===report.pairs[0][0]&&
    inventory[route as keyof typeof inventory].newDate===report.pairs[0][1]
}

// The checker keeps its own copy. A change to an import during or after
// verification cannot be observed by a previously authenticated checker.
// The interface returns schedule facts only, never saveable advice or options.
export async function prepareAutomatic(input:ScheduleReport):Promise<AutomaticChecker|null>{
  if(!candidate(input)||!globalThis.crypto?.subtle)return null
  const report=parseReport(structuredClone(input))
  const route=report.rows[0].route
  const pin=inventory[route as keyof typeof inventory]
  if(await archiveSignature(report)!==pin.hash)return null
  const {oldDate,newDate}=pin
  const days=(['before','after'] as const).map((key,i)=>{
    const trips=report.rows.flatMap(row=>row[key]?[row[key]]:[])
    const links=route==='5'?joins(trips,i?newDate:oldDate):new Map<string,Side>()
    return {trips,links}
  })
  const station=stations(route,days)
  return q=>{
    const raw=checkBoarding(report,q)
    const prior=priorAdvice(q,raw)
    const base=checkedAdvice(q,raw)
    const previous=calendarIssue(q,prior)?'held':verdict(prior)
    const out:AutomaticResult={answer:'held',previous,method:'withheld',reason:base.reason,
      originId:base.originId,destinationId:base.destinationId,from:q.from,to:q.to}
    if(q.agency!==agency||q.route!==route||q.oldDate!==oldDate||q.newDate!==newDate||
      !Number.isInteger(q.at)||q.at%60!==0||q.at<18000||q.at>=82800)
      return {...out,reason:'scope'}
    const a=station(q.from),b=station(q.to)
    if(base.dispute||calendarIssue(q,base)){
      // Let the reader reopen a disputed boarding by its physical stops.
      // The veto still takes precedence over every positive journey check.
      return a&&b&&a.id!==b.id?{...out,originId:a.id,destinationId:b.id}:out
    }
    if(!a||!b||a.id===b.id)return {...out,reason:'identity'}
    const mapped={...q,from:a.name,to:b.name}
    const changed=a.name!==q.from||b.name!==q.to
    const current=changed?checkedAdvice(mapped,checkBoarding(report,mapped)):base
    Object.assign(out,{originId:a.id,destinationId:b.id,from:a.name,to:b.name})
    const dispute=disputeFor(mapped,{...current,originId:a.id,destinationId:b.id,decision:'warn'})
    if(current.dispute||dispute||calendarIssue(mapped,current)||holidayConstraint(mapped,a.id,b.id)||
       plannerVeto(mapped,a.id,b.id))return {...out,reason:'plannerConflict'}
    if(current.originId&&current.originId!==a.id||current.destinationId&&current.destinationId!==b.id)
      return {...out,reason:'identity'}
    const answer=verdict(current)
    if(answer!=='held'){
      if(previous!=='held'&&previous!==answer)return {...out,reason:'identity'}
      return {...out,answer,method:previous==='held'?'station':'original',reason:current.reason}
    }
    if(!['unknown_stop','partial','uncertain','multiple','no_nearby','split'].includes(current.reason))
      return {...out,reason:current.reason}
    const old=inspect(days[0],a.id,b.id,q.at)
    if(!old?.exists)return {...out,reason:current.reason}
    const next=inspect(days[1],a.id,b.id,q.at)
    if(!next)return {...out,reason:current.reason}
    return {...out,answer:next.exists?'same':'changed',method:old.planner||next.planner?'planner':'direct',
      reason:next.exists?'retained':'absent'}
  }
}
