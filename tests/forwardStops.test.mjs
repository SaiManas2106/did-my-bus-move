import test,{after} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,mkdtempSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {execFileSync} from 'node:child_process'
import {resolveForward} from '../src/forwardStops.ts'
import {parseReport} from '../src/report.ts'
import {checkBoarding} from '../src/boarding.ts'

const dir=mkdtempSync(join(tmpdir(),'forward-'))
after(()=>rmSync(dir,{recursive:true,force:true}))
execFileSync('python',['-X','utf8','-m','validation.forward.retest','--reports',dir],{timeout:100000})
const replay=JSON.parse(readFileSync('validation/forward/retest.json'))
const first=JSON.parse(readFileSync('validation/forward/result.json'))
const reports=Object.fromEntries(Object.keys(replay.groups).map(group=>[group,
  parseReport(JSON.parse(readFileSync(join(dir,group+'.json'))))]))
function query(g,c){
  const [hour,minute]=c.before.split(':').map(Number)
  return {agency:g.agency,route:c.route,from:c.from,to:c.to,at:hour*3600+minute*60,
    oldDate:g.dates[0],newDate:g.dates[1]}
}

test('the first score is preserved and every mapping requires another boarding check',()=>{
  let mapped=0,partial=0
  for(const [name,group] of Object.entries(replay.groups)){
    const report=reports[name]
    const before=JSON.stringify(report)
    for(const [i,c] of group.cases.entries()){
      const q=Object.freeze(query(group,c))
      const next=resolveForward(report,q)
      const original=first.groups[name].cases[i]
      assert.equal(c.id,original.id)
      if(!next){
        assert.deepEqual(c,original)
        if(c.reason==='partial')partial++
        continue
      }
      mapped++
      assert.equal(original.reason,'unknown_stop')
      assert.deepEqual(next,{...q,from:c.mappedFrom,to:c.mappedTo})
      assert.equal(resolveForward(report,next),null)
      const answer=checkBoarding(report,next)
      for(const field of ['decision','reason','oldId','newId','originId','destinationId'])
        assert.equal(answer[field],c[field],c.id)
    }
    assert.equal(JSON.stringify(report),before)
  }
  assert.equal(mapped,173)
  assert.equal(partial,9)
})

test('no mapping on another date, line, agency, endpoint, time or source',()=>{
  for(const [name,g] of Object.entries(replay.groups)){
    const c=g.cases.find(row=>row.mappedFrom)
    const q=query(g,c),report=reports[name]
    const expected=resolveForward(report,q)
    assert.ok(expected)
    const displayed=normalize=>('  '+normalize.toUpperCase().normalize('NFD')+'  ')
    const spaced=resolveForward(report,{...q,from:displayed(q.from),to:displayed(q.to)})
    assert.ok(spaced)
    assert.equal(checkBoarding(report,spaced).decision,c.decision)
    for(const edit of [{route:'2'},{agency:'Skånetrafiken'},{from:'Amiral'},{to:'Gullberna station'},
      {at:q.at+1},{at:5*3600},{oldDate:'2026-12-05'},{newDate:'2027-01-01'}])
      assert.equal(resolveForward(report,{...q,...edit}),null)
    for(const edit of [{source:'local'},{board:'Amiralen'},{pairs:[]},{hashes:report.hashes.slice().reverse()},
      {quality:undefined},{quality:{...report.quality,versions:['2026-12-03','2026-12-12']}}])
      assert.equal(resolveForward({...report,...edit},q),null)
  }
})

test('ambiguity, changed neighbors and incomplete evidence on either side prevent matching',()=>{
  for(const [name,g] of Object.entries(replay.groups)){
    const q=query(g,g.cases.find(c=>c.mappedFrom))
    const id=q.route==='153'?'740032134':'740031800'
    for(const side of ['before','after']){
      const original=reports[name]
      const pos=original.rows.findIndex(row=>row[side]?.stopIds.includes(id))
      const i=original.rows[pos][side].stopIds.indexOf(id)
      for(const mutate of [
        t=>t.stopIds[i]='other-id',
        t=>t.calls[i][0]='Different stop',
        t=>t.calls[i-1][0]=q.route==='153'?'Gillabro Karlskrona':'Amiralen',
        t=>t.stopIds[i-1]='other-id',
        t=>t.calls[i+1][0]=t.calls[i][0],
        t=>t.stopIds[i+1]=t.stopIds[i],
        t=>t.stopIds=undefined,
      ]){
        const copy=structuredClone(original)
        mutate(copy.rows[pos][side])
        assert.equal(resolveForward(copy,q),null)
      }
      assert.equal(resolveForward({...original,rows:original.rows.filter((_,k)=>k!==pos)},q),null)
      assert.equal(resolveForward({...original,rows:[...original.rows,original.rows[pos]]},q),null)
    }
  }
})

test('the originally held and unresolved pairs remain conservative when pickup is limited',()=>{
  const g=replay.groups.weekend
  const c=g.cases.find(r=>r.mappedFrom)
  const q=query(g,c)
  const report=structuredClone(reports.weekend)
  const t=report.rows.find(row=>row.before?.id===c.oldId).before
  t.calls[t.stopIds.indexOf(c.originId)][3]=false
  assert.equal(resolveForward(report,q),null)
})
