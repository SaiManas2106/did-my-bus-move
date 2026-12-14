import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {comparison,readUnseen,replayUnseen} from '../../src/unseen.ts'
import {readForwardReport} from '../../src/reviewedSchedule.ts'
import {directionReplay} from '../../src/directionReplay.ts'
import {question} from '../../src/holidayStudy.ts'
import {resolveForward} from '../../src/forwardStops.ts'
import {checkBoarding} from '../../src/boarding.ts'

const raw=p=>readFileSync(new URL(p,import.meta.url))
const json=p=>JSON.parse(raw(p))
const body=bytes=>new Response(bytes,{headers:{'content-type':'application/json'}})
const first=json('result.json')
let primary=0,controls=0
for(const [route,group] of Object.entries(first.lines)){
  const bytes=raw('../../public/'+comparison(route))
  const file=await readUnseen(body(bytes),route)
  for(const other of Object.keys(first.lines))if(other!==route)await assert.rejects(readUnseen(body(bytes),other))
  const changed=JSON.parse(bytes)
  changed.rows.pop()
  await assert.rejects(readUnseen(body(JSON.stringify(changed)),route))
  for(const c of group.cases){
    const checked=replayUnseen(file,group,c)
    assert.equal(checked.diagnostic,null)
    if(route==='630'){
      assert.equal(checked.first.decision,'missing')
      assert.equal(checked.control.decision,'quiet')
      controls++
    }else{
      assert.equal(checked.first.decision,c.retained?'quiet':'warn')
      primary++
    }
  }
}
assert.deepEqual([primary,controls],[280,14])

const old=json('../forward/retest.json')
let changed=0,retained=0,proofs=0
for(const [key,group] of Object.entries(old.groups)){
  const file=await readForwardReport(body(raw('../../public/comparisons/forward'+key+'.json')),key)
  for(const c of group.cases){
    const q=question(group,c)
    const result=checkBoarding(file,resolveForward(file,q)??q)
    const proof=directionReplay(file,group,c)
    if(proof){
      assert.equal(result.decision,'held')
      assert.equal(c.retained,false)
      proofs++
    }else assert.equal(result.decision,c.retained?'quiet':'warn')
    if(c.retained)retained++
    else changed++
  }
}
assert.deepEqual([changed,retained,proofs],[340,127,9])
console.log('Verified 280 new pairs of results, 14 separate controls, and a 467-case direction retest with nine new proofs.')
