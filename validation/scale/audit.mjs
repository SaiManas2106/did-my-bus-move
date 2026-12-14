import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {followUp,readScale,scalePath,scaleQuestion} from '../../src/scaleStudy.ts'

const raw=p=>readFileSync(new URL(p,import.meta.url))
const json=p=>JSON.parse(raw(p))
const first=json('result.json'), predictions=json('predictions.json')
const all=[]
const reverse=report=>{
  const r=structuredClone(report)
  r.rows.reverse()
  for(const c of r.quality.cases)c.rows=c.rows.map(i=>r.rows.length-1-i)
  return r
}
for(const [i,g] of first.groups.entries()){
  const unavailable=[7,8,9].includes(i)
  let report,flipped
  if(!unavailable){
    report=await readScale(new Response(raw('../../public/'+scalePath(i)),{headers:{'content-type':'application/json'}}),i)
    flipped=reverse(report)
  }
  for(const [j,c] of g.cases.entries()){
    if(unavailable){
      assert.equal(c.decision,'missing')
      assert.equal(c.reason,i===9?'outsideAgency':'emptyDay')
      all.push({id:c.id,answer:'held',method:'first',reason:c.reason,translated:false})
      continue
    }
    const query=scaleQuestion(g,c)
    const result=followUp(report,query)
    assert.deepEqual(result,followUp(flipped,query),c.id+' depends on order')
    const {original,answer,method,reason,translated}=result
    assert.deepEqual(original,predictions[i][j],c.id)
    assert.equal(original.decision,c.decision)
    assert.equal(original.reason,c.reason)
    all.push({id:c.id,answer,method,reason,translated})
  }
}
function score(items){
  let detected=0,confirmed=0,falseWarnings=0,falseConfirmations=0,unknown=0,held=0
  for(const [c,r] of items){
    if(r.answer==='held')held++
    else if(c.retained===null)unknown++
    else if(r.answer==='changed')c.retained?falseWarnings++:detected++
    else if(r.answer==='same')c.retained?confirmed++:falseConfirmations++
    else throw Error('Invalid retest answer')
  }
  const answered=items.length-held-unknown
  return {questions:items.length,answered,detected,confirmed,held,unknown,falseWarnings,falseConfirmations,
    coverage:Math.round(10000*answered/items.length)/100}
}
const pairs=first.groups.flatMap(g=>g.cases).map((c,i)=>[c,all[i]])
assert.equal(all.length,2424)
const scores=score(pairs)
const methods=Object.fromEntries(['first','name','proof','veto'].map(name=>
  [name,score(pairs.filter(([,a])=>a.method===name))]))
const result={format:'scale-retest/1',passengerAlerts:false,scores,methods,
  changes:all.filter(r=>r.method!=='first')}
console.log(scores,methods)
if(process.argv.includes('--record')){
  writeFileSync(new URL('retest.json',import.meta.url),JSON.stringify(result)+'\n',{flag:'wx'})
}else assert.deepEqual(result,json('retest.json'))
for(const [c,a] of pairs){
  assert.equal(c.id,a.id)
  if(c.retained===null)assert.equal(a.method,'veto',c.id)
  if(['confirmed','detected'].includes(c.outcome))assert.equal(a.answer,c.retained?'same':'changed',c.id)
}
assert.equal(scores.falseWarnings+scores.falseConfirmations+scores.unknown,0)
