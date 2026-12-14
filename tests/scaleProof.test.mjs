import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {parseReport} from '../src/report.ts'
import {checkBoarding} from '../src/boarding.ts'
import {proveMinute} from '../src/scaleProof.ts'

// Rebuild from the complete verified fixture inventories. Only the test
// compares proofs to the publication readings, after the schedule scan.
const files=JSON.parse(execFileSync('python',['-X','utf8','-c',[
  'from validation.scale.predict import *',
  'groups=grids()',
  "paths=[HERE/'fixtures'/f'blekinge-{s}.zip' for s in FILES]",
  'print(compact({i:archive(groups[i],paths)[0] for i in [0,11,12,13]}))',
].join('\n')],{maxBuffer:8_000_000,timeout:120_000}))
const {groups}=JSON.parse(readFileSync('validation/scale/result.json'))
const questions=[]
for(const [i,data] of Object.entries(files)){
  const file=parseReport(data)
  const {route,dates:[oldDate,newDate],cases}=groups[i]
  for(const c of cases){
    if(c.reason!=='uncertain' && c.reason!=='partial')continue
    const [h,m]=c.time.split(':').map(Number)
    const q={agency:'Blekingetrafiken',route,oldDate,newDate,from:c.from,to:c.to,at:h*3600+m*60}
    const result=checkBoarding(file,q)
    questions.push({file,q,result,c})
  }
}

test('the 161 first holds stay held while a separate minute proof agrees with the dated readings',()=>{
  const counts={same:0,changed:0}
  const reversed=new Map()
  for(const {file,q,result,c} of questions){
    assert.equal(result.decision,'held')
    assert.equal(result.reason,c.reason)
    if(!reversed.has(file)){
      const flip=structuredClone(file)
      flip.rows.reverse()
      for(const qc of flip.quality.cases)qc.rows=qc.rows.map(i=>flip.rows.length-i-1)
      reversed.set(file,parseReport(flip))
    }
    const proof=proveMinute(file,q,result)
    assert.equal(typeof c.retained,'boolean')
    assert.equal(proof,c.retained?'same':'changed',c.id)
    assert.equal(proveMinute(reversed.get(file),q,result),proof,c.id)
    assert.deepEqual(checkBoarding(file,q),result)
    counts[proof]++
  }
  assert.deepEqual(counts,{same:11,changed:150})
})

const sample=id=>questions.find(({c})=>c.id===id)
function mutated(id,changes){
  const {file,q,result}=sample(id)
  for(const change of changes){
    const data=structuredClone(file)
    change(data,result,q)
    assert.equal(proveMinute(data,q,result),null,String(change))
  }
}

test('the retest rejects changed scope, partial reports and other kinds of hold',()=>{
  const {file,q,result}=sample('S1763')
  for(const bad of [{from:'Other'},{route:'1'},{agency:'Other'},{at:q.at+1},
    {oldDate:'2026-12-19'},{newDate:'2026-12-26'}])
    assert.equal(proveMinute(file,{...q,...bad},result),null)
  for(const bad of [{decision:'warn'},{decision:'quiet'},{reason:'coverage'},{reason:'split'},
    {originId:null},{destinationId:result.originId},{sameMinute:1},{oldId:'unknown'}])
    assert.equal(proveMinute(file,q,{...result,...bad}),null)
  mutated('S1763',[
    f=>f.rows.pop(), f=>f.rows.reverse().pop(), f=>f.board='Ronneby',
    f=>f.quality.cases.push({kind:'notice'}),f=>f.quality.cases.push({kind:'coverage'}),
    f=>f.through=[{}], f=>f.source='local', f=>f.hashes.reverse(),
    f=>f.quality.versions.reverse(), f=>f.rows.find(r=>r.reason==='uncertain_match').alternatives=[],
    f=>f.rows.find(r=>r.before).before.agency='Other',
  ])
})

test('one disagreeing duplicate or a different full path prevents confirmation',()=>{
  for(const side of ['before','after']){
    const trip=f=>f.rows.find(row=>row[side] && row.reason==='duplicate')[side]
    mutated('S2206',[
      f=>trip(f).calls[8][5]=false, f=>trip(f).calls[8][2]+=60,
      f=>trip(f).calls[10][4]=false, f=>trip(f).stopIds[10]='other',
      f=>trip(f).calls[28][0]='Other', f=>trip(f).stopIds[28]='other',
      f=>trip(f).id=f.rows.find(row=>row[side])[side].id,
    ])
  }
})

test('an uncertain reverse, a short turn or a possible continuation blocks a disappearance',()=>{
  const reverse=f=>f.rows.find(r=>r.after?.id==='107001000358000001').after
  mutated('S0359',[
    f=>reverse(f).calls[22][2]+=1, f=>reverse(f).calls[22][3]=false,
    f=>reverse(f).calls[17][5]=false, f=>reverse(f).calls[17][1]=null,
    f=>reverse(f).stopIds[20]=reverse(f).stopIds[21],
    f=>{reverse(f).calls[17][0]='Other';reverse(f).stopIds[17]='other'},
    f=>{
      const t=reverse(f)
      const next=f.rows.find(r=>r.after?.time===t.arrival)
      if(next)t.stopIds[t.stopIds.length-1]=next.after.stopIds[0]
      else {
        const other=f.rows.find(r=>r.after?.stopIds[0]===t.stopIds.at(-1) && r.after.time>t.arrival).after
        t.arrival=t.calls.at(-1)[1]=t.calls.at(-1)[2]=other.time
      }
    },
  ])
})

test('an additional direct boarding at the original minute vetoes a changed proof',()=>{
  mutated('S1763',[
    (f,r,q)=>{
      const t=f.rows.find(row=>row.after?.time===19500).after
      const delta=q.at-t.calls[t.stopIds.indexOf(r.originId)][2]
      for(const call of t.calls){
        call[1]+=delta
        call[2]+=delta
      }
      t.time+=delta
      t.arrival+=delta
    },
  ])
})
