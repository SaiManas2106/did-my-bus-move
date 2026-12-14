import { loopBoarding } from './loopBoarding.ts'
import type { BoardingQuery } from './boarding.ts'
import type { ReportRow, ScheduleReport, Side } from './report.ts'

type RecordSide={trip:Side,row:ReportRow,index:number}
export type LoopEvidence={pickup:number,dropoff:number,total:number,arrival:number}

// A repeated terminal can establish retention, never disappearance. Both
// schedules must consist of the same single circuit, with no gaps in pairing.
// Consecutive circuits can meet at a terminal but never compose a journey.
export function pairedLoop(report:ScheduleReport,q:BoardingQuery,from:string,to:string,
  before:RecordSide[],after:RecordSide[]) {
  if(!before.length || before.length!==after.length) return
  const same=(r:Pick<BoardingQuery,'route'|'oldDate'|'newDate'|'agency'>)=>
    r.route===q.route && r.oldDate===q.oldDate && r.newDate===q.newDate && r.agency===q.agency
  if(report.through?.some(same)||report.quality?.cases.some(same))return
  const template=before[0].trip
  const oldTrips=new Set<string>(), newTrips=new Set<string>(), starts=new Set<number>()
  let selected:{oldId:string,newId:string,loop:LoopEvidence}|undefined
  for(const {trip,row} of before) {
    const next=row.after
    if(!next || next.agency!==q.agency || row.kind!=='unchanged' || row.reason!=='same_stops' || row.alternatives.length ||
      !trip.id || !next.id || oldTrips.has(trip.id) || newTrips.has(next.id) || starts.has(trip.time) ||
      !trip.stopIds || !next.stopIds || trip.calls.length!==template.calls.length || next.calls.length!==trip.calls.length ||
      trip.direction!==template.direction || trip.headsign!==template.headsign ||
      trip.direction!==next.direction || trip.headsign!==next.headsign) return
    const pair=loopBoarding(trip,from,to)
    const other=loopBoarding(next,from,to)
    if(!pair || !other || pair.pickup!==other.pickup || pair.dropoff!==other.dropoff ||
      trip.calls.some((c,i)=>trip.stopIds![i]!==template.stopIds![i] || trip.stopIds![i]!==next.stopIds![i] ||
        template.calls[i][0]!==c[0] || c.some((value,j)=>value!==next.calls[i][j]))) return
    starts.add(trip.time)
    oldTrips.add(trip.id)
    newTrips.add(next.id)
    if(trip.calls[pair.pickup][2]===q.at) {
      if(selected) return
      selected={oldId:trip.id,newId:next.id,
        loop:{...pair,total:trip.calls.length,arrival:trip.calls[pair.dropoff][1]!}}
    }
  }
  return selected
}
