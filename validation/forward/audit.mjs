import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {readForwardReport} from '../../src/reviewedSchedule.ts'
import {verifyForward} from '../../src/forwardReplay.ts'

const raw=p=>readFileSync(new URL(p,import.meta.url))
const json=p=>JSON.parse(raw(p))
const first=json('result.json'),next=json('retest.json')
let total=0,mapped=0,held=0
for(const [key,period] of Object.entries(first.groups)){
  const payload=raw('../../public/comparisons/forward'+key+'.json')
  const response=(body=payload)=>new Response(body,{headers:{'content-type':'application/json'}})
  const file=await readForwardReport(response(),key)
  const altered=JSON.parse(payload)
  altered.rows.pop()
  await assert.rejects(readForwardReport(response(JSON.stringify(altered)+'\n'),key))
  for(const other of Object.keys(first.groups))if(other!==key)await assert.rejects(readForwardReport(response(),other))
  assert.equal(next.groups[key].cases.length,period.cases.length)
  for(const [i,c] of period.cases.entries()){
    const r=next.groups[key].cases[i]
    const {original,current}=verifyForward(file,period,c,r)
    if(r.mappedFrom){
      assert.equal(original.reason,'unknown_stop')
      assert.throws(()=>verifyForward(file,period,c,{...r,mappedFrom:'Unverified'}))
      mapped++
    }else assert.deepEqual(original,current,c.id)
    if(current.decision==='held')held++
    assert.throws(()=>verifyForward(file,period,c,{...r,id:'X001'}))
    total++
  }
}
assert.deepEqual([total,mapped,held],[467,173,9])
console.log('Verified 467 pairs of original and retested results with the browser reader, including 173 remapped stops and nine holds.')
