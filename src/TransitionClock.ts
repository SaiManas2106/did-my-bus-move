import type { Assessment, AssessmentRow } from './TransitionAssessment.ts'

type WindowState = 'upcoming'|'open'|'closed'

function state(window:WindowState, row:AssessmentRow, partial:boolean) {
  if(row.verdict==='mixed') return 'mixed'
  if(partial) return 'partialHistory'
  if(window==='upcoming') return 'pending'
  if(window==='open'){
    if(!row.checks.length) return 'waiting'
    return row.verdict==='timely'?'provisional':row.verdict
  }
  if(row.verdict!=='late'&&!row.checks.some(c=>c.secondsToDeparture>0)) return 'missed'
  return row.verdict
}

function slot(window:WindowState, now:number, start:number, cutoff:number, due:number|null){
  if(window==='closed') return 'closed'
  if(due===null) return 'unknown'
  if(due<now) return 'overdue'
  if(due<start) return 'beforeWindow'
  return due<cutoff?'inWindow':'tooLate'
}

// Derive the clock view from already verified readings. Keep the historical
// exports stable. The server's next slot is scheduling metadata, never a check.
export function clockReview(assessment:Assessment, firstCheck:string|null, now:number,
  interval:number|null, nextCheck:string|null){
  const at=Math.floor(now/1000)*1000
  if(!Number.isFinite(at)||(assessment.lastCheck&&Date.parse(assessment.lastCheck)>at)) return null
  const due=nextCheck?Date.parse(nextCheck):null
  return assessment.rows.map(row=>{
    const {date,route,departure,arrival,verdict}=row
    const start=Date.parse(date+'T00:00:00+01:00')
    const cutoff=Date.parse(date+'T'+departure+':00+01:00')
    const window:WindowState=at<start?'upcoming':at<cutoff?'open':'closed'
    const partialHistory=assessment.historyPruned&&(!firstCheck||Date.parse(firstCheck)>=start)
    const before=row.checks.filter(c=>c.secondsToDeparture>0)
    const later=row.checks.slice(before.length)
    return {
      date,route,departure,arrival,verdict,window,state:state(window,row,partialHistory),
      partialHistory,beforeAttempts:before.length,laterAttempts:later.length,
      lastBefore:before.at(-1)??null,lastLater:later.at(-1)??null,
      intervalRisk:interval!==null&&interval*60000>=cutoff-start,
      nextSlot:slot(window,at,start,cutoff,due),
    } as const
  })
}
