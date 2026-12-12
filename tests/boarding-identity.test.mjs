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
