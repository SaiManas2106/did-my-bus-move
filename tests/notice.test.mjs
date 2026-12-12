import test from 'node:test'
import assert from 'node:assert/strict'
import { exampleJourney as journey, preview, simulate } from '../src/notice.ts'

const now=Date.parse('2026-12-11T09:00:00Z')
const date='2026-12-14'
const result={
  decision:'warn',reason:'absent',anchors:1,oldId:'old',newId:null,sameMinute:0,split:null,
  originId:journey.originId,destinationId:journey.destinationId,earlier:24060,later:27720,
}
const finding={date,decision:'warn',issue:null,result}
const notice=(before=null,f=finding,at=now,j=journey,mode='demo')=>preview(before,j,mode,f,at)
const draft=notice().draft

test('the first relevant option ends a preview, with Stockholm time independent of the host',()=>{
  assert.equal(draft.at.clock,'06:42')
  assert.deepEqual(draft.options.map(x=>x.clock),['06:41','07:42'])
  const deadline=Date.parse('2026-12-14T05:41:00Z')
  assert.equal(draft.deadline.instant,deadline)
  assert.equal(notice(draft,finding,deadline-1).state,'duplicate')
  for(const time of [deadline,deadline+60000,deadline+86400000]){
    assert.deepEqual(notice(draft,finding,time),{state:'expired',draft:null})
  }
  const laterOnly=notice(null,{...finding,result:{...result,earlier:null}})
  assert.equal(laterOnly.draft.deadline.clock,'06:42')
})

test('repeating a check or reissuing identical advice never creates a second draft',()=>{
  const input={...finding,result:{...result,oldId:'renumbered',mapping:'updated spelling'}}
  for(let n=0;n<100;n++){
    const check=notice(draft,input,now+n*60000)
    assert.equal(check.state,'duplicate')
    assert.equal(check.draft,draft)
  }
  const next=notice(draft,{...finding,result:{...result,earlier:24000}})
  assert.equal(next.state,'revised')
  assert.equal(next.draft.key,draft.key)
  assert.notEqual(next.draft.revision,draft.revision)
  assert.equal(next.draft.options[0].clock,'06:40')
  assert.equal(draft.options[0].clock,'06:41')
})

test('a later occurrence, a different line or switching out of replay has its own identity',()=>{
  const next=notice(draft,{...finding,date:'2026-12-21'})
  const route=notice(draft,finding,now,{...journey,route:'600'})
  const local=notice(draft,finding,now,journey,'local')
  assert.equal(new Set([draft,next.draft,route.draft,local.draft].map(d=>d.key)).size,4)
  assert.deepEqual(simulate(local.draft,finding,'repeat',now),{state:'blocked',draft:null})
})

test('restoring service, losing evidence and removing a journey withdraw all copy',()=>{
  const quiet={...finding,decision:'quiet',result:{...result,decision:'quiet',reason:'retained',newId:'restored',sameMinute:1}}
  assert.deepEqual(notice(draft,quiet),{state:'cancelled',draft:null})
  assert.deepEqual(notice(null,quiet),{state:'quiet',draft:null})
  assert.deepEqual(notice(draft,finding,now,null),{state:'removed',draft:null})
  for(const issue of ['loading','offline','publication','unsupported','pending','older','stale','blocked',
    'coverage','identity','unresolved','waiting','invalid','noReport','holiday','school','clock']){
    assert.deepEqual(notice(draft,{...finding,issue}),{state:'blocked',draft:null})
  }
})

test('incomplete or inconsistent boarding records never yield a preview',()=>{
  for(const patch of [{earlier:null,later:null},{earlier:99999},{later:0},{later:journey.at+7201},
    {anchors:2},{oldId:null},{sameMinute:1},{newId:'active'},{reason:'partial'},{split:{}},
    {originId:'moved'},{destinationId:'wrong'},{decision:'held'}]){
    assert.deepEqual(notice(draft,{...finding,result:{...result,...patch}}),{state:'blocked',draft:null})
  }
  for(const patch of [{date:null},{date:'2026-12-15'},{result:null},{decision:'quiet'},{decision:'held'}]){
    assert.equal(notice(draft,{...finding,...patch}).state,'blocked')
  }
  assert.equal(notice(draft,finding,NaN).state,'blocked')
})

test('use the passenger date after midnight and block holiday and DST conflicts',()=>{
  const j={...journey,at:90300,weekday:4}
  const night={...finding,date:'2026-12-31',result:{...result,earlier:89940,later:null}}
  const sample=notice(null,night,now,j)
  assert.equal(sample.draft.at.day,'2027-01-01')
  assert.equal(sample.draft.at.clock,'01:05')
  assert.equal(sample.draft.deadline.instant,Date.parse('2026-12-31T23:59:00Z'))
  assert.equal(notice(null,{...night,date:'2026-12-24'},now,j).state,'blocked')
  const dst={...finding,date:'2027-03-28',result:{...result,earlier:8500,later:null}}
  assert.equal(notice(null,dst,now,{...journey,weekday:0,at:9000}).state,'blocked')
})

test('all replay scenarios start from the original immutable observation',()=>{
  const safe=structuredClone([finding,draft])
  for(const [event,status] of Object.entries({repeat:'duplicate',restore:'cancelled',expire:'expired',unverified:'blocked',remove:'removed'})){
    const state=simulate(draft,finding,event,now)
    assert.equal(state.state,status)
    assert.equal(state.draft,event==='repeat'?draft:null)
  }
  assert.deepEqual([finding,draft],safe)
})
