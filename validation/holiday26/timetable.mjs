// Compare archived schedules first. Check scores and review notes only after
// collecting the answers. These questions have been seen before.
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {checkBoarding} from '../../src/boarding.ts'
import {question} from '../../src/holidayStudy.ts'
import {openSchedule} from '../../src/reviewedSchedule.ts'

const raw=p=>readFileSync(new URL(p,import.meta.url))
const json=p=>JSON.parse(raw(p))
const study=json('result.json')
const weekly=Object.entries(study.groups)
const cases=[]
for(const [key,period] of weekly){
  const bytes=raw('../../public/comparisons/holiday'+key+'.json')
  const {file,compare}=await openSchedule(new Response(bytes,{headers:{'content-type':'application/json'}}),key)
  for(const c of period.cases){
    const q=question(period,c)
    const result=checkBoarding(file,q)
    const extra=compare(q)
    const initial=result.decision==='quiet'?'same':result.decision==='warn'?'changed':null
    if(initial&&extra)throw Error('Two checks for one departure')
    const status=initial??extra?.status??'unresolved'
    cases.push({id:c.id,corridor:key,status,evidence:extra?.evidence??result.reason,
      originId:extra?.originId??result.originId,destinationId:extra?.destinationId??result.destinationId,
      oldTrip:extra?.old.trip??result.oldId,match:extra?.match?.trip??result.newId,
      ...(extra?.old.continuation?{continuation:extra.old.continuation}:{}),
      ...(extra?.match?.continuation?{matchingContinuation:extra.match.continuation}:{})})
  }
}
const reference=new Map(weekly.flatMap(([,period])=>period.cases.map(c=>[c.id,c])))
const seen=new Set()
function scores(rows){
  const counts={questions:rows.length,answered:0,correctChanged:0,correctSame:0,falseWarnings:0,falseConfirmations:0,disputed:0,unresolved:0}
  for(const r of rows){
    const {retained}=reference.get(r.id)
    if(r.status==='changed')counts[retained?'falseWarnings':'correctChanged']++
    else if(r.status==='same')counts[retained?'correctSame':'falseConfirmations']++
    else counts[r.status]++
  }
  counts.answered=rows.length-counts.disputed-counts.unresolved
  return counts
}
for(const row of cases){
  assert.ok(reference.has(row.id)&&!seen.has(row.id))
  seen.add(row.id)
  assert.ok(row.oldTrip&&row.originId&&row.destinationId,row.id)
}
assert.equal(seen.size,430)
const result={format:'reviewed-schedule-retest/1',scope:'archived minutes only',passengerAlertsEnabled:false,
  scores:scores(cases),byCorridor:Object.fromEntries(weekly.map(([g])=>[g,scores(cases.filter(c=>c.corridor===g))])),cases}
console.log('Scheduled minutes on previously reviewed journeys',result.scores)
assert.equal(result.scores.falseWarnings,0)
assert.equal(result.scores.falseConfirmations,0)
const url=new URL('timetable.json',import.meta.url)
if(process.argv[2]==='--record')writeFileSync(url,JSON.stringify(result,null,2)+'\n',{flag:'wx'})
else assert.deepEqual(result,json('timetable.json'))
