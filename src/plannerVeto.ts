import type {BoardingQuery} from './boarding.ts'

// Exact, directed boarding minutes listed with zero transfers in the
// 14 December planner review. Tests compare this compact index against
// resolve35/planner.json and holiday26/split.json, including repeated options.
function listed(route:string,from:string,to:string,date:string,times:string){
  const minutes=new Set(times.split(' ').map(clock=>Number(clock.slice(0,2))*60+Number(clock.slice(3))))
  return {route,from,to,date,minutes}
}

const observations=[
  listed('2','740032616','740000588','2026-12-07','21:07'),
  listed('2','740032616','740000588','2026-12-14','21:07'),
  listed('2','740010042','740011108','2026-12-16',
    '06:17 06:48 07:18 07:48 08:18 08:48 09:18 09:48 10:18 10:48 11:18 11:48 12:18 12:48 13:18 13:48 '+
    '14:18 14:48 15:18 15:48 16:18 16:48 17:18 17:48 18:18 18:50 19:20 19:50 20:20 20:50 21:50 22:50'),
  listed('2','740010042','740011108','2027-01-06',
    '07:21 08:21 09:21 10:21 11:21 12:21 13:21 14:21 15:21 16:21 17:21 18:21 19:21 20:21 21:21 22:21'),
  listed('1','740000583','740000197','2026-12-19',
    '07:19 08:19 09:19 09:49 10:19 10:49 11:19 11:49 12:19 12:49 13:19 13:49 '+
    '14:19 14:49 15:19 15:49 16:19 17:19 18:19 19:19 20:19 21:19 22:19'),
  listed('1','740000583','740000197','2026-12-26',
    '07:19 08:19 09:19 10:19 11:19 12:19 13:19 14:19 15:19 16:19 17:19 18:19 19:19 20:19 21:19 22:19'),
]

// An earlier listing cannot refute a disappearance on the target date.
// The planner shows minutes only. Never infer a precise second or a new trip.
export function plannerVeto(q:BoardingQuery,origin:string,destination:string){
  return q.agency==='Blekingetrafiken' && observations.some(r=>
    r.route===q.route && r.date===q.newDate && r.from===origin && r.to===destination &&
    r.minutes.has(Math.floor(q.at/60)))
}
