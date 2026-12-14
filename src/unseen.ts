import type {ScheduleReport} from './report.ts'
import {checkBoarding,type BoardingQuery} from './boarding.ts'
import {question,reproduce,type HolidayGroup,type HolidayQuestion} from './holidayStudy.ts'
import {calendarIssue} from './serviceCalendar.ts'
import {terminalDirection} from './terminalDirection.ts'
export {readUnseen,comparison} from './reviewedSchedule.ts'

const path=('740011176 740032789 740032788 740032787 740032786 740032785 740032880 740032882 '+
  '740000488 740032779 740032780 740011290 740032781 740010468 740010130 740032688 740010864 740032687').split(' ')
const names=['Olofström Resecentrum','Kylinge väg 121','S Kylinge']
const printed=['Olofströms resecentrum','Kylinge']

// A follow-up on the 14 controls only. This never runs on rider uploads.
// The two Kylinge calls can have equal clocks. Verify both, in sequence,
// on every trip, including the night extension beyond the bus station.
export function controlQuery(file:ScheduleReport,q:BoardingQuery){
  const origin=printed.indexOf(q.from)
  if(q.agency!=='Blekingetrafiken'||q.route!=='630'||q.oldDate!=='2026-12-19'||q.newDate!=='2027-01-02'||
    file.source!=='archive'||file.board!==null||file.pairs.length!==1||file.through?.length||
    file.quality?.versions.join('/')!=='2026-12-03/2026-12-10'||file.rows.length!==17||
    file.hashes.join('/')!=='9574b61e7d2af48317cf9e7abf838dfcff99d51780e8f9804c2eb396c35f95ce/7b9b7d1365d183da6b66b9c8ea7c0138a78b061e6a6fa50a515fee1ef75513c6'||
    origin<0||q.to!==printed[1-origin]||q.at<18000||q.at>=82800||!Number.isInteger(q.at)||q.at%60!==0)return null
  for(const s of ['before','after'] as const){
    const unique=new Set<string>()
    let found=0
    for(const row of file.rows){
      const t=row[s],ids=t?.stopIds
      if(row.route!==q.route||row.oldDate!==q.oldDate||row.newDate!==q.newDate||
        !t||!ids||t.agency!==q.agency||unique.has(t.id)||ids.length!==t.calls.length||
        new Set(ids).size!==ids.length)return null
      unique.add(t.id)
      const i=ids.indexOf(path[0]),j=ids.indexOf(path[16]),step=i<j?1:-1
      if(i<0||j<0||path.some((p,k)=>ids[i+k*step]!==p))return null
      for(const [key,pos] of [i,j,j+step].entries()){
        if(t.calls[pos][0]!==names[key]||t.calls.some((c,k)=>k!==pos&&c[0]===names[key]))return null
      }
      const [a,b]=origin?[j,i]:[i,j]
      if(a>b||t.calls[a][2]!==q.at)continue
      if(!t.calls[a][3]||!t.calls[b][4]||!t.calls[a][5]||!t.calls[b][5]||t.calls[b][1]!==q.at+960)return null
      found++
    }
    if(found!==1)return null
  }
  return {...q,from:names[origin],to:names[1-origin]}
}

export function replayUnseen(file:ScheduleReport,group:HolidayGroup,c:HolidayQuestion){
  const first=reproduce(file,group,c)
  const q=question(group,c)
  const diagnostic=terminalDirection(file,q)
  if(c.route!=='630')return {first,diagnostic,control:null}
  const mapped=controlQuery(file,q)
  if(!mapped||first.decision!=='missing'||first.reason!=='unknown_stop')throw Error('Control scope changed')
  const control=checkBoarding(file,mapped)
  if(control.decision!=='quiet'||!c.retained||calendarIssue(mapped,control)||
    control.originId!==path[mapped.from===names[0]?0:16]||control.destinationId!==path[mapped.from===names[0]?16:0])
    throw Error('Unconfirmed control')
  return {first,diagnostic,control}
}
