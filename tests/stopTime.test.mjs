import test from 'node:test'
import assert from 'node:assert/strict'
import {checkBoarding} from '../src/boarding.ts'
import {parseReport} from '../src/report.ts'
import {journeyFrom} from '../src/savedJourneys.ts'
import {inspectStopTime} from '../src/stopTime.ts'

const scope = {agency:'Example', route:'2', oldDate:'2026-07-17', newDate:'2026-12-11'}
const at = 7*3600 + 5*60
const query = {...scope, at, from:'Station', to:'Park'}
const stops = {a:'Station', b:'Junction', c:'Park', d:'Hill', e:'Road'}

function trip(id,...points) {
  const calls = points.map(([key,time])=>[stops[key],time,time,true,true,true])
  return {
    id, agency:scope.agency, direction:'0', headsign:calls.at(-1)[0],
    time:calls[0][2], arrival:calls.at(-1)[1], from:calls[0][0], to:calls.at(-1)[0],
    calls, stopIds:points.map(([key])=>key),
  }
}

const direct = (id,t)=>trip(id,['a',t],['c',t+900])
const terminal = (id,t)=>trip(id,['c',t-900],['a',t])
const split = (t=at)=>[
  trip('incoming',['a',t],['b',t+600]),
  trip('onward',['b',t+600],['c',t+900]),
]

// Build a complete report in memory, including the quality review contract.
function report(after, {before=split(), extra=[], review, board=null, legacy=false}={}) {
  const {route,oldDate,newDate} = scope
  const side = (t,key)=>({
    route,oldDate,newDate,before:null,after:null,[key]:t,
    kind:key==='before'?'removed':'added',reason:'unpaired',alternatives:[],
  })
  const rows = [...before.map(t=>side(t,'before')), ...after.map(t=>side(t,'after')),
    ...extra.map(({t,...fields})=>({...side(t,'after'),...fields}))]
  const cases = []
  if (review) {
    const {entries,...fields} = review
    const indices = entries.map(([id,reason,alternatives=[]])=>{
      const i=rows.findIndex(r=>(r.before??r.after).id===id)
      Object.assign(rows[i],{kind:'review',reason,alternatives})
      return i
    })
    cases.push({...scope,id:'c1',conflict:null,notice:null,counts:null,rows:indices,...fields})
  }
  const counts = {}
  const pairs = new Map()
  for (const row of rows) {
    counts[row.kind]=(counts[row.kind]??0)+1
    pairs.set(row.oldDate+'/'+row.newDate,[row.oldDate,row.newDate])
  }
  const data = {format:'did-my-bus-move/1',source:'synthetic',board,hashes:['a'.repeat(64),'b'.repeat(64)],
    rows,counts,pairs:[...pairs.values()]}
  if (!legacy) data.quality={versions:[null,null],coverage:[[null,null],[null,null]],cases}
  return parseReport(data)
}

function inspect(data,q=query) {
  const result=checkBoarding(data,q)
  const original=structuredClone(result)
  const evidence=inspectStopTime(data,q,result)
  assert.deepEqual(result,original)
  if (result.decision==='held') assert.equal(journeyFrom(q,result),null)
  return {result,evidence}
}

function held(data,q=query) {
  const {result,evidence}=inspect(data,q)
  assert.equal(result.decision,'held')
  assert.equal(result.reason,'split')
  assert.equal(result.split.side,'before')
  assert.equal(result.split.incoming,'incoming')
  return evidence
}

const absent={status:'absent',before:'incoming',after:null,terminal:[]}
const listed={...absent,status:'listed',after:'new'}

test('one exact handoff supports stop evidence only and cannot become a saved journey',()=>{
  assert.deepEqual(held(report([direct('new',at)])),listed)
  assert.deepEqual(held(report([direct('new',at-60)])),absent)
  const next=split()
  next[0].id='new'
  assert.deepEqual(held(report(next)),listed)
})

test('a verified in-seat link is evaluated by the boarding checker, outside the stop-only diagnostic',()=>{
  const data=report([direct('new',at)])
  data.through=[{...scope,side:'before',incoming:'incoming',outgoing:'onward',stopId:'b'}]
  const {result,evidence}=inspect(parseReport(data))
  assert.equal(result.decision,'quiet')
  assert.equal(result.through[0].incoming,'incoming')
  assert.equal(evidence,null)
})

test('the same minute can be listed in another direction without proving a ride to the destination',()=>{
  const reverse=trip('new',['c',at-180],['a',at],['d',at+180])
  reverse.direction='1'
  assert.deepEqual(held(report([reverse])),listed)
})

test('terminal arrivals at the old minute are distinct from pickups and ordered deterministically',()=>{
  const rows=[terminal('z',at),terminal('a',at+59),terminal('other',at+60),direct('new',at-60)]
  // Even a feed that repeats the arrival as a permitted departure at the last stop cannot supply boarding.
  for (const order of [rows,rows.toReversed()]) {
    assert.deepEqual(held(report(order)),{...absent,terminal:['a','z']})
  }
  assert.deepEqual(held(report([terminal('end',at),direct('new',at)])),{...listed,terminal:['end']})
  const estimated=terminal('estimated',at)
  estimated.calls.at(-1)[5]=false
  assert.deepEqual(held(report([estimated,direct('new',at-60)])),absent)
})

test('conflicted, duplicate and unreliable terminal rows cannot supply arrival evidence',()=>{
  const trusted=[direct('later',at+60),terminal('valid',at+20)]
  for (const conflict of [false,true]) {
    const a=terminal('a',at)
    const b=trip('b',['c',at-900],['a',conflict?at+1:at])
    const review={kind:conflict?'conflict':'duplicate',conflict:conflict?{side:'after',index:1}:null,
      entries:[['a','duplicate'],['b','duplicate']]}
    assert.deepEqual(held(report([...trusted,a,b],{review})),{...absent,terminal:['valid']})
  }
  const review={kind:'timing',entries:[['unreliable','unreliable_time']]}
  assert.deepEqual(held(report([...trusted,terminal('unreliable',at)],{review})),{...absent,terminal:['valid']})
})

test('terminal-only, restricted-only or untrusted service cannot prove that a minute disappeared',()=>{
  const restricted=direct('restricted',at-60)
  restricted.calls[0][3]=false
  assert.equal(held(report([terminal('end',at)])),null)
  assert.equal(held(report([restricted])),null)
  assert.equal(held(report([direct('suspect',at-60)],{
    review:{kind:'timing',entries:[['suspect','unreliable_time']]},
  })),null)
})

test('service-day minutes include seconds 00 through 59 without wrapping after midnight',()=>{
  for (const minute of [at,at+86400]) {
    const q={...query,at:minute+27}
    for (const delta of [-1,0,27,59,60]) {
      const after=[direct('new',minute+delta)]
      if (minute>86400) after.push(direct('morning',at+27))
      const data=report(after,{before:split(q.at)})
      assert.deepEqual(held(data,q),delta<0 || delta>=60 ? absent : listed)
    }
  }
})

test('a same-minute intermediate arrival cannot replace the later departure',()=>{
  const dwell=trip('new',['d',at-240],['a',at],['c',at+600])
  dwell.calls[1][2]=at+60
  assert.deepEqual(held(report([dwell])),absent)
  dwell.calls[1][2]=at+59
  assert.deepEqual(held(report([dwell])),listed)
})

test('unrelated dates, agencies and lines never supply a pickup or terminal arrival',()=>{
  const extra=[
    {t:direct('otherLine',at),route:'1'},
    {t:{...direct('otherOperator',at),agency:'Other'}},
    {t:direct('otherFriday',at),newDate:'2026-12-18'},
    {t:terminal('otherTerminal',at),oldDate:'2026-07-24'},
  ]
  assert.deepEqual(held(report([direct('next',at+60)],{extra})),absent)
  assert.equal(held(report([terminal('end',at-60)],{extra})),null)
})

test('an estimated or missing intermediate time blocks absence precisely when its bounds overlap',()=>{
  for (const missing of [false,true]) {
    for (const [start,end,overlap] of [[-90,-1,false],[-90,0,true],[1,59,true],[59,90,true],[60,90,false]]) {
      const via=trip('uncertain',['d',at+start],['a',at+end],['c',at+end])
      if (missing) via.calls[1][1]=via.calls[1][2]=null
      else via.calls[1][5]=false
      assert.deepEqual(held(report([direct('earlier',at-600),via])),overlap ? null : absent)
    }
  }
})

test('duplicate pickups, loops and a forbidden pickup at any second of the minute require review',()=>{
  const restricted=direct('restricted',at+59)
  restricted.calls[0][3]=false
  const loop=trip('loop',['a',at+59],['d',at+150],['a',at+240],['c',at+600])
  assert.equal(held(report([direct('earlier',at-60),restricted])),null)
  assert.equal(held(report([direct('a',at),direct('b',at+59)])),null)
  assert.equal(held(report([loop])),null)
  assert.equal(held(report([direct('new',at)],{before:[...split(),direct('extra',at+5)]})),null)
})

test('an unresolved duplicate or conflict cannot supply an apparently unique pickup',()=>{
  for (const conflict of [false,true]) {
    const a=trip('a',['d',at-300],['a',at],['c',at+600])
    const b=trip('b',['d',at-300],[conflict?'e':'a',at],['c',at+600])
    const review={kind:conflict?'conflict':'duplicate',conflict:conflict?{side:'after',index:1}:null,
      entries:[['a','duplicate'],['b','duplicate']]}
    assert.equal(held(report([direct('other',at+60),a,b],{review})),null)
  }
})

test('whole-trip ambiguity with genuine candidates still allows a unique boarding-stop minute',()=>{
  const review={kind:'ambiguous',entries:[
    ['incoming','uncertain_match',['new','later']],
    ['new','uncertain_match',['incoming']],['later','uncertain_match',['incoming']],
  ]}
  const data=report([direct('new',at),direct('later',at+600)],{review})
  assert.deepEqual(held(data),listed)
  const isolated={kind:'ambiguous',entries:[['new','uncertain_match']]}
  assert.equal(held(report([direct('new',at),direct('later',at+600)],{review:isolated})),null)
})

test('missing coverage, unresolved identities and filtered or legacy reports give no evidence',()=>{
  const changed=direct('changed',at)
  changed.stopIds[0]='relocated'
  const coverage={kind:'coverage',counts:[2,2,2,0],
    entries:[['incoming','coverage_gap'],['onward','coverage_gap']]}
  for (const data of [report([],{review:coverage}),report([]),report([changed]),
    report([direct('new',at)],{board:query.from}),report([direct('new',at)],{legacy:true}),
    report([trip('noDestination',['a',at],['d',at+600])])]) {
    assert.equal(inspect(data).evidence,null)
  }
})

test('direct decisions, an after-only split and ambiguous or inexact handoffs stay outside the diagnostic',()=>{
  const before=[direct('old',at)]
  for (const [after,reason] of [[split(),'split'],[[direct('new',at)],'retained'],[[direct('new',at+60)],'absent']]) {
    const outcome=inspect(report(after,{before}))
    assert.equal(outcome.result.reason,reason)
    assert.equal(outcome.evidence,null)
  }
  const extra=trip('branch',['b',at+600],['d',at+900])
  const delayed=trip('late',['b',at+601],['c',at+900])
  for (const old of [[...split(),extra],[split()[0],delayed]]) {
    const outcome=inspect(report([direct('new',at)],{before:old}))
    assert.equal(outcome.result.reason,'partial')
    assert.equal(outcome.evidence,null)
  }
})
