import type {BoardingQuery} from './boarding.ts'
import {normalize} from './stopIdentity.ts'

// Physical or named endpoints can disqualify advice. They never confirm a
// journey. Apply on either side, including same-day rechecks of saved trips.
// Evidence and dates: validation/holiday26/ASSISTED.md and AIRPORT.md.
const airport = new Set(['740032204','fanjunkarevägen','ronneby fanjunkarevägen','fanjunkarevägen kallinge'])
const coordinated = new Set([
  '740000488','740023393','740014612','740000141','jämshög bygatan','näsum genvägen',
  'bromölla axeltorp','bromölla station',
])

export function holidayConstraint(q:BoardingQuery, origin:string, destination:string){
  const dates=[q.oldDate,q.newDate]
  const touches=(affected:Set<string>)=>[origin,destination,normalize(q.from),normalize(q.to)]
    .some(k=>affected.has(k))
  if(q.agency==='Blekingetrafiken' && q.route==='1' &&
    dates.some(day=>day==='2026-12-12'||day==='2026-12-26') && touches(airport))
    return 'estimatedStop' as const
  if(q.agency==='Skånetrafiken' && q.route==='561' &&
    dates.some(day=>day==='2026-12-18'||day==='2026-12-25') && touches(coordinated))
    return 'driverAgreement' as const
  return null
}
