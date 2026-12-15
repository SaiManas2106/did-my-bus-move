import type { Assessment, AssessmentRow } from './TransitionAssessment.ts'
import type { Check } from './monitor.ts'
import type { Language } from './schedule.ts'

// The watcher's retry rule is independent of the pilot interval. These are
// completion timestamps, never proof that the next check started on time.
export function retryNotes(events:Pick<Check,'checked'|'status'|'issue'>[],
  row:{date:string,departure:string},lang:Language,stamp:(at:string)=>string){
  const start=Date.parse(row.date+'T00:00:00+01:00')
  const cutoff=Date.parse(row.date+'T'+row.departure+':00+01:00')
  const notes:string[]=[]
  const en=lang==='en'
  for(let i=events.length-1;i>=0;i--){
    const e=events[i],at=Date.parse(e.checked)
    if(e.status!=='failed'||!(at>=start&&at<cutoff))continue
    const due=at+30*60_000
    const next=events[i-1]
    const label=e.issue==='source'?(en?'Source unavailable':'Källan var inte tillgänglig')
      :(en?'Check failed':'Kontrollen misslyckades')
    const when=due<cutoff?(en?'before departure':'före avgång'):(en?'at or after departure':'vid eller efter avgång')
    const recorded=next?stamp(next.checked):(en?'none recorded':'ingen registrerad')
    notes.push([label+' '+stamp(e.checked),
      (en?'Retry due ':'Planerat nytt försök ')+stamp(new Date(due).toISOString())+' ('+when+')',
      (en?'Next recorded completion ':'Nästa avslutade kontroll ')+recorded].join(' · '))
  }
  if(notes.length)notes.push(en?'A planned retry gives no evidence of when the next check started or why there was a gap.':
    'Ett planerat försök visar inte när nästa kontroll startade eller varför det blev ett uppehåll.')
  return notes
}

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
