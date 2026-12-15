import {execFileSync} from 'node:child_process'
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {checkBoarding} from '../src/boarding.ts'
import {scaleQuestion} from '../src/scaleStudy.ts'
import {checkedAdvice} from '../src/sourceAgreement.ts'
import {parseReport} from '../src/report.ts'
import {direction} from '../validation/departures/direction.mjs'
import {remap} from '../validation/departures/locations.mjs'
import {translatedStop} from '../validation/departures/transfer.mjs'
import result from '../validation/departures/result.json' with {type:'json'}

const input=JSON.parse(execFileSync('python',['-X','utf8','-c',`
from validation.departures.predict import *
verify(HERE / 'fixtures', FILES)
paths=[HERE/'fixtures'/f'blekinge-{s}.zip' for s in FILES]
print(compact([archive(paths,'1',DATES[0])[0],archive(paths,'5',DATES[1])[0],archive(paths,'4',DATES[1])[0],archive(paths,'2',DATES[0])[0]]))
`],{maxBuffer:24*1024*1024,encoding:'utf8'}))
const [one,five,four,two]=input.map(v=>parseReport(v))
const sample=(group,id)=>scaleQuestion(group,group.cases.find(c=>c.id===id))

test('the first line 5 warning remains observable but it cannot reach advice',()=>{
  const q=sample(result.groups[3],'D1921')
  const original=checkBoarding(five,q)
  assert.equal(original.decision,'warn')
  const current=checkedAdvice(q,original)
  assert.equal(current.dispute.id,'D1921')
  assert.equal(current.decision,'held')
  assert.equal(current.earlier,null)
  assert.equal(current.later,null)
  assert.equal(current.oldId,null)
  for(const id of ['D1629','D1721','D1829','D1921']){
    const printed=sample(result.groups[3],id)
    const held=checkedAdvice(printed,checkBoarding(five,printed))
    assert.equal(held.decision,'held')
    assert.equal(held.dispute?.kind,'evening',id)
  }
})

test('imported operator, line and ID formatting cannot revive the disputed warning',()=>{
  const q=sample(result.groups[3],'D1921')
  for(const [agency,route,from,to] of [
    ['Blekingetrafiken ','5'],['blekingetrafiken','5'],[q.agency,'05'],[q.agency,'5 '],
    [q.agency,'5','740023372 '],[q.agency,'5',null,' 740032192'],
    [q.agency,'5','platform-origin','platform-destination'],
    [' BLEKINGETRAFIKEN','005 ',' 740023372','740032192 '],
  ]){
    const data=JSON.parse(JSON.stringify(input[1],(key,v)=>{
      if(key==='agency'&&v===q.agency)return agency
      if(key==='route'&&v===q.route)return route
      if(v==='740023372'&&from)return from
      if(v==='740032192'&&to)return to
      return v
    }))
    const query={...q,agency,route}
    const raw=checkBoarding(parseReport(data),query)
    assert.equal(raw.decision,'warn')
    const held=checkedAdvice(query,raw)
    assert.equal(held.decision,'held')
    assert.equal(held.dispute.id,'D1921')
    assert.equal(held.originId,raw.originId)
    assert.equal(held.destinationId,raw.destinationId)
  }
  const raw=checkBoarding(five,q)
  for(const [query,data] of [
    [{...q,route:'05A'},raw],[{...q,agency:'Other'},raw],
    [{...q,from:'Different origin'},{...raw,originId:'740023373'}],
    [{...q,to:'Different destination'},{...raw,destinationId:'740000001'}],
  ])assert.equal(checkedAdvice(query,data).dispute,undefined)
})

test('all three selectable earlier Sturkövägen minutes are withheld against the actual import',()=>{
  for(const [id,decision] of [['D0962','warn'],['D0966','quiet'],['D0968','warn']]){
    const printed=sample(result.groups[1],id)
    const q={...printed,from:'Sturkövägen vägskäl E22',at:printed.at-60}
    const raw=checkBoarding(two,q)
    assert.equal(raw.decision,decision)
    const held=checkedAdvice(q,raw)
    assert.equal(held.decision,'held')
    assert.equal(held.dispute.id,id)
    assert.equal(held.earlier,null)
    assert.equal(held.later,null)
  }
})

test('a disputed duplicate prevents promotion even if a different minute was originally queried',()=>{
  const q=remap(four,sample(result.groups[2],'D1381'))
  const raw=checkBoarding(four,q)
  assert.equal(raw.reason,'uncertain')
  const reviewed=direction(four,q,raw)
  const changed=structuredClone(four)
  const duplicate=changed.rows.find(r=>r.reason==='duplicate').before
  const i=duplicate.stopIds.indexOf('740031859')
  assert.ok(i>0)
  duplicate.calls[i][1]-=60
  duplicate.calls[i][2]-=60
  assert.equal(direction(changed,q,raw),null)
  assert.equal(direction({...four,rows:four.rows.slice(1)},q,raw),null)
  assert.equal(reviewed,'changed')
})

test('translated names require every occurrence and a known neighbouring pair',()=>{
  const q=sample(result.groups[0],'D0337')
  assert.equal(translatedStop(one,q).to,'Karlskrona Amiralen')
  const changed=structuredClone(one)
  const t=changed.rows.find(r=>r.after?.stopIds.includes('740031800')).after
  const i=t.stopIds.indexOf('740031800')
  t.stopIds[i-1]='740000000'
  assert.equal(translatedStop(changed,q),null)
  assert.equal(translatedStop({...one,source:'import'},q),null)
  assert.equal(translatedStop(one,{...q,agency:'Other'}),null)
  assert.equal(translatedStop({...one,hashes:one.hashes.slice().reverse()},q),null)
})

test('an opposite departure requires a complete line, exact calls and no possible split',()=>{
  const q=translatedStop(one,sample(result.groups[0],'D0337'))
  const raw=checkBoarding(one,q)
  assert.equal(raw.reason,'partial')
  assert.equal(direction(one,q,raw),'changed')
  assert.equal(direction(one,q,{...raw,split:{}}),null)
  assert.equal(direction({...one,rows:one.rows.slice(1)},q,raw),null)
  const changed=structuredClone(one)
  const trip=changed.rows.map(r=>r.after).find(t=>t?.calls.some(([n,,at])=>n===q.from&&at===q.at))
  trip.calls[trip.stopIds.indexOf(raw.originId)][5]=false
  assert.equal(direction(changed,q,raw),null)
})
