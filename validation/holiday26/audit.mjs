// Rescore every boarding after reordering the full archive, including
// source metadata, then test exact restoration on each original warning.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {checkBoarding} from '../../src/boarding.ts'
import {parseReport} from '../../src/report.ts'
import {question,readHolidayReport,reproduce} from '../../src/holidayStudy.ts'

const raw=path=>readFileSync(new URL(path,import.meta.url))
const json=path=>JSON.parse(raw(path))
const original=json('first.json'), study=json('result.json')
const hashes=json('../readiness/public.sha256.json')
const diagnostic=json('assisted.json').cases
const protectedIds=new Set()
let restored=0, controls=0, replayed=0
for(const [group,period] of Object.entries(study.groups)){
  const name='comparisons/holiday'+group+'.json'
  const bytes=raw('../../public/'+name)
  const headers={'content-type':'application/json'}
  const file=await readHolidayReport(new Response(bytes,{headers}),hashes[name])
  await assert.rejects(readHolidayReport(new Response(bytes,{headers}), '0'.repeat(64)))
  const singleLine=bytes.toString('utf8').replace(/\r?\n$/,'')
  for(const ending of ['\n','\r\n']){
    const report=await readHolidayReport(new Response(singleLine+ending,{headers}),hashes[name])
    assert.deepEqual(report.hashes,file.hashes)
  }
  for(const ending of ['','\n\n','\r\n\r\n',' \n']){
    await assert.rejects(readHolidayReport(new Response(singleLine+ending,{headers}),hashes[name]))
  }
  assert.deepEqual(file.hashes,Object.values(study.archiveSha256))
  assert.equal(file.quality.versions.join('/'),'2026-12-03/2026-12-10')
  const flipped=structuredClone(file)
  flipped.rows.reverse()
  for(const item of flipped.quality.cases)item.rows=item.rows.map(i=>flipped.rows.length-1-i)
  const reverse=parseReport(flipped)
  for(const [index,c] of period.cases.entries()){
    const q=question(period,c)
    for(const report of [file,reverse]){
      const answer=reproduce(report,period,c)
      assert.deepEqual(answer,original[group][index],c.id)
      const selected=diagnostic[c.id]
      if(selected){
        const {from,to,originId,destinationId}=selected
        // Explicit archive spellings used to bypass the printed name hold.
        for(const [a,b] of [[from,to],['  '+from.toUpperCase().normalize('NFD'),to+'  ']]){
          const res=checkBoarding(report,{...q,from:a,to:b})
          assert.deepEqual([res.originId,res.destinationId],[originId,destinationId],c.id)
          assert.deepEqual([res.decision,res.reason,res.earlier,res.later,res.oldId,res.newId],
            ['held',group==='regional'?'driverAgreement':'estimatedStop',null,null,null,null],c.id)
        }
        protectedIds.add(c.id)
      }
      if(group==='regional'){
        const mismatch=checkBoarding(report,{...q,agency:'Blekingetrafiken'})
        assert.equal(mismatch.decision,'held')
        assert.deepEqual(mismatch,original.otherAgency[index])
      }
    }
    if(group==='regional')controls++
    replayed++
    if(c.decision!=='warn') continue
    const ref=file.rows.find(r=>r.before?.id===c.oldId)
    assert.ok(ref)
    for(const delta of [0,1]){
      const after=structuredClone(ref.before)
      after.id='restored-'+after.id
      for(const call of after.calls) for(const key of [1,2]) if(call[key]!==null)call[key]+=delta
      after.time+=delta
      after.arrival+=delta
      const {oldDate,newDate,route}=ref
      const add={route,oldDate,newDate,kind:'added',reason:'unpaired',alternatives:[],before:null,after}
      const counts={...file.counts,added:(file.counts.added??0)+1}
      const changed=parseReport({...file,counts,rows:[...file.rows,add]})
      const decision=checkBoarding(changed,q).decision
      assert.equal(decision,delta?'held':'quiet',c.id)
    }
    restored++
  }
}
assert.equal(protectedIds.size,196)
console.log('196 manually selected stop pairs withheld in both row orders and with spelling variations.')
assert.deepEqual([replayed,controls,restored],[430,149,70])
console.log('430 holiday cases and 149 wrong-agency controls reproduced in both orders. All 70 restorations cleared and all second shifts held.')
