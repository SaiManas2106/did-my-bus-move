import test from 'node:test'
import assert from 'node:assert/strict'
import {checkBoarding} from '../src/boarding.ts'
import {parseReport} from '../src/report.ts'

// Synthetic departures. Only the stop identities and their order come from LINE5.md.
const dalby = ['Nättraby Dalby', '740011165']
const church = ['Nättraby kyrka', '740025541']
const city = ['Karlskrona centrum', '740023372']
const other = ['Torget', 't']
const path = [dalby, church, other, city]
const query = {
  agency:'Blekingetrafiken', route:'5', oldDate:'2026-07-31', newDate:'2026-08-14',
  from:'Dalby', to:city[0], at:11 * 3600 + 13 * 60,
}

// Keep the two editions unpaired. The alias must be grounded in the stops
// independently of trip IDs, the engine's counterpart, or a matching time.
function row(id, edition, stops, {scope = query, at = query.at} = {}) {
  const {agency, route, oldDate, newDate} = scope
  const calls = stops.map(([name], i) => {
    const time = at + i * 180
    return [name, time, time, i < stops.length-1, i > 0, true]
  })
  const trip = {
    id, agency, direction:'', headsign:stops.at(-1)[0], calls, stopIds:stops.map(s=>s[1]),
    from:calls[0][0], to:calls.at(-1)[0], time:at, arrival:calls.at(-1)[1],
  }
  return {
    route, oldDate, newDate, kind:edition === 'before' ? 'removed' : 'added',
    before:null, after:null, [edition]:trip, reason:'unpaired', alternatives:[],
  }
}

function report(rows) {
  const pairs = new Map()
  const counts = {}
  for (const {kind, oldDate, newDate} of rows) {
    counts[kind] = (counts[kind] ?? 0) + 1
    pairs.set(oldDate + '/' + newDate, [oldDate, newDate])
  }
  return parseReport({
    format:'did-my-bus-move/1', source:'synthetic', hashes:['1'.repeat(64), '2'.repeat(64)],
    board:null, rows, counts, pairs:[...pairs.values()],
    quality:{versions:[null,null], coverage:[[null,null],[null,null]], cases:[]},
  })
}

function pair(before = path, after = path, scope = query) {
  return [row('old','before',before,{scope}), row('new','after',after,{scope})]
}

function unresolved(rows, scope = query) {
  const result = checkBoarding(report(rows), scope)
  assert.ok(['held','missing'].includes(result.decision), JSON.stringify(result))
  assert.equal(result.earlier, null)
  assert.equal(result.later, null)
  return result
}

test('Dalby resolves with stable IDs and ordered calls despite a different departure minute', () => {
  const variant = [[' Na\u0308ttraby  DALBY ', dalby[1]], church, city]
  for (const shift of [0, 7 * 60]) {
    const rows = [
      row('inbound','before',path),
      row('revised','after',variant,{at:query.at+shift}),
    ]
    const result = checkBoarding(report(rows), {...query, from:' DALBY ', to:'Karlskrona  Centrum'})
    assert.equal(result.mapping, dalby[0])
    assert.equal(result.originId, dalby[1])
    assert.equal(result.destinationId, city[1])
    assert.equal(result.decision, shift ? 'warn' : 'quiet')
    assert.equal(result.later, shift ? query.at+shift : null)
  }
})

test('the shorthand is specific to Blekingetrafiken line 5 and the named destination', () => {
  for (const change of [{agency:'Another operator'}, {route:'15'}, {to:other[0]}]) {
    const scope = {...query, ...change}
    const rows = pair(path,path,scope)
    assert.equal(checkBoarding(report(rows), {...scope, from:dalby[0]}).decision, 'quiet')
    assert.equal(unresolved(rows,scope).mapping, null)
  }
  const reverse = path.toReversed()
  const rows = pair(reverse,reverse)
  const scope = {...query, from:city[0], to:'Dalby'}
  assert.equal(checkBoarding(report(rows), {...scope, to:dalby[0]}).decision, 'quiet')
  assert.equal(unresolved(rows,scope).mapping, null)
})

test('no general suffix matching for other towns, churches or destinations', () => {
  const elsewhere = [['Another Dalby',dalby[1]], church, city]
  assert.equal(unresolved(pair(elsewhere,elsewhere)).mapping, null)
  const short = [church,city]
  assert.equal(unresolved(pair(short,short), {...query,from:'kyrka'}).mapping, null)
  assert.equal(unresolved(pair(), {...query,from:dalby[0],to:'centrum'}).mapping, null)
})

test('each edition needs the correct origin, immediate neighbour and later destination IDs', () => {
  for (const invalid of [
    [[dalby[0],'different-origin'],church,city],
    [dalby,[church[0],'different-neighbour'],city],
    [dalby,['Another church',church[1]],city],
    [dalby,other,church,city],
    [dalby,church,[city[0],'different-destination']],
    [city,dalby,church],
  ]) {
    for (const rows of [pair(invalid,path), pair(path,invalid), pair(invalid,invalid)]) {
      assert.equal(unresolved(rows).mapping, null)
    }
  }
})

test('a short turn and a bypass cannot be combined into one alias witness', () => {
  for (const side of ['before','after']) {
    const bypass = [dalby,other,city]
    const rows = side === 'before' ? pair(bypass,path) : pair(path,bypass)
    rows.push(row('short',side,[dalby,church,other],{at:query.at+900}))
    assert.equal(unresolved(rows).mapping, null)
  }
})

test('missing stop IDs are rejected at import and legacy reports cannot supply an alias', () => {
  for (const side of ['before','after']) {
    const data = report(pair())
    delete data.rows.find(r=>r[side])[side].stopIds
    assert.throws(()=>parseReport(data))
    delete data.quality
    const result = checkBoarding(parseReport(data), query)
    assert.equal(result.decision, 'held')
    assert.equal(result.mapping, null)
  }
})

test('a literal Dalby in either edition prevents silently substituting Nättraby Dalby', () => {
  const literal = [[' DALBY ', 'distinct'],city]
  for (const side of ['before','after']) {
    const rows = [...pair(), row('literal',side,literal,{at:query.at+600})]
    assert.equal(unresolved(rows).mapping, null)
  }
  const rows = [...pair(), row('a','before',literal), row('b','after',literal,{at:query.at+600})]
  const result = checkBoarding(report(rows), query)
  assert.equal(result.mapping, null)
  assert.equal(result.originId, 'distinct')
  assert.equal(result.decision, 'warn')
  assert.equal(result.later, query.at+600)
})

test('conflicting stop names or IDs elsewhere on the same line block the decision', () => {
  for (const conflict of [[dalby[0],'different'], ['Unrelated stop',dalby[1]]]) {
    for (const side of ['before','after']) {
      const rows = [...pair(),row('conflict',side,[conflict,city],{at:query.at+1200})]
      assert.equal(unresolved(rows).reason, 'identity')
    }
  }
})

test('no evidence may be borrowed from another date pair, line or operator', () => {
  for (const change of [
    {oldDate:'2026-07-24'}, {newDate:'2026-08-21'}, {route:'6'}, {agency:'Another operator'},
  ]) {
    const scope = {...query, ...change}
    const incomplete = [dalby,other,city]
    for (const side of ['before','after']) {
      const rows = side === 'before' ? pair(incomplete,path) : pair(path,incomplete)
      rows.push(row('elsewhere',side,path,{scope}))
      assert.equal(unresolved(rows).mapping, null)
    }
  }
})

// Synthetic line 123 calls. The helper spaces them by three minutes, so the
// reverse boarding clock is measured at Kvarnen rather than at the first stop.
const sanda = ['Sanda','740031984']
const tockatorp = ['Tockatorp','740031983']
const hall = ['Sturköhallen','740031982']
const halan = ['Hålan','740031977']
const school = ['Sturkö skola','740031978']
const kvarnen = ['Sturkö Kvarnen','740000469']
const jetty = ['Bredavik brygga','740072446']
const bredavik = ['Bredavik','740031976']
const direct123 = [sanda,tockatorp,hall,halan,kvarnen,bredavik]
const route123 = {...query, route:'123', from:'Sanda', to:'Kvarnen'}

test('only a verified school loop can bridge a gap in the ordered stop list',()=>{
  for (const gap of [[other,school],[school,school],[school,other,school]]) {
    const invalid=[sanda,tockatorp,hall,halan,...gap,kvarnen,bredavik]
    unresolved(pair(direct123,invalid,route123),route123)
  }
})

const town = [
  ['Svängsta centrum','740000197'],['Asarum Storgatan','740000583'],['Sjukhuset','740010755'],
  ['Baldersvägen','740032452'],['Gustavsborg','740032451'],['Erik Dahlbergsvägen','740032590'],
  ['Karlshamn station','740000073'],
]
const renamed = town.with(-1,['Karlshamn Resecentrum','740000073'])
const scope1 = {...query,route:'1',from:town[0][0],to:'Karlshamns resecentrum'}
test('verified name changes reconcile identical stop IDs in both directions',()=>{
  for (const reverse of [false,true]) {
    const scope = reverse ? {...scope1,from:scope1.to,to:scope1.from} : scope1
    const data = report(pair(reverse?town.toReversed():town,reverse?renamed.toReversed():renamed,scope))
    const current=checkBoarding(data,scope)
    assert.equal(current.decision,'quiet')
    assert.match(current.mapping,/Karlshamn station \/ Karlshamn Resecentrum/)
    assert.equal(checkBoarding(data,scope,'regional-test').decision,'missing')
  }
})
test('renamed stops require the operator, direction, stable IDs and ordered approach on both dates',()=>{
  for (const variant of [renamed.with(-1,['Karlshamn Resecentrum','another-id']),
    renamed.with(-1,['Unverified terminal','740000073']),renamed.toSpliced(1,1),
    renamed.with(4,other),renamed.toReversed()]) unresolved(pair(town,variant,scope1),scope1)
  for (const delta of [{route:'2'},{agency:'Another operator'},{to:'Resecentrum'}]) {
    const scope={...scope1,...delta}
    unresolved(pair(town,renamed,scope),scope)
  }
  for (const side of ['before','after']) for (const name of [scope1.to,'Karlshamn station','Karlshamn Resecentrum']) {
    const rival=row('another',side,[[name,'unrelated'],other],{scope:scope1})
    unresolved([...pair(town,renamed,scope1),rival],scope1)
  }
})

const island = [
  ['Hasslö Horn kyrka','740010554'], ['Hasslö','740023345'],
  ['Hasslö Fabian Månsons väg','740000017'], ['Tångenvägen','740032116'],
  ['Hasslö Hallarna','740010555'], ['Hasslö Näsvägen','740024855'],
]
const route154 = {...query,route:'154',from:'Horn',to:'Näsvägen'}
test('verified bus names resolve in both directions and the regional test remains reproducible',()=>{
  for (const reverse of [false,true]) {
    const path = reverse ? island.toReversed() : island
    for (const from of ['Horn', '  HORN (Kyrkan)  ', island[0][0]]) {
      const scope = reverse ? {...route154,from:'Näsvägen',to:from} : {...route154,from}
      const data = report(pair(path,path,scope))
      const result = checkBoarding(data,scope)
      assert.equal(result.decision,'quiet')
      assert.equal(result.originId,path[0][1])
      assert.equal(result.destinationId,path.at(-1)[1])
      assert.match(result.mapping,/Hasslö Näsvägen/)
      assert.equal(checkBoarding(data,scope,'original-boarding').decision,'missing')
    }
  }
})

test('missing, shuffled, conflicting and repeated bus stop evidence cannot justify a ferry substitution',()=>{
  for (const [i,[name,id]] of island.entries()) {
    const wrong = [
      island.with(i,[name,'740072529']), island.with(i,['Hasslö Horn',id]),
      island.toSpliced(i,1),island.toSpliced(i,0,island[i])
    ]
    for (const variant of wrong) {
      for (const rows of [pair(variant,island,route154),pair(island,variant,route154)]) {
        assert.equal(unresolved(rows,route154).mapping,null)
      }
    }
  }
  for (const side of ['before','after']) for (const name of ['Horn','Horn (Kyrkan)','Näsvägen']) {
    const extra=row('ferry',side,[[name,'740072529'],other],{scope:route154})
    assert.equal(unresolved([...pair(island,island,route154),extra],route154).mapping,null)
  }
})

test('a bus mapping cannot be borrowed from another scope, direction, or two partial journeys',()=>{
  for (const change of [{route:'145'},{agency:'Another operator'},{to:'Hasslö'},{from:'Hasslö Horn'}]) {
    const scope = {...route154,...change}
    unresolved(pair(island,island,scope),scope)
  }
  unresolved(pair(island,island.toReversed(),route154),route154)
  const rows = pair(island,island.slice(0,4),route154)
  rows.push(row('rest','after',island.slice(3),{scope:route154}))
  unresolved(rows,route154)
})

test('Kvarnen in both directions survives a different trip, school loop or jetty call', () => {
  for (const reverse of [false,true]) {
    const scope = reverse ? {...route123, from:'Kvarnen', to:'Sanda'} : route123
    const origin = reverse ? kvarnen : sanda
    const destination = reverse ? sanda : kvarnen
    const old = reverse ? direct123.toReversed() : direct123
    for (const loop of [[],[school]]) for (const pier of [[],[jetty]]) {
      const updated = [sanda,tockatorp,hall,halan,...loop,kvarnen,...pier,bredavik]
      if (reverse) updated.reverse()
      for (const shift of [-420,0,180]) {
        const rows = [
          row('outgoing','before',old,{scope, at:query.at - old.indexOf(origin)*180}),
          row('reissued','after',updated,{scope, at:query.at + shift - updated.indexOf(origin)*180}),
        ]
        const result = checkBoarding(report(rows), scope)
        assert.equal(result.mapping, kvarnen[0])
        assert.equal(result.originId, origin[1])
        assert.equal(result.destinationId, destination[1])
        assert.equal(result.decision, shift ? 'warn' : 'quiet')
        assert.equal(result.earlier, shift < 0 ? query.at+shift : null)
        assert.equal(result.later, shift > 0 ? query.at+shift : null)
      }
    }
  }
})

test('Kvarnen shorthand requires its operator, line and opposite endpoint', () => {
  for (const change of [{route:'23'}, {agency:'Other operator'}, {from:tockatorp[0], at:query.at+180}]) {
    const scope = {...route123, ...change}
    const rows = pair(direct123,direct123,scope)
    assert.equal(checkBoarding(report(rows), {...scope,to:kvarnen[0]}).decision, 'quiet')
    assert.equal(unresolved(rows,scope).mapping, null)
  }
})

test('both editions must corroborate the Kvarnen sequence in the requested direction', () => {
  const invalid = [
    direct123.toReversed(),
    [sanda,hall,tockatorp,halan,kvarnen,bredavik],
    [sanda,tockatorp,hall,halan,other,kvarnen,bredavik],
    [sanda,tockatorp,hall,halan,kvarnen],
    [sanda,tockatorp,hall,halan,kvarnen,other,bredavik],
  ]
  for (const variant of [direct123,[sanda,tockatorp,hall,halan,school,kvarnen,jetty]]) {
    for (const [i,[name,id]] of variant.entries()) {
      invalid.push(variant.with(i,[name,'wrong-id']), variant.with(i,['Another stop',id]))
    }
  }
  for (const wrong of invalid) {
    for (const rows of [pair(wrong,direct123,route123),pair(direct123,wrong,route123)]) {
      assert.equal(unresolved(rows,route123).mapping, null)
    }
  }
  const reverse = {...route123,from:'Kvarnen',to:'Sanda',at:query.at+180}
  for (const side of ['before','after']) {
    const rows = [
      row('good',side,direct123.toReversed(),{scope:reverse}),
      row('wrong',side === 'before' ? 'after' : 'before',direct123,{scope:reverse}),
    ]
    assert.equal(unresolved(rows,reverse).mapping, null)
  }
})

test('a literal Kvarnen or conflicting raw stop identity in either edition prevents substitution', () => {
  for (const side of ['before','after']) {
    for (const stop of [[' Kvarnen ','literal'], [kvarnen[0],'different'], ['Another stop',kvarnen[1]]]) {
      const rows = [...pair(direct123,direct123,route123),
        row('elsewhere',side,[sanda,stop],{scope:route123,at:query.at+1800})]
      const result = unresolved(rows,route123)
      if (stop[1] === 'literal') assert.equal(result.mapping, null)
      else assert.equal(result.reason, 'identity')
    }
  }
})

// C22 shape. A second bus shares the origin and minute but turns short.
test('a short turn beside one clear direct journey on each date leaves the boarding quiet', () => {
  const scope = {...query, from:city[0], to:church[0]}
  const direct = [city,other,dalby,church]
  for (const sides of [['before'],['after'],['before','after']]) {
    const rows = pair(direct,direct,scope)
    for (const side of sides) rows.push(row('short',side,[city,other],{scope}))
    for (const order of [rows,rows.toReversed()]) {
      const result = checkBoarding(report(order), scope)
      assert.equal(result.decision, 'quiet')
      assert.equal(result.anchors, 1)
      assert.equal(result.sameMinute, 1)
      assert.equal(result.oldId, 'old')
      assert.equal(result.newId, 'new')
    }
  }
})

test('without a retained direct departure a same-minute short turn still requires review', () => {
  const scope = {...query, from:city[0], to:church[0]}
  const direct = [city,other,dalby,church]
  for (const side of ['before','after']) {
    const rows = [
      row('old','before',direct,{scope}),
      row('later','after',direct,{scope,at:query.at+60}),
      row('short',side,[city,other],{scope}),
    ]
    const result = unresolved(rows,scope)
    assert.equal(result.decision, 'held')
    assert.equal(result.sameMinute, 0)
    assert.equal(result.anchors, 1)
  }
})

// Short names are evaluated independently in each edition. The time and the
// trip identifier are deliberately different in these two synthetic sources.
const stationPaths = [
  {route:'150', printed:city[0], stops:[['Listerby E22','740024393'],
    ['Nättraby E22','740023351'],['Bergåsa station','740001537'],city]},
  {route:'250', printed:'Bräkne Hoby', stops:[['Sörby','740032212'],
    ['Trofta','740032360'],['Sjöarps vsk','740011360'],['Bräkne-Hoby station','740000368']]},
]
for (const {route,printed,stops} of stationPaths) {
  const scope={...query,route,from:'Ronneby resecentrum',to:printed}
  const before=[['Ronneby station','740000069'],...stops.map(([n,id])=>[id==='740011360'?'Sjöarp vägskäl':n,id])]
  const after=[['Ronneby Resecentrum','740000069'],...stops]
  test('station proof on '+route+' requires both editions and works in each direction',()=>{
    for (const flip of [false,true]) {
      const q=flip?{...scope,to:scope.from,from:scope.to}:scope
      const orient=seq=>flip?seq.toReversed():seq
      const rows=[row('old','before',orient(before),{scope:q}),
        row('new','after',orient(after),{scope:q,at:q.at-120})]
      const schedule=report(rows)
      assert.equal(checkBoarding(schedule,q,'pre-ronneby').decision,'missing')
      const result=checkBoarding(schedule,q)
      assert.equal(result.decision,'warn')
      assert.equal(result.earlier,q.at-120)
      assert.equal(result.originId,orient(before)[0][1])
      assert.equal(result.destinationId,orient(after).at(-1)[1])
      assert.match(result.mapping,/Ronneby station \/ Ronneby Resecentrum/)
      assert.equal(checkBoarding(report(pair(orient(before),orient(after),q)),q).decision,'quiet')
    }
  })
  test('station evidence on '+route+' fails closed on identity drift, repeats or swapped landmarks',()=>{
    for (const side of ['before','after']) {
      const seq=side==='before'?before:after
      for (const bad of [seq.toSpliced(1,1),seq.with(1,seq[2]).with(2,seq[1]),
        seq.toSpliced(1,0,seq[1]),seq.with(1,['Different place',seq[1][1]]),
        seq.with(2,[seq[2][0],'changed']),seq.with(0,[seq[0][0],'changed']),
        seq.with(-1,[seq.at(-1)[0],'changed'])]) {
        const rows=side==='before'?pair(bad,after,scope):pair(before,bad,scope)
        assert.equal(unresolved(rows,scope).reason,'identity')
      }
    }
  })
  test('station aliases on '+route+' cannot override competing names, switch operator or join separate trips',()=>{
    for (const stop of [[printed,'new'],['Ronneby station','other'],['Different name','740000069']]) {
      const rows=pair(before,after,scope)
      rows.push(row('conflict','before',[stop,other],{scope,at:0}))
      assert.equal(unresolved(rows,scope).reason,'identity')
    }
    for (const change of [{agency:'Another operator'},{route:'999'}]) {
      const q={...scope,...change}
      assert.equal(unresolved(pair(before,after,q),q).mapping,null)
    }
    const rows=[row('old','before',before,{scope}),row('a','after',after.slice(0,3),{scope}),
      row('b','after',after.slice(2),{scope})]
    assert.equal(unresolved(rows,scope).mapping,null)
  })
}

test('line 250 does not equate Bräkne Hoby school with its station',()=>{
  const scope={...query,route:'250',from:'Ronneby resecentrum',to:'Bräkne Hoby'}
  const school=['Bräkne Hoby grundskola','740032365']
  const local=[['Ronneby Resecentrum','740000069'],...stationPaths[1].stops.slice(0,-1),school]
  const rows=pair(local,local,scope)
  assert.equal(unresolved(rows,scope).reason,'identity')
  assert.equal(checkBoarding(report(rows),{...scope,to:school[0]}).destinationId,school[1])
  const impostor=local.with(-1,['Bräkne Hoby',school[1]])
  assert.equal(unresolved(pair(impostor,impostor,scope),scope).reason,'identity')
})
