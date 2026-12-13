import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {checkBoarding} from '../src/boarding.ts'
import {loopBoarding} from '../src/loopBoarding.ts'
import {parseReport} from '../src/report.ts'

const scope = {agency:'Example Transit', route:'Circle', oldDate:'2026-11-20', newDate:'2026-12-04'}
const at = 7 * 3600
const query = {...scope, from:'Station', to:'School', at}

function trip(id, t=at) {
  return {
    id, agency:scope.agency, direction:'', headsign:'Station', from:'Station', to:'Station',
    stopIds:['a','b','c','d','a'], time:t, arrival:t+300,
    calls:[
      ['Station', t, t, true, false, true],
      ['Park', t, t, true, true, true],
      ['School', t+120, t+180, true, true, true],
      ['Library', t+240, t+240, true, true, true],
      ['Station', t+300, t+300, false, true, true],
    ],
  }
}

function row(id, t=at) {
  const {route, oldDate, newDate} = scope
  return {route, oldDate, newDate, kind:'unchanged', reason:'same_stops', alternatives:[],
    before:trip('old'+id, t), after:trip('new'+id, t)}
}
function report(rows, cases=[], through=[]) {
  const counts = {}
  for (const {kind} of rows) counts[kind] = (counts[kind] ?? 0)+1
  const coverage = ['2026-11-01','2026-12-31']
  return parseReport({
    format:'did-my-bus-move/1', source:'synthetic', hashes:['a'.repeat(64), 'b'.repeat(64)],
    board:null, pairs:[[scope.oldDate, scope.newDate]], counts, rows, through,
    quality:{versions:['2026-11-19','2026-12-03'], coverage:[coverage,coverage], cases},
  })
}

function retained(answer, pickup, dropoff, arrival) {
  assert.equal(answer.decision,'quiet')
  assert.equal(answer.reason,'retained')
  assert.deepEqual(answer.loop,{pickup,dropoff,total:5,arrival})
  assert.equal(answer.anchors,1)
  assert.equal(answer.sameMinute,1)
  assert.equal(answer.earlier,null)
  assert.equal(answer.later,null)
  assert.equal(answer.split,null)
  assert.equal(answer.through,undefined)
}

function unresolved(answer) {
  assert.ok(['held','missing'].includes(answer.decision),JSON.stringify(answer))
  assert.equal(answer.loop,undefined)
  assert.equal(answer.earlier,null)
  assert.equal(answer.later,null)
}

test('loop positions come from the requested identifiers, access and positive journey time', () => {
  const t = trip('t',25*3600)
  assert.deepEqual(loopBoarding(t,'a','c'),{pickup:0,dropoff:2})
  assert.deepEqual(loopBoarding(t,'c','a'),{pickup:2,dropoff:4})
  assert.deepEqual(loopBoarding(t,'b','a'),{pickup:1,dropoff:4})
  for (const [from,to] of [['a','a'],['a','b'],['b','c'],['c','b'],['a','x'],['x','a']]) {
    assert.equal(loopBoarding(t,from,to),undefined)
  }
  t.calls[3][2] = t.arrival
  assert.equal(loopBoarding(t,'d','a'),undefined)
})

test('every access and timing flag matters, including calls outside the requested leg', () => {
  for (let i=0;i<5;i++) {
    for (let j=1;j<=5;j++) {
      const t = trip('t')
      t.calls[i][j] = j<3 ? null : !t.calls[i][j]
      assert.equal(loopBoarding(t,'a','c'),undefined)
      assert.equal(loopBoarding(t,'c','a'),undefined)
    }
  }
})

test('reject partial circuits, extra laps, repeated names and invalid service-day clocks', () => {
  for (const change of [
    t=>delete t.stopIds,
    t=>t.stopIds.pop(),
    t=>t.stopIds[1]=' ',
    t=>t.stopIds[1]='b ',
    t=>t.stopIds[1]='a',
    t=>t.stopIds[3]='c',
    t=>t.stopIds[4]='x',
    t=>t.calls[3][0]='  PARK ',
    t=>t.calls[4][0]='Other',
    t=>t.to='Other',
    t=>t.time++,
    t=>t.arrival++,
    t=>t.calls[0][1]-=60,
    t=>t.calls[4][2]+=60,
    t=>t.calls[2][1]=at-60,
    t=>t.calls[2][2]=at+60,
    t=>t.calls[2][2]=at+150,
    t=>t.calls[2][2]=at+120.5,
    t=>t.calls[3][1]=Number.NaN,
    t=>t.calls[3][2]=360000,
  ]) {
    const t = trip('t')
    change(t)
    assert.equal(loopBoarding(t,'a','c'),undefined,String(change))
    assert.equal(loopBoarding(t,'c','a'),undefined,String(change))
  }
})

test('adjacent laps never join at the terminal, even with simultaneous departures and arrivals', () => {
  const rows = [row('1',at-300),row('2'),row('3',at+300)]
  for (const order of [rows,rows.toReversed()]) {
    const r = report(order)
    const outward = checkBoarding(r,query)
    retained(outward,0,2,at+120)
    assert.equal(outward.oldId,'old2')
    assert.equal(outward.newId,'new2')
    retained(checkBoarding(r,{...query,from:'School',to:'Station',at:at+180}),2,4,at+300)
    unresolved(checkBoarding(r,{...query,at:at+600}))
    unresolved(checkBoarding(r,{...query,to:'Park'}))
    unresolved(checkBoarding(r,query,'pre-north'))
  }
})

test('a later or missing counterpart, unpaired rows and duplicate departures never imply a warning', () => {
  const old = {...row('1'),after:null,kind:'removed',reason:'unpaired'}
  const added = {...row('2'),before:null,kind:'added',reason:'unpaired'}
  const shifted = {...row('3'),after:trip('shifted',at+60),kind:'later'}
  for (const rows of [[old],[added],[old,added],[shifted],[row('4'),row('5')],[row('4'),added],[old,row('5')]]) {
    const r = report([...rows,row('later',at+300)])
    unresolved(checkBoarding(r,query))
    unresolved(checkBoarding(r,{...query,from:'School',to:'Station',at:at+180}))
  }
})

test('a matching minute cannot override different stops, times, roles or unresolved quality', () => {
  for (const [kind,change] of [
    ['unchanged',t=>t.stopIds[2]='x'],
    ['unchanged',t=>t.stopIds[1]='x'],
    ['unchanged',t=>t.stopIds[4]='x'],
    ['unchanged',t=>t.direction='1'],
    ['unchanged',t=>t.headsign='A different terminal'],
    ['changed',t=>t.calls[2][1]-=60],
    ['changed',t=>t.calls[3][5]=false],
    ['changed',t=>t.calls[4][3]=true],
  ]) {
    const pair = {...row('1'),kind}
    change(pair.after)
    unresolved(checkBoarding(report([pair]),query))
  }
  const issue = {...scope, id:'c1', rows:[0], conflict:null, counts:null, notice:null}
  const reviewed = {...row('1'),kind:'review'}
  for (const [kind,reason] of [['timing','unreliable_time'],['ambiguous','repeated_stop']]) {
    unresolved(checkBoarding(report([{...reviewed,reason}],[{...issue,kind}]),query))
  }
})

test('a competing short turn or a through path at the same time leaves the loop unresolved', () => {
  const left = row('L'), right = row('R')
  for (const side of ['before','after']) {
    const l=left[side], r=right[side]
    l.calls=l.calls.slice(0,2)
    l.calls[1]=['Park', at+60, at+60, false, true, true]
    l.stopIds=l.stopIds.slice(0,2)
    l.to=l.headsign='Park'
    l.arrival=at+60
    r.calls=r.calls.slice(1)
    r.calls[0]=['Park', at+60, at+60, true, false, true]
    r.stopIds=r.stopIds.slice(1)
    r.from='Park'
    r.time=at+60
  }
  const links = ['before','after'].map(side=>({
    ...scope, side, incoming:left[side].id, outgoing:right[side].id, stopId:'b',
  }))
  unresolved(checkBoarding(report([row('1'),left]),query))
  unresolved(checkBoarding(report([row('1'),left,right],[],links),query))
})

test('all trips in the requested scope must be consistent, including other departure times', () => {
  const other = row('2', at+300)
  other.before.stopIds[3]=other.after.stopIds[3]='other'
  unresolved(checkBoarding(report([row('1'),other]),query))
  const notice = {...scope, id:'n1', kind:'notice', rows:[], conflict:null, counts:null,
    notice:{stop:'Station',previous:'07:00',time:'07:01',url:'https://www.blekingetrafiken.se/example'}}
  unresolved(checkBoarding(report([row('1')],[notice]),query))
  other.route='Another line'
  retained(checkBoarding(report([row('1'),other],[{...notice,route:other.route}]),query),0,2,at+120)
  other.route=scope.route
  other.before.agency=other.after.agency='Another agency'
  retained(checkBoarding(report([row('1'),other]),query),0,2,at+120)
})

test('two overlapping laps with the same intermediate boarding time stay unresolved', () => {
  const other = row('2',at+60)
  other.before.calls[2][2]=other.after.calls[2][2]=at+180
  const back = {...query,from:'School',to:'Station',at:at+180}
  unresolved(checkBoarding(report([row('1'),other]),back))
})

test('a different direction, headsign or seconds hidden by the printed clock invalidates the circuit', () => {
  for (const [field,value] of [['direction','1'],['headsign','Other']]) {
    const other = row('2',at+300)
    other.before[field]=other.after[field]=value
    unresolved(checkBoarding(report([row('1'),other]),query))
    unresolved(checkBoarding(report([other,row('1')]),query))
  }
  unresolved(checkBoarding(report([row('1'),row('2',at+30)]),query))
  unresolved(checkBoarding(report([row('1',at+30)]),{...query,at:at+30}))
})

const study = file => JSON.parse(readFileSync(new URL('../validation/independent/'+file,import.meta.url),'utf8'))
function seconds(time) {
  const [h,m] = time.split(':').map(Number)
  return h*3600+m*60
}

test('line 9 matches both legs of all 128 printed columns, including the 22 original holds', () => {
  // Regenerate from the two offline archives. The ignored web reports may
  // not exist yet when the unit suite runs on a clean checkout.
  const comparison = execFileSync('python',['-X','utf8','-c',`
import json
from datetime import date
from pathlib import Path
from engine.report import compare_feeds
p=Path('validation/independent/fixtures')
report=compare_feeds(p/'blekinge-20261119.zip', p/'blekinge-20261203.zip',
                     [(date(2026,11,20),date(2026,12,4))], routes={'9'}, agency='Blekingetrafiken')
print(json.dumps(report))
`],{cwd:new URL('../',import.meta.url),encoding:'utf8'})
  const r = parseReport(JSON.parse(comparison))
  const baseline = study('result.json')
  assert.deepEqual(r.hashes,[baseline.fixtures['20261119'],baseline.fixtures['20261203']])
  assert.deepEqual(r.counts,{unchanged:128})
  const grid = study('printed.json').grids['9']
  const columns = grid.friday.forward.flatMap(table=>table.columns)
  assert.equal(columns.length,128)
  const questions = new Map()
  const line = {...scope, route:'9', agency:'Blekingetrafiken'}
  for (const column of columns) {
    const clock = column.split(' ')
    const pair = r.rows.find(row=>row.before.time===seconds(clock[0]))
    for (const i of [0,1]) {
      const q = {...line,from:grid.stops[i],to:grid.stops[i+1],at:seconds(clock[i])}
      const answer = checkBoarding(r,q)
      retained(answer,i*2,i*2+2,seconds(clock[i+1]))
      assert.deepEqual([answer.oldId,answer.newId],[pair.before.id,pair.after.id])
      questions.set(clock[i],{q,answer})
    }
  }
  assert.equal(questions.size,256)
  const sample = baseline.independentControl.cases.filter(c=>c.route==='9')
  assert.equal(sample.length,22)
  for (const c of sample) {
    assert.deepEqual([c.decision,c.reason,c.retained],['held','repeated',true])
    const {q,answer} = questions.get(c.before)
    assert.deepEqual([q.from,q.to,answer.originId,answer.destinationId],
      [c.from,c.to,c.originId,c.destinationId])
    assert.deepEqual(checkBoarding({...r,rows:r.rows.toReversed()},q),answer)
  }
})
