// Compare the production answer and every supporting field with the published
// retest, then independently restore each warned minute in the later schedule.
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { parseReport } from '../../src/report.ts'
import { checkBoarding } from '../../src/boarding.ts'
import { clock } from '../../src/reviews.ts'
import { calendarIssue, calendarOptions } from '../../src/serviceCalendar.ts'

const json=path=>JSON.parse(readFileSync(new URL(path+'.json',import.meta.url),'utf8'))
const original=json('first'), revised=json('retest')
const ids=new Set()
let restored=0, matched=0, mapped=0, held=0, missing=0, direction=0, holiday=0

function restore(report,question,answer,delta=0) {
  const ref=report.rows.find(row=>row.before?.id===answer.oldId)
  assert.ok(ref)
  const after=structuredClone(ref.before)
  after.id='restored-'+after.id
  for(const call of after.calls){
    for(const i of [1,2]) if(call[i]!==null) call[i]+=delta
  }
  after.time+=delta
  after.arrival+=delta
  const {oldDate,newDate,route}=ref
  const added={oldDate,newDate,route,kind:'added',reason:'unpaired',alternatives:[],before:null,after}
  const counts={...report.counts,added:(report.counts.added??0)+1}
  // Keep the original quality references stable and validate the altered file.
  const changed=parseReport({...report,counts,rows:[...report.rows,added]})
  return checkBoarding(changed,question)
}

for(const [group,first] of Object.entries(original)){
  const {cases,dates:[oldDate,newDate]}=revised[group]
  const report=parseReport(json('../../public/comparisons/'+cases[0].sample))
  const copy=structuredClone(report)
  copy.rows.reverse()
  for(const item of copy.quality.cases)item.rows=item.rows.map(i=>copy.rows.length-1-i)
  const reverse=parseReport(copy)
  assert.equal(first.length,cases.length)
  for(const [index,c] of cases.entries()){
    const {id,route,from,to,before,retained}=c
    assert.ok(!ids.has(id))
    ids.add(id)
    const [hour,min]=before.split(':').map(Number)
    const q={agency:'Blekingetrafiken',route,oldDate,newDate,from,to,at:hour*3600+min*60}
    const answer=checkBoarding(report,q)
    assert.deepEqual(checkBoarding(reverse,q),answer,id+' reversed')
    assert.deepEqual(calendarOptions(q,answer),answer,id+' calendar options')
    assert.equal(calendarIssue(q,answer),null,id+' calendar')
    if(['warn','quiet'].includes(first[index].decision)) assert.deepEqual(answer,first[index],id+' regression')
    for(const field of ['decision','reason','mapping','originId','destinationId','oldId','newId',
      'anchors','sameMinute','distant','competingDirection','throughReview','monday','split','through']){
      assert.deepEqual(answer[field],c[field],id+' '+field)
    }
    for(const field of ['earlier','later']) assert.equal(answer[field]===null?null:clock(answer[field]),c[field],id)
    if(answer.mapping){
      const [from,to]=answer.mapping.split(' → ')
      assert.ok(from && to)
      assert.deepEqual(checkBoarding(reverse,{...q,from,to}),{...answer,mapping:null},id+' archive stops')
      mapped++
    }
    if(answer.decision==='quiet'){
      assert.equal(retained,true,id+' missed change')
      matched++
    }else if(answer.decision==='warn'){
      assert.equal(retained,false,id+' false warning')
      assert.equal(answer.anchors,1)
      if(answer.distant)holiday++
      if(answer.competingDirection)direction++
      const exact=restore(report,q,answer)
      assert.notEqual(exact.decision,'warn',id+' restored departure')
      assert.equal(exact.decision,'quiet',id+' exact restoration should retain the minute')
      const shifted=restore(report,q,answer,1)
      assert.equal(shifted.decision,'held',id+' same printed minute needs review')
      restored++
    }else if(answer.decision==='held'){
      assert.ok(answer.throughReview && !answer.through,id)
      held++
    }else{
      assert.ok(answer.monday && !answer.oldId,id)
      missing++
    }
  }
}
assert.deepEqual([ids.size,restored,matched,mapped,held,missing,direction,holiday],[388,242,111,47,32,3,1,10])
console.log(ids.size,'retest answers reproduced in both orders.',restored,'warnings removed after exact restoration and held after a one-second shift.')
