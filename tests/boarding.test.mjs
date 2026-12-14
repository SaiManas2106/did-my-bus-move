import test from 'node:test'
import assert from 'node:assert/strict'
import {checkBoarding} from '../src/boarding.ts'
import {checkedAdvice} from '../src/sourceAgreement.ts'
import {parseReport} from '../src/report.ts'

// Synthetic intermediate boarding. The vehicle arrives one minute before departure.
const at = 7 * 3600 + 20 * 60
const scope = {route:'5', agency:'Blekingetrafiken', oldDate:'2026-07-31', newDate:'2026-08-14'}
const query = {...scope, from:'Karlskrona centrum', to:'Nättraby hörnet', at}

function side(id, calls, stopIds) {
  return {
    id, agency:scope.agency, direction:'', headsign:calls.at(-1)[0], calls, stopIds,
    from:calls[0][0], to:calls.at(-1)[0], time:calls[0][2], arrival:calls.at(-1)[1],
  }
}

function trip(id, t = at) {
  return side(id, [
    ['Varvet', t-540, t-540, true, false, true],
    [query.from, t-60, t, true, false, true],
    ['Nättraby Dalby', t+900, t+900, true, true, true],
    [query.to, t+1320, t+1320, false, true, true],
    ['Skillingenäs', t+1560, t+1560, false, true, true],
  ], ['v','k','d','n','s'])
}

function row(before, after, kind, reason, alternatives = []) {
  const {route, oldDate, newDate} = scope
  kind ??= !before ? 'added' : !after ? 'removed' :
    before.time === after.time ? 'unchanged' : before.time < after.time ? 'later' : 'earlier'
  reason ??= kind === 'stop_pattern' ? 'shared_stops' : before && after ? 'same_stops' : 'unpaired'
  return {route, oldDate, newDate, before, after, kind, reason, alternatives}
}

function report(rows, review) {
  const counts = {}
  const pairs = new Map()
  for (const {kind, oldDate, newDate} of rows) {
    counts[kind] = (counts[kind] ?? 0) + 1
    pairs.set(oldDate + '/' + newDate, [oldDate, newDate])
  }
  const cases = review ? [{...scope, id:'c1', conflict:null, counts:null, notice:null, ...review}] : []
  return parseReport({
    format:'did-my-bus-move/1', source:'synthetic', hashes:['a'.repeat(64), 'b'.repeat(64)],
    board:null, pairs:[...pairs.values()], counts, rows,
    quality:{versions:['2026-07-24','2026-08-07'], coverage:[
      ['2026-07-01','2026-08-31'], ['2026-07-01','2026-08-31'],
    ], cases},
  })
}

function undecided(result) {
  assert.ok(['held','missing'].includes(result.decision), JSON.stringify(result))
  assert.ok(result.reason)
}

test('a different second in the same printed minute cannot trigger a warning',()=>{
  for(const [old,later] of [[at,at+1],[at,at+59],[at+42,at+1]]) {
    const data=report([row(trip('old',old),trip('later',later))])
    const result=checkBoarding(data,{...query,at:old})
    assert.equal(result.decision,'held')
    assert.equal(result.reason,'uncertain')
  }
})

test('an untimed or estimated boarding anywhere in the displayed minute blocks an absence warning',()=>{
  for (const [low,high,old,decision] of [
    [1,59,0,'held'],[59,90,0,'held'],[-30,0,42,'held'],[9,9,59,'held'],
    [-60,-1,42,'warn'],[60,90,0,'warn'],
  ]) for(const estimate of [false,true]) {
    const t=trip('unknown')
    t.time=t.calls[0][1]=t.calls[0][2]=at+low
    t.calls[1][1]=t.calls[1][2]=estimate?at+high:null
    t.calls[1][5]=false
    t.calls[2][1]=t.calls[2][2]=at+high
    const rows=[row(trip('old',at+old),trip('later',at+600)),row(null,t)]
    for(const ordered of [rows,rows.toReversed()]) {
      const result=checkBoarding(report(ordered),{...query,at:at+old})
      assert.equal(result.decision,decision)
      assert.equal(result.reason,decision==='held'?'uncertain':'absent')
    }
  }
})

test('even a one-minute change at the boarding stop matters', () => {
  const later = checkBoarding(report([row(trip('old'), trip('new', at+60))]), query)
  assert.equal(later.decision, 'warn')
  assert.equal(later.earlier, null)
  assert.equal(later.later, at+60)
  const earlier = checkBoarding(report([row(trip('old'), trip('new', at-60))]), query)
  assert.equal(earlier.decision, 'warn')
  assert.equal(earlier.earlier, at-60)
  assert.equal(earlier.later, null)
})

test('the nearest earlier and later options are independent of row order or trip ID', () => {
  const rows = [
    row(trip('old'), null), row(null, trip('old', at-1500)), row(null, trip('x', at+300)),
    row(null, trip('y', at+900)), row(null, trip('z', at-120)),
  ]
  for (const order of [rows, rows.toReversed()]) {
    const result = checkBoarding(report(order), query)
    assert.equal(result.decision, 'warn')
    assert.equal(result.earlier, at-120)
    assert.equal(result.later, at+300)
  }
})

test('a different direct trip still covers the minute despite an earlier whole-trip match', () => {
  const matched = row(trip('old'), trip('earlier', at-120))
  const extra = trip('extra')
  extra.calls[1][0] = ' KARLSKRONA  centrum '
  extra.calls[3][0] = 'Na\u0308ttraby ho\u0308rnet'
  const result = checkBoarding(report([matched, row(null, extra)]), query)
  assert.equal(result.decision, 'quiet')
})

test('a detour or a changed arrival does not by itself change the boarding minute', () => {
  for (const shift of [0, 60]) {
    const next = trip('new')
    next.calls.splice(1, 0, ['Torget', at-300, at-300, true, true, true])
    next.stopIds.splice(1, 0, 't')
    next.calls[2][2] += shift
    next.calls[4][1] += 120
    next.calls[4][2] += 120
    const result = checkBoarding(report([row(trip('old'), next, 'stop_pattern')]), query)
    assert.equal(result.decision, shift ? 'warn' : 'quiet')
  }
})

test('uncertain whole-trip pairing still permits a clear stop-pair decision', () => {
  for (const shift of [0, 60]) {
    const rows = [
      row(trip('old'), null, 'review', 'uncertain_match', ['a','b']),
      row(null, trip('a', at+shift), 'review', 'uncertain_match', ['old']),
      row(null, trip('b', at-180), 'review', 'uncertain_match', ['old']),
    ]
    const result = checkBoarding(report(rows, {kind:'ambiguous', rows:[0,1,2]}), query)
    assert.equal(result.decision, shift ? 'warn' : 'quiet')
  }
})

test('other agencies, lines and pairs of dates cannot preserve the minute', () => {
  const rows = [
    row(trip('old'), trip('new', at+60)),
    {...row(null, trip('line')), route:'15'},
    {...row(null, trip('dates')), oldDate:'2026-07-24', newDate:'2026-08-07'},
    row(null, {...trip('operator'), agency:'Other'}),
  ]
  assert.equal(checkBoarding(report(rows), query).decision, 'warn')
  for (const q of [{route:'2'}, {agency:'Other'}, {newDate:'2026-08-21'}, {oldDate:'2026-07-24'}]) {
    undecided(checkBoarding(report(rows), {...query, ...q}))
  }
})

test('service hours over 24 never wrap to the morning of the same service day', () => {
  const night = 26 * 3600 + 34 * 60
  const rows = [
    row(trip('old', night), trip('new', night+60)),
    row(trip('morning', night-86400), trip('early', night-86400)),
  ]
  const result = checkBoarding(report(rows), {...query, at:night})
  assert.equal(result.decision, 'warn')
  assert.equal(result.later, night+60)
  assert.equal(result.earlier, null)
})

test('the two-hour window is inclusive and remote service alone cannot support a warning', () => {
  for (const sign of [-1, 1]) {
    const rows = [row(trip('old'), null), row(null, trip('new', at+sign*7200))]
    assert.equal(checkBoarding(report(rows), query).decision, 'warn')
    rows[1] = row(null, trip('far', at+sign*7260))
    undecided(checkBoarding(report(rows), query))
  }
})

test('a nearby old boarding or its arrival time never substitutes for the requested departure', () => {
  for (const delta of [-60, 1, 60]) {
    const data = report([row(trip('different', at+delta), trip('new', at+120))])
    undecided(checkBoarding(data, query))
  }
})

test('a filtered report, an absent side or a coverage gap cannot support a decision', () => {
  const full = report([row(trip('old'), trip('new', at+60))])
  undecided(checkBoarding(parseReport({...full, board:query.from}), query))
  const legacy = structuredClone(full)
  delete legacy.quality
  delete legacy.rows[0].before.stopIds
  delete legacy.rows[0].after.stopIds
  undecided(checkBoarding(parseReport(legacy), query))
  undecided(checkBoarding(report([row(trip('old'), null)]), query))
  undecided(checkBoarding(report([row(null, trip('new'))]), query))
  const gap = report([row(trip('old'), null, 'review', 'coverage_gap')],
    {kind:'coverage', rows:[0], counts:[1,1,1,0]})
  undecided(checkBoarding(gap, query))
})

test('a later departure in the opposite direction cannot serve the requested stop pair', () => {
  const reverse = trip('reverse', at+60)
  reverse.calls[1][0] = query.to
  reverse.calls[3][0] = query.from
  reverse.calls[1][4] = reverse.calls[3][3] = true
  reverse.stopIds[1] = 'n'
  reverse.stopIds[3] = 'k'
  undecided(checkBoarding(report([row(trip('old'), null), row(null, reverse)]), query))
})

// Same boarding second in the old schedule. Direction labels and headsigns
// deliberately agree, so only the actual call sequence can resolve the pair.
function collision(shift=60) {
  const reverse=trip('reverse',at-1320)
  reverse.calls[1][0]=query.to
  reverse.calls[1][4]=true
  reverse.calls[3][0]=query.from
  reverse.calls[3][3]=true
  reverse.stopIds[1]='n'
  reverse.stopIds[3]='k'
  return [row(trip('forward'),trip('other',at+shift)),row(reverse,null)]
}

test('one direct record and one verified opposite record resolve in either row order',()=>{
  for (const shift of [-120,0,60]) {
    const rows=collision(shift)
    if (shift) {
      const original=checkBoarding(report(rows),query,'pre-direction')
      assert.equal(original.decision,'held')
      assert.equal(original.reason,'partial')
    }
    for (const order of [rows,rows.toReversed()]) {
      const result=checkBoarding(report(order),query)
      assert.equal(result.decision,shift?'warn':'quiet')
      assert.equal(result.earlier,shift<0?at+shift:null)
      assert.equal(result.later,shift>0?at+shift:null)
      assert.equal(result.oldId,'forward')
      assert.equal(result.anchors,1)
      assert.deepEqual(result.opposite,{towards:'forward',alreadyPassed:'reverse',reachesAt:at+1320,passedAt:at-1320})
    }
  }
})

test('a missing, restricted, approximate or simultaneous reverse stop cannot prove direction',()=>{
  for (const [i,k,v] of [[1,1,null],[1,2,null],[1,3,false],[1,4,false],[1,5,false],
    [3,1,null],[3,3,false],[3,4,false],[3,5,false],[4,5,false]]) {
    const rows=collision()
    rows[1].before.calls[i][k]=v
    const result=checkBoarding(report(rows),query)
    assert.equal(result.decision,'held')
    assert.equal(result.opposite,undefined)
  }
  const rows=collision()
  for (const i of [1,2]) rows[1].before.calls[i][1]=rows[1].before.calls[i][2]=at
  assert.equal(checkBoarding(report(rows),query).decision,'held')
})

test('a loop, another reverse record or an absent destination keeps the old hold',()=>{
  for (const i of [0,1]) {
    const rows=collision()
    const t=rows[i].before
    t.calls.splice(3,0,[...t.calls[2]])
    t.stopIds.splice(3,0,t.stopIds[2])
    if (!i) rows[0]=row(t,rows[0].after,'stop_pattern')
    assert.equal(checkBoarding(report(rows),query).decision,'held')
  }
  const rows=collision()
  const t=structuredClone(rows[1].before)
  t.id='third'
  assert.equal(checkBoarding(report([...rows,row(t,null)]),query).reason,'multiple')
  rows[1].before.stopIds[1]='different'
  rows[1].before.calls[1][0]='Elsewhere'
  assert.equal(checkBoarding(report(rows),query).reason,'partial')
})

test('a coincident handoff or a linked onward leg keeps the reverse trip under review',()=>{
  for (const wait of [0,120]) {
    const rows=collision()
    const onward=trip('returns',at+780+wait)
    onward.calls[0][0]=onward.from='Skillingenäs'
    onward.stopIds[0]='s'
    onward.calls[4][0]=onward.to='End'
    onward.stopIds[4]='end'
    const data=report([...rows,row(onward,null)])
    if (wait) data.through=[{...scope,side:'before',incoming:'reverse',outgoing:'returns',stopId:'s'}]
    const result=checkBoarding(parseReport(data),query)
    assert.equal(result.decision,'held')
    assert.equal(result.opposite,undefined)
  }
})

test('an opposite trip by itself cannot establish a changed minute on either date',()=>{
  const [direct,reverse]=collision()
  const after=row(null,reverse.before)
  const noAnchor=checkBoarding(report([reverse,row(null,direct.after)]),query)
  const noLaterProof=checkBoarding(report([direct,after]),query)
  assert.equal(noAnchor.decision,'held')
  assert.equal(noLaterProof.decision,'held')
})

test('changed stop identities block both a warning and a quiet decision', () => {
  for (const index of [1,3]) for (const shift of [0,60]) {
    const next = trip('new', at+shift)
    next.stopIds[index] += '-other'
    undecided(checkBoarding(report([row(trip('old'), next)]), query))
  }
})

test('old and new repeated endpoints or multiple direct records at the minute are ambiguous', () => {
  for (const side of ['before','after']) {
    for (const name of [query.from, query.to]) {
      const pair = row(trip('old'), trip('new'), 'stop_pattern')
      pair[side].calls[2][0] = name
      undecided(checkBoarding(report([pair]), query))
    }
    const other = trip('other')
    other.from = other.calls[0][0] = 'Torget'
    other.stopIds[0] = 't'
    const extra = side === 'before' ? row(other, null) : row(null, other)
    undecided(checkBoarding(report([row(trip('old'), trip('new')), extra]), query))
  }
})

test('an estimated time on a loop can straddle the requested departure', () => {
  const loop = trip('loop', at+60)
  loop.calls[1][5] = false
  loop.calls.splice(2, 0, ['Torget', at+300, at+300, true, true, true],
    [query.from, at+540, at+540, true, true, true])
  loop.stopIds.splice(2, 0, 't', 'k')
  const rows = [row(trip('old'), trip('later', at+120)), row(null, loop)]
  undecided(checkBoarding(report(rows), query))
})

test('inexact, missing or forbidden calls at the old minute must not imply a change', () => {
  for (const [index, field, value] of [
    [1,3,false], [3,4,false], [1,5,false], [3,5,false], [1,2,null], [3,1,null],
  ]) {
    const uncertain = trip('uncertain')
    uncertain.calls[index][field] = value
    const old = report([row(uncertain, trip('new', at+60), 'stop_pattern')])
    undecided(checkBoarding(old, query))
    const next = report([row(trip('old'), uncertain, 'stop_pattern'), row(null, trip('later', at+60))])
    undecided(checkBoarding(next, query))
  }
})

test('an engine timing review cannot serve as the only evidence of a change', () => {
  const uncertain = trip('uncertain', at+60)
  uncertain.calls[0][5] = false
  const rows = [row(trip('old'), null), row(null, uncertain, 'review', 'unreliable_time')]
  undecided(checkBoarding(report(rows, {kind:'timing', rows:[1]}), query))
})

test('conflicting or duplicate records cannot turn into a warning', () => {
  for (const conflict of [false,true]) {
    const other = trip('b', at+60)
    if (conflict) other.calls[2][0] = 'Torget'
    const rows = [
      row(trip('old'), null, 'review', 'uncertain_match', ['a','b']),
      row(null, trip('a', at+60), 'review', 'duplicate', ['old']),
      row(null, other, 'review', 'duplicate', ['old']),
    ]
    const evidence = {kind:conflict ? 'conflict' : 'duplicate', rows:[0,1,2],
      conflict:conflict ? {side:'after', index:2} : null}
    undecided(checkBoarding(report(rows, evidence), query))
  }
})

function splitTrips() {
  const {calls, stopIds} = trip('pattern')
  const first = side('leg1', calls.slice(0,3), stopIds.slice(0,3))
  const second = side('leg2', structuredClone(calls.slice(2)), stopIds.slice(2))
  first.calls[2][3] = false
  second.calls[0][4] = false
  return {first, second}
}

function through(side='after',delay=0) {
  const {first,second}=splitTrips()
  first.calls.at(-1)[4]=false
  second.calls[0][3]=false
  second.time+=delay
  second.arrival+=delay
  for (const call of second.calls) {call[1]+=delay;call[2]+=delay}
  const data=report(side==='after' ? [row(trip('old'),null),row(null,first),row(null,second)]
    : [row(first,null),row(second,null),row(null,trip('next',at+120))])
  data.through=[{...scope,side,incoming:'leg1',outgoing:'leg2',stopId:'d'}]
  return data
}

function circuit(file) {
  const {first,second}=splitTrips()
  second.stopIds.splice(2,0,'d','k')
  second.calls.splice(2,0,
    [first.to,at+1320,at+1320,true,true,true],
    [query.from,at+1440,at+1440,true,true,true])
  const data=report(file==='after' ? [row(trip('old'),null),row(null,first),row(null,second)]
    : [row(first,null),row(second,null),row(null,trip('next',at+120))])
  data.through=[{...scope,side:file,incoming:first.id,outgoing:second.id,stopId:'d'}]
  return {data,first,second}
}

test('a type 4 circuit can reach the requested stop before revisiting its junction',()=>{
  for (const file of ['before','after']) {
    const {data}=circuit(file)
    const result=checkBoarding(parseReport(data),query)
    assert.equal(result.decision,file==='after'?'quiet':'warn')
    assert.deepEqual(result.through,[{side:file,incoming:'leg1',outgoing:'leg2',
      stop:'Nättraby Dalby',at:at+900,onward:at+900,boarding:at}])
    delete data.through
    undecided(checkBoarding(parseReport(data),query))
  }
})

test('a timed loop cannot justify continuing beyond the junction or through an uncertain stop',()=>{
  for (const file of ['before','after']) {
    for (const edit of [
      t=>{t.calls[0][4]=true},t=>{t.calls[0][3]=false},t=>{t.calls[1][5]=false},
      t=>{t.calls[2][5]=false},t=>{t.stopIds[3]='d'},t=>{t.calls[2][0]='Another station'},
      t=>{t.calls[2][1]=t.calls[2][2]=at+900},
    ]) {
      const {data,second}=circuit(file)
      edit(second)
      assert.throws(()=>parseReport(data))
    }
    const {data,second}=circuit(file)
    undecided(checkBoarding(parseReport(data),{...query,to:second.to}))
    second.calls[1][4]=false
    undecided(checkBoarding(parseReport(data),query))
    const {data:back,second:loop}=circuit(file)
    ;[loop.calls[1][0],loop.calls[3][0]]=[loop.calls[3][0],loop.calls[1][0]]
    ;[loop.stopIds[1],loop.stopIds[3]]=[loop.stopIds[3],loop.stopIds[1]]
    undecided(checkBoarding(parseReport(back),query))
  }
})

test('a validated through ride can retain or change a departure even without permission to reboard',()=>{
  for (const delay of [0,600,1800]) {
    const later=checkBoarding(parseReport(through('after',delay)),query)
    assert.equal(later.decision,'quiet')
    assert.equal(later.sameMinute,1)
    assert.equal(later.newId,'leg1')
    assert.deepEqual(later.through,[{side:'after',incoming:'leg1',outgoing:'leg2',
      stop:'Nättraby Dalby',at:at+900,onward:at+900+delay,boarding:at}])
    const first=checkBoarding(parseReport(through('before',delay)),query)
    assert.equal(first.decision,'warn')
    assert.equal(first.later,at+120)
    assert.equal(first.through[0].side,'before')
  }
})

test('an imported link must be unique, scoped, unfiltered and backed by plausible dated trip records',()=>{
  for (const edit of [
    {agency:'Another agency'}, {oldDate:'2025-01-01'}, {newDate:'2024-01-01'}, {stopId:'k'},
    {side:'before'}, {route:'154'}, {incoming:'leg2'}, {outgoing:'unknown'}, {transfer_type:5}
  ]) {
    const data=through()
    Object.assign(data.through[0],edit)
    assert.throws(()=>parseReport(data))
  }
  for (const edit of [
    d=>d.through.push({...d.through[0]}), d=>delete d.quality, d=>d.board=query.from,
    d=>d.rows[1].after.calls.at(-1)[5]=false, d=>d.rows[2].after.calls[0][5]=false,
    d=>d.rows[2].after.stopIds[1]='d', d=>d.rows[2].after.stopIds[0]='new-boundary',
    d=>d.rows[1].after.calls.at(-1)[2]+=30,
    d=>{d.rows[2].after.from=d.rows[2].after.calls[0][0]='Different stop'}
  ]) {
    const data=through()
    edit(data)
    assert.throws(()=>parseReport(data))
  }
  for (const gap of [-60,1801]) assert.throws(()=>parseReport(through('after',gap)))
})

test('an in-seat link cannot override the final drop-off or ambiguity at the destination',()=>{
  for (const edit of [
    next=>next.calls[1][4]=false, next=>next.calls[1][5]=false,
    next=>next.stopIds[2]='n', next=>next.stopIds[2]='k'
  ]) {
    const data=through()
    edit(data.rows[2].after)
    undecided(checkBoarding(parseReport(data),query))
  }
})

test('imported through evidence cannot borrow a missing peer or a renamed boundary',()=>{
  const data=through()
  const other=trip('other',at+3600)
  other.calls[2][0]='Another place'
  data.rows.push(row(null,other))
  data.counts.added++
  assert.throws(()=>parseReport(data))
  for (const peers of [['missing'],['old'],['new','new']]) {
    const rows=[row(trip('old'),null,'review','uncertain_match',peers),row(null,trip('new'))]
    assert.throws(()=>report(rows,{kind:'ambiguous',rows:[0]}))
  }
})

function chain(file, middleCount=1, shift=0) {
  const {first,second}=splitTrips()
  first.calls.at(-1)[4]=false
  const parts=[first], links=[]
  const append=leg=>{
    links.push({...scope,side:file,incoming:parts.at(-1).id,outgoing:leg.id,stopId:leg.stopIds[0]})
    parts.push(leg)
  }
  for (let n=1;n<=middleCount;n++) {
    const previous=parts.at(-1)
    const t=previous.arrival+1
    append(side('m'+n,[[previous.to,t,t,false,false,true],['Junction '+n,t+1,t+1,false,false,true]],
      [previous.stopIds.at(-1),'j'+n]))
  }
  second.calls[0]=[parts.at(-1).to,at+1300,at+1300,false,false,true]
  second.from=second.calls[0][0]
  second.time=second.calls[0][2]
  second.stopIds[0]=parts.at(-1).stopIds.at(-1)
  append(second)
  for (const t of parts) {
    t.time+=shift
    t.arrival+=shift
    for (const call of t.calls) {call[1]+=shift;call[2]+=shift}
  }
  const data=report(file==='before'
    ? [...parts.map(t=>row(t,null)),row(null,trip('next',at+120))]
    : [row(trip('old'),null),...parts.map(t=>row(null,t))])
  data.through=links.reverse()
  return data
}

test('a complete in-seat chain uses every boundary in travel order, including for nearby options',()=>{
  for (const n of [1,2,64]) {
    for (const file of ['before','after']) {
      const data=chain(file,n)
      data.rows.reverse()
      const result=checkBoarding(parseReport(data),query)
      assert.equal(result.decision,file==='after'?'quiet':'warn')
      assert.equal(result.through.length,n+1)
      assert.deepEqual(result.through.map(x=>x.incoming),['leg1',...Array.from({length:n},(_,i)=>'m'+(i+1))])
      assert.equal(result.through.at(-1).outgoing,'leg2')
      assert.ok(result.through.every(x=>x.side===file && x.boarding===at))
    }
  }
  const later=checkBoarding(parseReport(chain('after',1,60)),query)
  assert.equal(later.decision,'warn')
  assert.equal(later.later,at+60)
  assert.deepEqual(later.through.map(x=>x.boarding),[at+60,at+60])
})

test('a broken chain, return to a junction or inaccessible last stop cannot imply a through ride',()=>{
  for (const file of ['before','after']) {
    for (const edit of [
      (data)=>data.through.splice(1,1),
      (data,last)=>last.stopIds[2]='k',
      (data,last)=>{last.stopIds[2]='d';last.to=last.calls[2][0]='Nättraby Dalby'},
      (data,last)=>last.calls[1][4]=false,
      (data,last)=>last.calls[1][5]=false,
    ]) {
      const data=chain(file,2)
      const last=data.rows.find(row=>row[file]?.id==='leg2')[file]
      edit(data,last)
      const result=checkBoarding(parseReport(data),query)
      undecided(result)
      assert.equal(result.through,undefined)
    }
    const ambiguous=chain(file,2)
    ambiguous.through.push({...ambiguous.through[1]})
    assert.throws(()=>parseReport(ambiguous))
  }
})

test('a same-second handoff at Dalby is not a verified through journey', () => {
  const {first, second} = splitTrips()
  const rows = [
    row(trip('old'), trip('later', at+60)), row(null, first), row(null, second),
  ]
  undecided(checkBoarding(report(rows), query))
  const splitOld = report([row(first, null), row(second, null), row(null, trip('new'))])
  undecided(checkBoarding(splitOld, query))
})

test('returning to the origin after the destination preserves the possible split for review', () => {
  const {first, second} = splitTrips()
  second.headsign = second.to = second.calls[2][0] = query.from
  second.stopIds[2] = 'k'
  const data = report([row(first, null), row(second, null), row(null, trip('new'))])
  const result = checkBoarding(data, query)
  undecided(result)
  assert.deepEqual(result.split, {
    side:'before', stop:'Nättraby Dalby', at:at+900, incoming:'leg1', outgoing:'leg2',
  })

  // Returning before the destination is a different journey.
  const other = splitTrips().second
  other.calls.splice(1, 0, [query.from, at+1080, at+1080, false, true, true])
  other.stopIds.splice(1, 0, 'k')
  const reversed = checkBoarding(report([row(first, null), row(other, null), row(null, trip('new'))]), query)
  undecided(reversed)
  assert.equal(reversed.split, null)
})

test('an uncertain first leg can hide a retained departure despite a later direct service', () => {
  for (const departure of [at, null]) {
    const {first, second} = splitTrips()
    first.calls[1][2] = departure
    first.calls[1][5] = false
    const rows = [row(trip('old'), trip('later', at+60)), row(null, first), row(null, second)]
    undecided(checkBoarding(report(rows), query))
  }
})

// Controlled synthetic changes. Keep two independent trips on either side of
// the 07:20 boarding, so removing one trip cannot masquerade as a missing feed.
test('controlled timetable scenarios: original boarding, retained controls and rider advice', async t => {
  const early = at - 1800, late = at + 1800
  const base = trip('original')
  const detour = trip('detour')
  detour.calls[2][0] = 'Torget'
  detour.stopIds[2] = 't'
  const skip = index => {
    const next = trip('skip')
    next.calls.splice(index, 1)
    next.stopIds.splice(index, 1)
    return row(base, next, 'stop_pattern')
  }
  const estimate = trip('estimate')
  estimate.calls[1][5] = false
  const unknown = trip('untimed')
  unknown.calls[1][1] = unknown.calls[1][2] = null
  unknown.calls[1][5] = false

  // Expected decisions come from the scenario, independent of trip matching.
  const cases = [
    ['cancelled trip with surrounding service', [row(base, null)], 'warn', 'absent', early, late],
    ['rescheduled five minutes earlier', [row(base, trip('shift', at-300))], 'warn', 'absent', at-300, late],
    ['rescheduled five minutes later', [row(base, trip('shift', at+300))], 'warn', 'absent', early, at+300],
    ['unchanged trip', [row(base, trip('original'))], 'quiet', 'retained', early, late],
    ['rerouted between the same endpoints', [row(base, detour, 'stop_pattern')], 'quiet', 'retained', early, late],
    ['rerouted past the boarding stop', [skip(1)], 'warn', 'absent', early, late],
    ['serves the origin but skips the destination', [skip(3)], 'held', 'partial', null, null],
    ['different trip covers the cancelled minute', [row(base, null), row(null, trip('replacement'))],
      'quiet', 'retained', early, late],
    ['another trip preserves the original minute after rescheduling',
      [row(base, trip('shift', at+300)), row(null, trip('replacement'))],
      'quiet', 'retained', early, at+300],
    ['same printed minute at a different second', [row(base, trip('offset', at+30))], 'held', 'uncertain', null, null],
    ['estimated boarding could cover the minute', [row(base, estimate, 'changed')], 'held', 'uncertain', null, null],
    ['untimed boarding could cover the minute', [row(base, unknown, 'changed')], 'held', 'uncertain', null, null],
  ]
  for (const [name, changes, decision, reason, earlier, later] of cases) {
    await t.test(name, () => {
      const rows = [
        row(trip('early', early), trip('early', early)),
        ...changes,
        row(trip('late', late), trip('late', late)),
      ]
      const outcomes = [rows, rows.toReversed()].map(order => {
        const data = report(order)
        return [early, at, late].map(minute => {
          const q = {...query, at:minute}
          const raw = checkBoarding(data, q)
          const advice = checkedAdvice(q, structuredClone(raw))
          for (const result of [raw, advice]) {
            if (minute === at) {
              assert.deepEqual([result.decision, result.reason, result.earlier, result.later],
                [decision, reason, earlier, later])
              if (decision === 'quiet') assert.equal(result.sameMinute, 1)
              if (decision === 'warn') assert.equal(result.sameMinute, 0)
            } else {
              assert.equal(result.decision, 'quiet', 'retained control must never warn')
              assert.equal(result.reason, 'retained')
            }
          }
          return {raw, advice}
        })
      })
      assert.deepEqual(outcomes[0], outcomes[1], 'row order must not affect evidence or advice')
    })
  }
})
