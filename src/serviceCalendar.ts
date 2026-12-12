import type { BoardingQuery } from './boarding.ts'

// An independently documented exception, scoped to the printed boarding,
// verified stop IDs, direction, service date and operator. See CALENDAR.md.
export function schoolConflict(q:BoardingQuery, ids:{originId:string|null,destinationId:string|null}) {
  return q.agency==='Blekingetrafiken' && q.route==='250' && q.at===7*3600+24*60 &&
    ids.originId==='740000368' && ids.destinationId==='740000069' &&
    (q.oldDate==='2026-11-27' || q.newDate==='2026-11-27')
}
