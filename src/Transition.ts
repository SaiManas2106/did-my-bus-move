import { checkedPublicationLag, object, sameEvidence, type Check, type MonitorData } from './monitor.ts'
import { changes } from './schedule.ts'

const stops:Record<string,[string,string,string,string]> = {
  '600':['740000069','740020510','Ronneby Resecentrum','Karlskrona Kungsplan'],
  '150':['740000104','740001537','Kallinge torg','Bergåsa station'],
  '1':['740032193','740031870','Lyckeby Slottsbacken','Saltö'],
}
const pilot=['600','150','1'].flatMap(route=>{
  const [fromId,toId,from,to]=stops[route]
  const card=changes.find(c=>c.route===route)!
  return card.verifiedDates.map(date=>({date,route,fromId,toId,from,to,departure:card.time,arrival:card.arrival!}))
})
type Row=typeof pilot[number]
const reasons=['match','different','access','identity','repeated','approximate'] as const
type Reason=typeof reasons[number]
type Entry={trip:string,arrival:number|null,reason:Reason}
type Result={records:Entry[],outcome:Reason|'outside'|'noService'|'missing'|'conflict'}
type Evidence={sha256:string,results:Result[]}
const seconds=(s:string)=>Number(s.slice(0,2))*3600+Number(s.slice(3))*60

function validEvidence(x:unknown):x is Evidence {
  if(!object(x)||Object.keys(x).length!==2||typeof x.sha256!=='string'||!/^[a-f0-9]{64}$/.test(x.sha256)||
      !Array.isArray(x.results)||x.results.length!==pilot.length) return false
  return x.results.every((result:unknown,i:number)=>{
    if(!object(result)||Object.keys(result).length!==2||!Array.isArray(result.records)||result.records.length>32) return false
    const reasonsSeen=new Set<unknown>(), trips=new Set<string>()
    for(const entry of result.records){
      if(!object(entry)||Object.keys(entry).length!==3||typeof entry.trip!=='string'||!entry.trip.trim()||
          entry.trip.length>128||trips.has(entry.trip)||!reasons.some(reason=>reason===entry.reason)) return false
      const {arrival,reason}=entry
      if(arrival!==null&&(typeof arrival!=='number'||!Number.isInteger(arrival)||arrival<0||arrival>=360000)) return false
      if(reason==='repeated'&&arrival!==null) return false
      if((reason==='match'||reason==='different')&&(arrival===null||
        (arrival===seconds(pilot[i].arrival))!==(reason==='match')||arrival<seconds(pilot[i].departure))) return false
      trips.add(entry.trip)
      reasonsSeen.add(reason)
    }
    if(!trips.size) return ['outside','noService','missing'].some(v=>v===result.outcome)
    return reasonsSeen.size>1 ? result.outcome==='conflict' : reasonsSeen.has(result.outcome)
  })
}

function reading(event:Check,localDate:string) {
  const {id,checked,published,status,start,end,skipped,issue,version,digest,pilotEvidence}=event
  const evidence=pilotEvidence===undefined ? null : validEvidence(pilotEvidence) ? pilotEvidence : undefined
  return {id,checked,published,status,start,end,skipped,localDate,
    version:issue?null:version,digest:issue?null:digest,evidence}
}

function counts(checks:ReturnType<typeof reading>[],row:Row,i:number){
  const covered=checks.filter(e=>e.version&&e.start<=row.date&&row.date<=e.end&&!e.skipped.includes(row.date))
  const current=covered.filter(e=>e.published&&e.version!>=e.published)
  const measured=current.filter(e=>e.evidence)
  const matched=measured.filter(e=>e.evidence!.results[i].outcome==='match')
  const cutoff=Date.parse(row.date+'T'+row.departure+':00+01:00')
  return {checks:checks.length,covered:covered.length,current:current.length,
    measured:measured.length,matched:matched.length,beforeDeparture:matched.filter(e=>Date.parse(e.checked)<cutoff).length}
}

// Bind both the raw archive evidence and the exported counts to this exact
// monitor response. Unsupported older snapshots cannot certify past journeys.
export function checkedPilotWeek(data:MonitorData) {
  const raw=data.pilotWeek
  const lag=checkedPublicationLag(data)
  if(!lag||!object(raw)||!sameEvidence(['1','150','600'],data.routes)||data.days!==7) return null
  const observations=data.events.slice().reverse().map((e,i)=>reading(e,lag.observations[i].localDate))
  if(observations.some(e=>e.evidence===undefined||(e.evidence&&!e.version))) return null
  const latest=data.events.find(e=>e.issue===null)
  let baseline=null
  if(latest){
    if(!object(raw.baseline)||!validEvidence(raw.baseline.evidence)) return null
    if(latest.pilotEvidence!==undefined&&!sameEvidence(latest.pilotEvidence,raw.baseline.evidence)) return null
    baseline={id:latest.id,checked:latest.checked,version:latest.version!,digest:latest.digest!,evidence:raw.baseline.evidence}
  }
  const rows=pilot.map((row,i)=>{
    const prior=observations.filter(e=>e.localDate<row.date)
    return {...row,before:counts(prior,row,i),onOrAfter:counts(observations.slice(prior.length),row,i)}
  })
  const report={format:'pilot-week/1',historyPruned:lag.historyPruned,baseline,rows,observations}
  return sameEvidence(report,raw)?report:null
}
