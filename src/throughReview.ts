import type { BoardingQuery } from './boarding.ts'
import type { ReportRow, ScheduleReport, Side } from './report.ts'

type RecordSide={trip:Side,row:ReportRow,index:number}
type Stop=[id:string,name:string]

export type ThroughReview={
  incoming:string,outgoing:string,stop:string,stopId:string,at:number,
  arrival:number,revisitedAt:number,returnsAt:number
}

export type CompetingDirection={
  towards:string,competing:string,reachesAt:number,via:string,viaId:string,viaAt:number,
  terminal:string,terminalAt:number,sharedStops:number
}

// Karlshamn and several other towns share line 2. Source IDs, names and
// complete directed paths are essential. See validation/holdout26/THROUGH.md.
const city:Stop=['740032450','City Gross']
const destination:Stop=['740032538','Sjukhuset Länsmansvägen']
const hospital:Stop=['740010755','Sjukhuset']
const asarum:Stop=['740010042','Asarum kyrka']
const church:Stop=['740011106','Mörrums kyrka']
const station:Stop=['740011108','Mörrum Stationsvägen']
const centre:Stop[]=[
  ['740000073','Karlshamn Resecentrum'],['740040918','Centrum öst'],['740032558','Österslättskolan'],
  ['740032547','Väggaskolan'],['740032587','Campus Östra Piren'],['740040991','Karlshamn centrum väst'],
  ['740032449','Nya Stan'],city,
]
const viaAsarum:Stop[]=[
  ['740032534','Prästslätten'],['740032536','Norra Prästslätten'],['740032537','Fridhem'],destination,
  hospital,['740032453','Janneberg'],['740032454','Notavalla'],asarum,['740032486','Offerkällan'],
  ['740032487','Verkstadsvägen'],['740032488','Hannetorp Karlshamn'],['740032489','Torarpsvägen'],
  ['740032490','Torarp Ingärdahej'],['740032491','Gillabro'],['740032493','Transformatorvägen'],
  ['740032494','Hästaryd'],
]
const outward=[...centre,...viaAsarum,church]
const loop:Stop[]=[church,['740017979','Mörrum Bygatan'],['740011107','Mörrum Kungsvägen'],station,church]
const toCentre=[...centre].reverse()
// The return via Asarum skips Sjukhuset. The E22 path serves Sjukhuset
// instead of Sjukhuset Länsmansvägen. Never equate the two hospital stops.
const returning=[...loop,...viaAsarum.filter(s=>s!==hospital).reverse(),...toCentre]
const shortReturn=returning.slice(0,returning.indexOf(city)+1)
const express:Stop[]=[
  ...loop,['740032510','Lindegårdsvägen'],['740032509','Jössarinken'],['740032508','Viadukten E22'],
  hospital,['740032452','Baldersvägen'],['740032451','Gustavsborg'],...toCentre,
]

function follows(t:Side, path:Stop[]){
  const last=path.length-1
  if(!t.stopIds || t.stopIds.length!==path.length || t.calls.length!==path.length ||
     t.from!==path[0][1] || t.to!==path[last][1] || t.headsign!==t.to ||
     (t.direction && t.direction!==(path===outward?'0':'1')) ||
     t.time!==t.calls[0][2] || t.arrival!==t.calls[last][1]) return false
  let previous=0
  for(const [i,[id,label]] of path.entries()){
    const [name,arr,dep,pickup,dropoff,exact]=t.calls[i]
    if(t.stopIds[i]!==id || name!==label || !exact || arr===null || arr!==dep ||
       arr%60!==0 || arr<previous || pickup!==(i!==last) || dropoff!==(i!==0)) return false
    previous=arr
  }
  return true
}

// Sub-minute competition can veto a witness. Never round a candidate into one.
const sameMinute=(a:number,b:number)=>Math.floor(a/60)===Math.floor(b/60)

function clear(report:ScheduleReport,q:BoardingQuery,side:'before'|'after',records:RecordSide[]){
  if(!report.quality || report.board!==null) return false
  const indices=new Set(records.map(r=>r.index)), ids=new Set(records.map(r=>r.trip.id))
  return indices.size===records.length && ids.size===records.length &&
    records.every(({trip:t,row,index})=>report.rows[index]===row && row[side]===t &&
      row.oldDate===q.oldDate && row.newDate===q.newDate && row.route===q.route &&
      t.agency===q.agency && row.kind!=='review' && !row.alternatives.length) &&
    !report.quality.cases.some(c=>c.rows.some(i=>indices.has(i)) ||
      (c.kind==='notice' && c.oldDate===q.oldDate && c.newDate===q.newDate && c.route===q.route && c.agency===q.agency)) &&
    !report.through?.some(l=>l.side===side && l.oldDate===q.oldDate && l.newDate===q.newDate &&
      (ids.has(l.incoming)||ids.has(l.outgoing)))
}

// A clock coincidence documents two separate records. This function never
// grants permission to stay aboard, supplies an alternative or changes a hold.
export function throughReview(report:ScheduleReport,q:BoardingQuery,from:string,to:string,
  incoming:Side,before:RecordSide[]):ThroughReview|undefined {
  if(q.agency!=='Blekingetrafiken' || q.route!=='2' || from!==asarum[0] || to!==station[0] ||
     !follows(incoming,outward) || incoming.calls[outward.indexOf(asarum)][2]!==q.at) return
  const at=incoming.arrival
  const arrivals=before.filter(({trip:t})=>t.stopIds!.at(-1)===church[0] && sameMinute(t.arrival,at))
  const departures=before.filter(({trip:t})=>t.stopIds![0]===church[0] && sameMinute(t.time,at))
  if(arrivals.length!==1 || arrivals[0].trip!==incoming || departures.length!==1 ||
     !clear(report,q,'before',[arrivals[0],departures[0]])) return
  const outgoing=departures[0].trip
  if(outgoing.time!==at || (!follows(outgoing,shortReturn) && !follows(outgoing,returning))) return
  const arrival=outgoing.calls[loop.indexOf(station)][1]!
  const revisitedAt=outgoing.calls[loop.length-1][1]!
  const returnsAt=outgoing.calls[returning.indexOf(asarum)][1]!
  // Some evening visits have the same displayed minute. Their call order
  // is explicit, but the elapsed time between the two visits is unknown.
  if(!(q.at<at && at<arrival && arrival<=revisitedAt && revisitedAt<returnsAt)) return
  return {incoming:incoming.id,outgoing:outgoing.id,stop:church[1],stopId:church[0],at,arrival,revisitedAt,returnsAt}
}

// The regional archive supplies distinct directions for the two complete
// weekday paths. Require the exact reversed city segment and the entire
// dated holiday service pattern before excluding a competing old departure.
export function competingDirection(report:ScheduleReport,q:BoardingQuery,from:string,to:string,
  direct:Side,other:Side,before:RecordSide[],after:RecordSide[]):CompetingDirection|undefined {
  if(q.agency!=='Blekingetrafiken' || q.route!=='2' || q.oldDate!=='2026-12-16' ||
     q.newDate!=='2027-01-06' || from!==city[0] || to!==destination[0] ||
     !follows(direct,outward) || !follows(other,express) ||
     direct.calls[outward.indexOf(city)][2]!==q.at || other.calls[express.indexOf(city)][2]!==q.at) return
  const reachesAt=direct.calls[outward.indexOf(destination)][1]!
  const viaAt=other.calls[express.indexOf(hospital)][2]!
  if(!(direct.time<q.at && q.at<reachesAt && viaAt<q.at && q.at<other.arrival)) return
  if(before.some(({trip:t})=>t.stopIds![0]===centre[0][0] && sameMinute(t.time,other.arrival))) return

  const corridor=({trip:t}:RecordSide)=>t.stopIds!.includes(from) || t.stopIds!.includes(to)
  const old=before.filter(corridor), later=after.filter(corridor)
  if(!clear(report,q,'before',old) || !clear(report,q,'after',later)) return
  // The regional file contains 112 weekday trips on this corridor, with
  // 32 full outward trips via Asarum and three express trips via the E22.
  if(old.length!==112 || old.filter(r=>follows(r.trip,outward)).length!==32 ||
      old.filter(r=>follows(r.trip,express)).length!==3) return
  const boardings=old.filter(({trip:t})=>t.stopIds!.some((id,i)=>{
    const dep=t.calls[i][2]
    return id===from && (dep===null || !t.calls[i][5] || sameMinute(dep,q.at))
  }))
  if(boardings.length!==2 || !boardings.some(r=>r.trip===direct) || !boardings.some(r=>r.trip===other)) return

  // Check all sixteen outbound trips and all seventeen returns, including
  // the last trip continuing to the station. The regular scan separately
  // enforces a unique old boarding and the two-hour limit for alternatives.
  const starts:number[]=[], ends:number[]=[], returns:number[]=[]
  let finalStart:number|undefined
  for(const {trip:t} of later){
    if(follows(t,outward)){
      const departure=t.calls[outward.indexOf(city)][2]!
      if(departure===q.at || t.calls[outward.indexOf(destination)][1]!<=departure) return
      starts.push(departure)
      ends.push(t.arrival)
    } else if(follows(t,shortReturn)) returns.push(t.time)
    else if(finalStart===undefined && follows(t,returning)) {
      finalStart=t.time
      returns.push(t.time)
    }
    else return
  }
  for(const times of [starts,ends,returns]) {
    times.sort((a,b)=>a-b)
    if(times.some((at,i)=>i>0 && at-times[i-1]!==3600)) return
  }
  if(starts.length!==16 || returns.length!==17 || finalStart!==returns.at(-1) ||
     ends.some((at,i)=>at!==returns[i+1]) ||
     !starts.some(at=>at<q.at && q.at-at<=7200) || !starts.some(at=>at>q.at && at-q.at<=7200)) return
  return {towards:direct.id,competing:other.id,reachesAt,via:hospital[1],viaId:hospital[0],
    viaAt,terminal:other.to,terminalAt:other.arrival,sharedStops:centre.length}
}
