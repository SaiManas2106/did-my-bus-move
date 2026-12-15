import test from 'node:test'
import assert from 'node:assert/strict'
import { checkedAdvice, disputeFor, sourceConflict } from '../src/sourceAgreement.ts'
import { journeyFrom, recheck } from '../src/savedJourneys.ts'
import { preview } from '../src/notice.ts'
import { monitorReport, parseMonitor } from '../src/monitor.ts'
import study from '../validation/holiday26/result.json' with {type:'json'}
import timetable from '../validation/holiday26/timetable.json' with {type:'json'}
import branch from '../validation/scale/branch.json' with {type:'json'}
import five from '../validation/departures/line5.json' with {type:'json'}
import withheld from '../validation/departures/withheld.json' with {type:'json'}
import residual from '../validation/scale/residual.json' with {type:'json'}

// Independent of the files used to implement the veto. The first run may lack
// stop IDs, so join the printed questions to the later verified IDs by case.
const expected=['X126','X128','X130','X132','X135','X137','X139','X372','X397']
const reviewed=new Map(timetable.cases.map(row=>[row.id,row]))
const questions=Object.values(study.groups).flatMap(({agency,dates:[oldDate,newDate],cases})=>
  cases.map(({id,route,from,to,before})=>{
    const {originId,destinationId}=reviewed.get(id)
    const [hour,minute]=before.split(':').map(Number)
    const query={agency,oldDate,newDate,route,from,to,at:hour*3600+minute*60}
    const airport=route==='1'
    const day=airport?'2026-12-26':'2026-12-18'
    const dispute={id,day,kind:airport?'airport':'short',minute:before}
    return {id,query,ids:{originId,destinationId},dispute}
  }))
const cases=questions.filter(q=>expected.includes(q.id))
const now=Date.parse('2026-12-10T09:00:00Z') // Before both controls and the disputed departures
const sameDay=(q,date)=>({...q,oldDate:date,newDate:date})
const saved=({agency,route,from,to,at},ids,date)=>({agency,route,from,to,at,...ids,weekday:new Date(date).getUTCDay()})
const blocked={state:'blocked',draft:null}

test('all 325 directed pairs on the disputed line 5 journey stay silent on all six dates',()=>{
  assert.equal(five.calls.length,26)
  assert.deepEqual(five.days,['2026-12-20','2026-12-26','2026-12-27','2027-01-01','2027-01-03','2027-01-06'])
  let count=0
  for(const date of five.days)for(const [i,[originId,minute]] of five.calls.entries()){
    const [h,m]=minute.split(':').map(Number)
    const at=h*3600+m*60
    for(const [destinationId] of five.calls.slice(i+1)){
      const q={agency:'Blekingetrafiken',route:'5',from:'Stop A',to:'Stop B',at,oldDate:'2026-12-18',newDate:date}
      const ids={originId,destinationId}
      const raw=answer(ids,at,'warn')
      for(const key of [0,1]){
        const name=id=>(five.labels[id][key]??five.labels[id][0]).normalize('NFD')
        const local={...q,from:name(originId),to:name(destinationId)}
        const imported={...raw,originId:'platform A',destinationId:'platform B'}
        assert.equal(checkedAdvice(local,imported).dispute?.id,'D1921')
        assert.equal(disputeFor({...local,from:local.to,to:local.from},imported),null)
      }
      for(const decision of ['warn','quiet']){
        const held=checkedAdvice(q,answer(ids,at,decision))
        assert.deepEqual(held.dispute,{day:date,id:'D1921',kind:'evening',minute})
        assert.equal(held.decision,'held')
        assert.equal(held.reason,'plannerConflict')
        for(const k of ['earlier','later','oldId','newId','split'])assert.equal(held[k],null)
      }
      assert.equal(disputeFor(q,{...raw,originId:destinationId,destinationId:originId}),null)
      assert.equal(disputeFor({...q,oldDate:date,newDate:'2026-12-25'},raw).kind,'evening')
      assert.equal(disputeFor({...q,at:at+59},raw).kind,'evening')
      if(five.estimates[originId]){
        const [h,m]=five.estimates[originId].split(':').map(Number)
        const alternate={...q,at:h*3600+m*60}
        assert.equal(disputeFor(alternate,raw).minute,five.estimates[originId])
        assert.equal(checkedAdvice(alternate,raw).decision,'held')
      }
      for(const other of [{newDate:'2026-12-25'},{newDate:'2026-12-31'},{at:at-120},{agency:'Other'},{route:'15'}])
        assert.equal(disputeFor({...q,...other},raw),null)
      assert.equal(checkedAdvice({...q,at:at+300},{...raw,earlier:at}).decision,'held')
      assert.equal(checkedAdvice({...q,at:at-300},{...raw,later:at}).decision,'held')
      assert.equal(journeyFrom(sameDay(q,date),raw),null)
      assert.deepEqual(preview(null,saved(q,ids,date),'local',finding(date,raw),now),blocked)
      count++
    }
  }
  assert.equal(count,1950)
})

test('every disputed clock and short turn blocks decisions, alternatives, saves and previews',()=>{
  assert.equal(withheld.length,12)
  for(const entry of withheld)for(const date of entry.dates)for(const target of entry.to)for(const time of entry.times){
    const [hour,minute]=time.split(':').map(Number)
    const q=sameDay({agency:entry.agency,route:entry.route,from:entry.from.names[0],to:target.names[0],at:hour*3600+minute*60},date)
    const ids={originId:entry.from.id,destinationId:target.id}
    for(const decision of ['warn','quiet']){
      const raw=answer(ids,q.at,decision)
      const held=checkedAdvice(q,raw)
      assert.equal(held.decision,'held')
      assert.equal(held.dispute.id,entry.id)
      assert.equal(held.dispute.minute,time)
      assert.equal(held.dispute.kind,entry.route==='4'?'endpoint':'clock')
      assert.equal(checkedAdvice({...q,at:q.at-600},{...raw,later:q.at}).decision,'held')
      assert.equal(checkedAdvice({...q,at:q.at+600},{...raw,earlier:q.at}).decision,'held')
      assert.equal(journeyFrom(q,raw),null)
      assert.deepEqual(preview(null,saved(q,ids,date),'local',finding(date,raw),now),blocked)
      assert.equal(disputeFor(q,{...raw,originId:'A',destinationId:'B'}).id,entry.id)
      assert.equal(disputeFor({...q,agency:'Other'},raw),null)
      assert.equal(disputeFor(sameDay(q,'2027-01-15'),raw),null)
      assert.equal(disputeFor({...q,at:q.at+120},raw),null)
    }
  }
})

test('boarding restrictions and different original minutes never produce a preview',()=>{
  const pending=residual.cases.filter(c=>c.answer==='held'&&c.reason!=='footnote')
  assert.deepEqual(pending.map(c=>c.id),['S1687','S1727','S1738','S1740'])
  for(const {id,route,originId,destinationId,scope} of pending){
    const date='2026-12-18',at=(id==='S1687'?1047:id==='S1727'?475:350)*60
    const q={agency:scope==='external'?'Länstrafiken Kronoberg':'Blekingetrafiken',route,
      from:'Origin',to:'Destination',at,oldDate:date,newDate:date}
    const raw=answer({originId,destinationId},at,'warn')
    assert.equal(disputeFor(q,raw).id,id)
    assert.equal(checkedAdvice(q,raw).decision,'held')
    assert.equal(journeyFrom(q,raw),null)
    assert.deepEqual(preview(null,saved(q,{originId,destinationId},date),'local',finding(date,raw),now),blocked)
    assert.equal(disputeFor({...q,agency:'Other'},raw),null)
    assert.equal(disputeFor({...q,at:at+60},raw),null)
  }
})

test('four-day line 8 gap blocks definitive imports, previews and nearby options',()=>{
  const ids={originId:'740031849',destinationId:'740024365'}
  const base={agency:'Blekingetrafiken',route:'8',from:'Hästö',to:'Sjukhuset huvudentrén',at:45000}
  for(const date of ['2026-12-17','2026-12-18','2026-12-19','2026-12-20']){
    const q=sameDay(base,date)
    for(const decision of ['warn','quiet']){
      const raw=answer(ids,q.at,decision)
      const held=checkedAdvice(q,raw)
      assert.equal(held.decision,'held')
      assert.equal(held.reason,'coverage')
      assert.equal(held.dispute.day,date)
      assert.equal(held.dispute.minute,'12:30')
      assert.equal(journeyFrom(q,raw),null)
      assert.deepEqual(preview(null,saved(q,ids,date),'local',finding(date,raw),now),blocked)
      for(const at of [18000,82799])assert.equal(disputeFor({...q,at},raw).kind,'gap')
      for(const at of [17999,82800])assert.equal(disputeFor({...q,at},raw),null)
      for(const day of ['2026-12-16','2026-12-21'])assert.equal(disputeFor(sameDay(q,day),raw),null)
      assert.equal(disputeFor({...q,route:'7'},raw),null)
      assert.equal(disputeFor({...q,agency:'Skånetrafiken'},raw),null)
      assert.equal(checkedAdvice({...q,at:82800},{...raw,earlier:82740}).decision,'held')
    }
  }
})

test('all downstream pairs on the uncertain 22:15 route stay blocked only in scope',()=>{
  assert.equal(branch.length,41)
  let count=0
  for(const [i,[originId,time]] of branch.entries()){
    const [hour,minute]=time.split(':').map(Number)
    const at=hour*3600+minute*60
    for(const [destinationId] of branch.slice(i+1)){
      const q={agency:'Blekingetrafiken',route:'150',oldDate:'2026-12-19',newDate:'2026-12-26',
        from:'Origin',to:'Destination',at}
      const ids={originId,destinationId}
      const raw=answer(ids,at,'warn')
      const issue=disputeFor(q,raw)
      assert.deepEqual(issue,{kind:'late',id:'150',minute:time,day:q.newDate})
      assert.equal(disputeFor(q,{...raw,originId:destinationId,destinationId:originId}),null)
      assert.equal(disputeFor({...q,at:at-60},raw),null)
      assert.equal(disputeFor({...q,newDate:'2026-12-25'},raw),null)
      assert.equal(disputeFor({...q,route:'1'},raw),null)
      assert.equal(checkedAdvice(q,raw).decision,'held')
      assert.equal(checkedAdvice(q,answer(ids,at,'quiet')).decision,'held')
      assert.equal(checkedAdvice({...q,at:at+300},{...raw,earlier:at}).decision,'held')
      assert.equal(journeyFrom(q,raw),null)
      assert.deepEqual(preview(null,saved(q,ids,q.newDate),'local',finding(q.newDate,raw),now),blocked)
      count++
    }
  }
  assert.equal(count,820)
})

// Both answers are otherwise sufficient to save a journey or create a preview.
function answer(ids,at,decision){
  const retained=decision==='quiet'
  return {...ids,decision,reason:retained?'retained':'absent',anchors:1,oldId:'before',
    newId:retained?'after':null,sameMinute:retained?1:0,split:null,mapping:null,
    earlier:retained?null:at-300,later:retained?null:at+300}
}
const finding=(date,result)=>({date,result,decision:result.decision,issue:null})

test('the directed source veto selects exactly the nine disputes among 430 printed questions',()=>{
  assert.equal(questions.length,430)
  assert.equal(new Set(questions.map(q=>q.id)).size,430)
  assert.equal(reviewed.size,430)
  assert.deepEqual(timetable.cases.filter(r=>r.status==='disputed').map(r=>r.id),expected)
  const hits=[]
  for(const {id,query,ids,dispute} of questions){
    assert.ok(ids.originId && ids.destinationId)
    const raw=answer(ids,query.at,'quiet')
    const match=disputeFor(query,raw)
    assert.deepEqual(match,expected.includes(id)?dispute:null,id)
    if(match) hits.push(id)
    else assert.deepEqual(checkedAdvice(query,raw),raw,id)
  }
  assert.deepEqual(hits,expected)
})

test('old, target and same-day evidence covers the entire disputed minute, including seconds',()=>{
  for(const {query,ids,dispute} of cases){
    for(const dates of [query,{...query,oldDate:query.newDate,newDate:query.oldDate},sameDay(query,dispute.day)]){
      for(const seconds of [0,1,11,59]){
        const q={...dates,at:query.at+seconds}
        assert.deepEqual(disputeFor(q,answer(ids,q.at,'warn')),dispute)
      }
    }
  }
})

test('adjacent minutes, other dates, operators, numbers and stop IDs do not inherit a dispute',()=>{
  for(const {query,ids,dispute} of cases){
    const q=sameDay(query,dispute.day)
    const raw=answer(ids,q.at,'quiet')
    const other=dispute.day===query.oldDate?query.newDate:query.oldDate
    for(const input of [sameDay(query,other),{...q,agency:q.agency==='Skånetrafiken'?'Blekingetrafiken':'Skånetrafiken'},
      {...q,route:'150'},...[-1,60,86400].map(delta=>({...q,at:q.at+delta}))]){
      assert.equal(sourceConflict(input,raw),null)
    }
    for(const patch of [{originId:null},{destinationId:null},{originId:'740000001'},{destinationId:'740000002'},
      {originId:ids.destinationId,destinationId:ids.originId}]){
      assert.equal(sourceConflict(q,{...raw,...patch}),null)
    }
    // Spelling alone can neither establish nor evade the ID-based veto.
    assert.deepEqual(disputeFor({...q,from:'alternate origin',to:'alternate destination'},raw),dispute)
  }
})

test('a disputed answer drops all alternatives, trip claims and path evidence without modifying the input',()=>{
  for(const {query,ids,dispute} of cases){
    const raw={...answer(ids,query.at,'warn'),mapping:'verified label',through:[{boarding:query.at}],
      opposite:{towards:'other stop'},split:{stop:'junction'},throughReview:{},loop:{},distant:{},
      monday:{},publication:{},competingDirection:{}}
    const original=structuredClone(raw)
    assert.deepEqual(checkedAdvice(query,raw),{...ids,decision:'held',dispute,
      reason:dispute.kind==='airport'?'estimatedStop':'driverAgreement',earlier:null,later:null,
      oldId:null,newId:null,mapping:'verified label',split:null,anchors:0,sameMinute:0})
    assert.deepEqual(raw,original)
  }
})

test('forged warnings and quiet answers cannot be saved or previewed in local or demo mode',()=>{
  for(const {query,ids,dispute:{day}} of cases){
    const q=sameDay(query,day)
    const j=saved(q,ids,day)
    for(const decision of ['warn','quiet']){
      const raw=answer(ids,q.at,decision)
      for(const input of [query,q,{...query,oldDate:query.newDate,newDate:query.oldDate}]){
        assert.equal(journeyFrom(input,raw),null)
        assert.equal(checkedAdvice(input,raw).decision,'held')
      }
      const unrelated=sameDay(query,day==='2026-12-26'?'2026-12-19':'2026-12-11')
      assert.deepEqual(journeyFrom(unrelated,raw),j)
      for(const mode of ['local','demo']){
        const control=preview(null,j,mode,finding(unrelated.oldDate,raw),now)
        assert.equal(control.state,decision==='warn'?'new':'quiet')
        assert.deepEqual(preview(null,j,mode,finding(day,raw),now),blocked)
      }
    }
  }
})

test('either disputed alternative suppresses the entire draft, but only on the proposed service day',()=>{
  for(const {query,ids,dispute} of cases){
    const other=query.oldDate===dispute.day?query.newDate:query.oldDate
    for(const side of ['earlier','later']){
      const at=query.at+(side==='earlier'?600:-600)
      const q={...query,at,oldDate:other,newDate:dispute.day}
      const j=saved(q,ids,dispute.day)
      const good=answer(ids,at,'warn')
      const raw={...good,[side]:query.at+11}
      const previous=preview(null,j,'local',finding(dispute.day,good),now)
      assert.equal(previous.state,'new')
      assert.equal(disputeFor(q,raw),null)
      assert.deepEqual(sourceConflict(q,raw),dispute)
      const held=checkedAdvice(q,raw)
      assert.deepEqual([held.decision,held.earlier,held.later],['held',null,null])
      assert.equal(journeyFrom(q,raw),null)
      assert.deepEqual(preview(previous.draft,j,'local',finding(dispute.day,raw),now),blocked)
      assert.equal(sourceConflict({...q,oldDate:dispute.day,newDate:other},raw),null)
    }
  }
})

test('a saved airport journey rechecked against a validated same-day report cannot regain a quiet result',()=>{
  const {query,ids,dispute}=cases[0]
  const {day}=dispute
  const {agency,route,from,to,at}=query
  const j=saved(query,ids,day)
  const side=id=>({agency,id,from,to,direction:'',headsign:to,time:at,arrival:at+60,
    stopIds:[ids.originId,ids.destinationId],calls:[[from,at,at,true,false,true],[to,at+60,at+60,false,true,true]]})
  const entry={id:'0'.repeat(24),status:'updated',checked:day+'T08:00:00Z',version:day,previous:'2026-12-19',
    digest:'f'.repeat(64),inputs:['a'.repeat(64),'b'.repeat(64)],published:day,start:day,end:day,report:true,
    issue:null,skipped:[],diagnostics:[]}
  const data=parseMonitor({format:'bus-monitor/1',mode:'local',days:1,routes:[route],
    intervalMinutes:null,nextCheck:null,events:[entry]},'local')
  const report=monitorReport({format:'did-my-bus-move/1',source:'synthetic',board:null,hashes:entry.inputs,
    pairs:[[day,day]],counts:{unchanged:1},quality:{versions:[entry.previous,day],coverage:[[day,day],[day,day]],cases:[]},
    rows:[{route,oldDate:day,newDate:day,before:side('before'),after:side('after'),kind:'unchanged',
      reason:'same_stops',alternatives:[]}]},entry,data.routes)
  const result=recheck(j,{mode:'local',data,entry,report},Date.parse(day+'T08:01:00Z'))
  assert.equal(result.issue,'unresolved')
  assert.deepEqual(result.result.dispute,dispute)
  assert.deepEqual(preview(null,j,'local',result,now),blocked)
})
