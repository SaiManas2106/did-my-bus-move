import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtempSync,readFileSync,rmSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {openSchedule} from '../src/reviewedSchedule.ts'
import {question} from '../src/holidayStudy.ts'
import {checkBoarding} from '../src/boarding.ts'

const raw=p=>readFileSync(new URL('../validation/holiday26/'+p,import.meta.url))
const json=p=>JSON.parse(raw(p+'.json'))
const study=json('result')
const reviews=[...json('regional').cases,...json('decisions').cases]
const entries=new Map(reviews.map(c=>[c.id,c]))
const dir=mkdtempSync(join(tmpdir(),'check-schedule-'))
let files={}
try{
  execFileSync('python',['-X','utf8','-m','validation.holiday26','--check','--reports',dir],{timeout:100000})
  files=Object.fromEntries(Object.keys(study.groups).map(g=>[g,readFileSync(join(dir,'holiday'+g+'.json'))]))
}finally{rmSync(dir,{recursive:true,force:true})}
const response=b=>new Response(b,{headers:{'content-type':'application/json'}})
const load=key=>openSchedule(response(files[key]),key)
const stamp=s=>s.split(':').reduce((n,c)=>60*n+Number(c),0)*60

test('each of 39 distinct zero-transfer itineraries has a matching unlabelled planner observation',()=>{
  const direct={}
  for(const line of raw('split_observations.txt').toString('utf8').trim().split(/\r?\n/)){
    const [day,requested,prev,transfers,...times]=line.split(' ')
    assert.equal(transfers,'0')
    assert.equal(times.length,13)
    assert.ok(prev<requested&&requested<=times[0])
    const table=direct[day]??={}
    const proof=[times[10],times[12]]
    if(table[times[0]])assert.deepEqual(table[times[0]],proof)
    table[times[0]]=proof
  }
  assert.deepEqual(Object.values(direct).map(day=>Object.keys(day).length),[23,16])
  assert.deepEqual(json('directCalls'),direct)
})

test('all 219 open questions verified from the actual files, with no passenger decision changes',async()=>{
  const totals={same:0,changed:0,disputed:0},problems=[]
  for(const [key,period] of Object.entries(study.groups)){
    const {file,compare}=await load(key)
    for(const c of period.cases){
      const q=question(period,c)
      const found=compare(q)
      const reviewed=entries.get(c.id)
      if(!reviewed){assert.equal(found,null);continue}
      const original=checkBoarding(file,q)
      assert.ok(['held','missing'].includes(original.decision))
      assert.equal(found.passengerAlert,false)
      assert.equal(found.old.departure,stamp(reviewed.oldTime))
      assert.equal(found.old.arrival,stamp(reviewed.oldArrival))
      assert.equal(Boolean(found.match),reviewed.same,c.id)
      if(found.match)assert.equal(found.match.arrival,stamp(reviewed.arrival))
      if(key==='regional'){
        assert.equal(found.old.trip,reviewed.oldTrip)
        assert.deepEqual([found.originId,found.destinationId],[reviewed.originId,reviewed.destinationId])
        assert.equal(found.status!=='disputed',reviewed.eligible)
        assert.deepEqual(compare({...q,from:reviewed.from,to:reviewed.to}),found)
      }
      if(key==='karlshamn'){
        assert.equal(found.old.via,stamp(reviewed.oldBoundary))
        assert.ok(found.old.continuation&&found.old.trip!==found.old.continuation)
      }
      totals[found.status]++
      if(found.status==='disputed')problems.push(c.id)
      else assert.equal(found.status==='same',c.retained,c.id)
      assert.deepEqual(compare({...q,from:' '+q.from.normalize('NFD').toUpperCase()+' '}),found)
    }
  }
  assert.deepEqual(totals,{same:42,changed:168,disputed:9})
  assert.deepEqual(problems,['X126','X128','X130','X132','X135','X137','X139','X372','X397'])
})

test('no file can claim another corridor, reuse a digest or lose a single trip',async()=>{
  for(const [key,bytes] of Object.entries(files)){
    const forged=JSON.parse(bytes)
    forged.rows.pop()
    for(const other of Object.keys(files))if(key!==other)await assert.rejects(openSchedule(response(files[other]),key))
    for(const bad of [response(JSON.stringify(forged)+'\n'),response(Buffer.concat([bytes,Buffer.from(' ')])),
      new Response(bytes),new Response('{}',{status:503})])await assert.rejects(openSchedule(bad,key))
  }
  await assert.rejects(openSchedule(response(files.regional),'__proto__'))
})

test('scope, direction and authority cannot be widened by a manual stop choice',async()=>{
  for(const key of Object.keys(study.groups)){
    const {compare}=await load(key)
    const p=study.groups[key], c=p.cases.find(c=>entries.has(c.id))
    const q=question(p,c), proof=compare(q)
    assert.ok(proof)
    for(const patch of [{agency:'Other'},{route:'2'},{oldDate:q.newDate},{newDate:q.oldDate},{at:q.at+1},
        {at:4*3600+59*60},{at:23*3600},{from:'Axeltorpsvägen'},{to:q.from},{to:'Unknown'}])
      assert.equal(compare({...q,...patch}),null)
    proof.old.trip='forged'
    assert.notEqual(compare(q).old.trip,'forged')
  }
})

test('two directions at one minute, a long gap and unchanged boardings with different arrival minutes',async()=>{
  const {compare}=await load('regional')
  const p=study.groups.regional
  const get=id=>compare(question(p,p.cases.find(c=>c.id===id)))
  for(const id of ['X344','X389','X395','X400','X282'])assert.equal(get(id).status,'changed')
  assert.notEqual(get('X344').old.trip,get('X395').old.trip)
  for(const id of ['X356','X380']){
    assert.equal(get(id).status,'same')
    assert.notEqual(get(id).old.arrival,get(id).match.arrival)
  }
  assert.equal(get('X372').old.trip,get('X397').old.trip)
  assert.equal(get('X397').evidence,'shortTurn')
})
