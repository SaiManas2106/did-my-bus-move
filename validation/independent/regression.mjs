import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {parseReport} from '../../src/report.ts'
import {checkBoarding} from '../../src/boarding.ts'
import {checkBoarding as legacy} from './frozen/src/boarding.ts'

const json=path=>JSON.parse(readFileSync(path+'.json','utf8'))
const reports=new Map()
const existing=new Map()
const samples=['boarding/result','extension/result','extension/reconciled','ronneby/result','ronneby/direction','sunday/result','west/result','north/result','fresh/result']
let duplicates=0
let warnings=0,retained=0,quiet=0,disputed=0
for(const study of samples){
  const report=json('validation/'+study)
  for(const g of report.cases?[report]:Object.values(report).filter(g=>g?.cases)){
    const [oldDate,newDate]=g.dates
    for(const c of g.cases){
      const [h,m]=c.before.split(':').map(Number)
      const q={agency:'Blekingetrafiken',route:c.route,from:c.from,to:c.to,at:h*3600+m*60,oldDate,newDate}
      const key=JSON.stringify(q)
      if(!reports.has(c.sample))reports.set(c.sample,parseReport(json('public/comparisons/'+c.sample)))
      const source=reports.get(c.sample)
      const answer=checkBoarding(source,q)
      const ref=legacy(source,q)
      assert.deepEqual(answer,ref,study+' '+c.id)
      if(existing.has(key)){
        assert.equal(existing.get(key),c.retained,c.id)
        duplicates++
        continue
      }
      existing.set(key,c.retained)
      if(c.retained===null)disputed++
      if(c.retained)retained++
      if(answer.decision==='warn'){
        warnings++
        assert.equal(c.retained,false,study+' '+c.id+' false or disputed warning')
      }
      if(answer.decision==='quiet'){
        quiet++
        assert.equal(c.retained,true,study+' '+c.id+' missed change')
      }
    }
  }
}
assert.deepEqual([existing.size,duplicates,warnings,quiet,retained,disputed],[505,135,227,234,243,2])
console.log('503 earlier labelled questions and two disputes unchanged. No false warnings or incorrect quiet results.')

// Compare the scored questions with actual production calls, then reverse all
// rows (including the quality references) and retry with the full GTFS names.
const result=json('validation/independent/retest')
const tested=new Set()
for(const group of Object.values(result).filter(group=>group?.cases)){
  const [oldDate,newDate]=group.dates
  const report=parseReport(json('public/comparisons/'+group.cases[0].sample))
  const reverse=structuredClone(report)
  reverse.rows.reverse()
  for(const item of reverse.quality.cases)item.rows=item.rows.map(i=>report.rows.length-1-i)
  const other=parseReport(reverse)
  for(const c of group.cases){
    const [h,m]=c.before.split(':').map(Number)
    const q={agency:'Blekingetrafiken',route:c.route,from:c.from,to:c.to,at:h*3600+m*60,oldDate,newDate}
    const key=JSON.stringify(q)
    assert.ok(!tested.has(key)&&!existing.has(key),c.id)
    tested.add(key)
    const answer=checkBoarding(report,q)
    assert.deepEqual(checkBoarding(other,q),answer,c.id+' reversed')
    for(const field of ['decision','reason','oldId','newId','originId','destinationId','mapping','anchors',
                        'sameMinute','distant','publication','loop']){
      assert.deepEqual(answer[field],c[field],c.id+' '+field)
    }
    if(answer.decision==='warn')assert.equal(c.retained,false,c.id+' false warning')
    if(answer.decision==='quiet')assert.equal(c.retained,true,c.id+' missed change')
    if(c.mapping){
      const [from,to]=c.mapping.split(' → ')
      assert.ok(from && to,c.id)
      assert.deepEqual(checkBoarding(other,{...q,from,to}),{...answer,mapping:null},c.id+' archive names')
    }
  }
}
assert.equal(tested.size,274)
console.log('274 retest decisions and supporting evidence reproduced in both row orders and with archive names.')
