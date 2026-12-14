import test,{after} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,mkdtempSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {execFileSync} from 'node:child_process'
import {checkBoarding} from '../src/boarding.ts'
import {question} from '../src/holidayStudy.ts'
import {parseReport} from '../src/report.ts'
import {terminalDirection} from '../src/terminalDirection.ts'
import {directionReplay} from '../src/directionReplay.ts'
import {controlQuery,replayUnseen} from '../src/unseen.ts'

const tmp=mkdtempSync(join(tmpdir(),'new-pairs-'))
after(()=>rmSync(tmp,{recursive:true,force:true}))
const files=['3','630']
execFileSync('python',['-X','utf8','-c',[
  'from validation.unseen.predict import *','import sys','sources()',
  "for route in ['3','630']: write_report(archive(route),Path(sys.argv[1])/(route+'.json'))"
].join('\n'),tmp],{timeout:100000})
const [city,regional]=files.map(key=>parseReport(JSON.parse(readFileSync(join(tmp,key+'.json')))))
const weekend=JSON.parse(readFileSync('validation/forward/retest.json')).groups.weekend
const controls=JSON.parse(readFileSync('validation/unseen/result.json')).lines['630']
const cases=weekend.cases.filter(c=>c.reason==='partial')
const q=question(weekend,cases[0])
const direct=terminalDirection(city,q)

test('each of the nine holds gains a separate proof with both directions and both dates',()=>{
  assert.equal(cases.length,9)
  for(const c of cases){
    const query=question(weekend,c)
    const result=checkBoarding(city,query)
    const proof=terminalDirection(city,query)
    assert.equal(result.decision,'held')
    assert.equal(proof.passengerAlert,false)
    assert.equal(proof.stops,7)
    assert(proof.passed<query.at&&proof.reaches>query.at)
    assert(proof.earlier<query.at&&proof.later>query.at)
    assert.equal(directionReplay(city,weekend,c).direct.trip,proof.direct)
    assert.throws(()=>directionReplay(city,weekend,{...c,retained:true}))
    assert.equal(terminalDirection(city,{...query,at:query.at+1}),null)
    assert.deepEqual(checkBoarding(city,query),result)
  }
})

test('no proof for a broken path, altered access, continuation, simultaneous bus or uncertain later day',()=>{
  for(const change of [
    (f,d,r)=>r.calls[0][3]=false,(f,d,r)=>r.calls[0][4]=true,
    (f,d,r)=>r.stopIds[3]='740000777',(f,d,r)=>r.stopIds[3]=r.stopIds[4],
    (f,d,r)=>r.calls[3][5]=false,(f,d,r)=>r.calls[6][4]=false,
    (f,d)=>d.calls.at(-1)[4]=false,(f,d)=>d.calls[20][3]=false,
    (f,d,r)=>r.id=d.id,(f,d)=>d.stopIds[22]='740000001',
    f=>f.through=[{agency:q.agency,route:q.route}],
    f=>f.source='upload', f=>f.quality.cases.push({...q,kind:'conflict',rows:[0]}),
    f=>f.rows.push(f.rows.find(row=>row.before?.id===direct.reverse)),
    f=>{const t=f.rows.find(row=>row.after?.stopIds.includes('740031808')).after
      t.calls[t.stopIds.indexOf('740031808')][5]=false},
    f=>f.rows.push({...f.rows[0],before:null,after:f.rows.find(row=>row.before?.id===direct.direct).before}),
    f=>{for(const r of f.rows)if(r.after?.time>q.at-1800)r.after=null},
  ]){
    const file=structuredClone(city)
    const trip=id=>file.rows.find(row=>row.before?.id===id).before
    change(file,trip(direct.direct),trip(direct.reverse))
    assert.equal(terminalDirection(file,q),null,String(change))
  }
})

test('14 printed controls remain unanswered before a distinct stop evidence check',()=>{
  for(const c of controls.cases){
    const query=question(controls,c)
    const {first,control}=replayUnseen(regional,controls,c)
    assert.equal(first.decision,'missing')
    assert.equal(control.decision,'quiet')
    for(const override of [{oldDate:'2026-12-12'},{route:'3'},{from:'S Kylinge'},{agency:'Other'},{at:query.at+60}]){
      assert.equal(controlQuery(regional,{...query,...override}),null)
    }
  }
})

test('same-clock S Kylinge never substitutes for the printed stop',()=>{
  const query=question(controls,controls.cases[0])
  for(const side of ['before','after']){
    for(const alter of [
      t=>t.stopIds.splice(16,2,t.stopIds[17],t.stopIds[16]),
      t=>t.calls[17][0]='Kylinge väg 121', t=>t.calls[16][5]=false,
      t=>t.calls[16][1]+=60, t=>t.stopIds[7]='740999999',t=>t.calls[0][3]=false,
    ]){
      const f=structuredClone(regional)
      const t=f.rows.find(row=>row[side].time===query.at)[side]
      assert.equal(t.calls[16][2],t.calls[17][2])
      alter(t)
      assert.equal(controlQuery(f,query),null,String(alter))
    }
  }
})
