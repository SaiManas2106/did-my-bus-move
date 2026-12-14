import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {checkBoarding} from '../src/boarding.ts'
import {boardingExplanation} from '../src/boardingText.ts'
import {plannerVeto} from '../src/plannerVeto.ts'
import {parseReport} from '../src/report.ts'

const load=name=>JSON.parse(readFileSync(new URL('../validation/'+name+'.json',import.meta.url)))
const line2=load('resolve35/planner')
const split=load('holiday26/split')
const agency='Blekingetrafiken'
const monday={route:'2',from:'Hanöhus',to:'Mjällby centrum',ids:['740032616','740000588']}
const church={route:'2',from:'Asarum kyrka',to:'Mörrum Stationsvägen',ids:['740010042','740011108']}
const loop={route:'1',from:'Asarum Storgatan',to:'Svängsta centrum',ids:['740000583','740000197']}
const seconds=clock=>Number(clock.slice(0,2))*3600+Number(clock.slice(3))*60

function observed(){
  const groups=new Map()
  function add(pair,day,time){
    if(!groups.has(day))groups.set(day,{pair,times:new Set()})
    assert.equal(groups.get(day).pair,pair)
    groups.get(day).times.add(seconds(time))
  }
  for(const [id,c] of Object.entries(line2.cases)){
    for(const row of [c.old,c.later]){
      if(row.state!=='direct')continue
      const o=line2.queries[row.query][row.option]
      assert.deepEqual([o.changes,o.date,o.departure,o.arrival],[0,row.date,row.departure,row.arrival])
      add(id==='H031'?monday:church,o.date,o.departure)
    }
  }
  for(const c of Object.values(split.cases)){
    for(const row of [c.old,c.later]){
      assert.equal(row.transfers,0)
      add(loop,row.date,row.origin)
    }
  }
  return groups
}

test('the compact veto matches every reviewed target minute, date, agency, line and direction',()=>{
  const days=observed()
  assert.equal(days.size,6)
  assert.equal([...days.values()].reduce((n,d)=>n+d.times.size,0),89)
  for(const [newDate,{pair,times}] of days){
    for(const candidate of [monday,church,loop]){
      const [a,b]=candidate.ids
      for(let at=0;at<86400;at+=60){
        const q={agency,oldDate:'2026-12-01',newDate,at,route:candidate.route}
        assert.equal(plannerVeto(q,a,b),candidate===pair&&times.has(at),newDate+' '+at)
      }
    }
    const [a,b]=pair.ids
    for(const at of times){
      const q={agency,oldDate:newDate,newDate,at,route:pair.route}
      assert.equal(plannerVeto({...q,at:at+59},a,b),true)
      for(const [from,to] of [[b,a],[a,'other'],['other',b]])assert.equal(plannerVeto(q,from,to),false)
      for(const update of [{agency:'Other'},{route:'3'},{newDate:'2026-12-15'},{at:at+86400}]){
        assert.equal(plannerVeto({...q,...update},a,b),false)
      }
    }
  }
})

// A new comparison can contain an old direct trip that the archived study
// lacked. Exercise the normal parser and decision path without a built site.
function evaluate(pair,oldDate,newDate,at,beforeTime,afterTime,ids=pair.ids){
  const {route,from,to}=pair
  function trip(id,time){
    const arrival=time+660
    return {id,time,arrival,agency,from,to,headsign:to,direction:'',stopIds:ids,
      calls:[[from,time,time,true,false,true],[to,arrival,arrival,false,true,true]]}
  }
  const kind=beforeTime===afterTime?'unchanged':beforeTime>afterTime?'earlier':'later'
  const report=parseReport({
    format:'did-my-bus-move/1',source:'synthetic',board:null,pairs:[[oldDate,newDate]],
    hashes:['a'.repeat(64),'b'.repeat(64)],counts:{[kind]:1},
    rows:[{route,oldDate,newDate,kind,reason:'same_stops',alternatives:[],
      before:trip('before',beforeTime),after:trip('after',afterTime)}],
    quality:{versions:['2026-11-25','2026-12-09'],coverage:[
      ['2026-11-01','2027-01-31'],['2026-11-01','2027-01-31']],cases:[]},
  })
  return checkBoarding(report,{agency,route,from,to,oldDate,newDate,at})
}

test('H031 cannot warn when only the old file lists the 21:07 confirmed on both Mondays',()=>{
  const args=[monday,'2026-12-07','2026-12-14']
  const at=seconds('21:07'), earlier=seconds('19:41')
  for(const t of [at,at+59]){
    const result=evaluate(...args,t,t,earlier)
    assert.deepEqual([result.decision,result.reason,result.earlier,result.later],
      ['held','plannerConflict',null,null])
    assert.equal(result.anchors,1)
    assert.equal(result.sameMinute,0)
    assert.equal(result.newId,null)
    assert.equal(result.through,undefined)
    assert.equal(result.distant,undefined)
  }
  assert.match(boardingExplanation('plannerConflict','en'),/planner/)
  assert.match(boardingExplanation('plannerConflict','sv'),/Reseplaneraren/)
  assert.equal(evaluate(...args,at,at,earlier,['other','pair']).decision,'warn')
  assert.equal(evaluate(monday,'2026-12-14','2026-12-21',at,at,earlier).decision,'warn')
})

test('no change to missing, existing holds, exact retention or genuinely unlisted minutes',()=>{
  for(const [day,{pair,times}] of observed()){
    const previous=new Date(Date.parse(day)-7*86400000).toISOString().slice(0,10)
    for(const at of times){
      const outcome=(old,current)=>{
        const answer=evaluate(pair,previous,day,at,old,current)
        return [answer.decision,answer.reason]
      }
      assert.deepEqual(outcome(at,at+600),['held','plannerConflict'])
      assert.deepEqual(outcome(at,at),['quiet','retained'])
      assert.deepEqual(outcome(at-600,at-600),['missing','unavailable'])
      assert.deepEqual(outcome(at,at+1),['held','uncertain'])
      assert.deepEqual(outcome(at,at-10800),['held','no_nearby'])
    }
  }
  // An old listing alone cannot block a valid changed-minute warning.
  for(const [pair,day,target,old,later] of [
    [loop,'2026-12-19','2026-12-26','09:49','10:19'],
    [church,'2026-12-16','2027-01-06','06:17','07:21'],
  ]){
    const answer=evaluate(pair,day,target,seconds(old),seconds(old),seconds(later))
    assert.deepEqual([answer.decision,answer.reason,answer.later],['warn','absent',seconds(later)])
  }
})
