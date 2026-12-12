import assert from 'node:assert/strict'
import test from 'node:test'
import { conflictMembers, parseReport } from '../src/report.ts'

const line = {route:'009', agency:'Testbus', oldDate:'2026-12-07', newDate:'2026-12-14'}

function journey(id) {
  return {
    id, agency:line.agency, headsign:'Hamnen', direction:'0', from:'Station', to:'Hamnen',
    time:21000, arrival:22200, stopIds:['A','B','C'],
    calls:[
      ['Station', null, 21000, true, false, true],
      ['Torget', 21600, 21600, true, true, true],
      ['Hamnen', 22200, null, false, true, true],
    ],
  }
}

function sample() {
  const {route, oldDate, newDate} = line
  const row = {route, oldDate, newDate, alternatives:[], kind:'review', reason:'duplicate'}
  const context = {...line, conflict:null, counts:null, notice:null}
  return {
    format:'did-my-bus-move/1', source:'archive', board:null,
    hashes:['0'.repeat(64), '1'.repeat(64)], pairs:[[oldDate, newDate]], counts:{review:2,unchanged:1},
    rows:[
      {...row, before:journey('a'), after:null},
      {...row, before:journey('b'), after:null},
      {...row, kind:'unchanged', reason:'same_stops', before:journey('d'), after:journey('d')},
    ],
    quality:{
      versions:['file A',null], coverage:[[null,oldDate],[oldDate,newDate]],
      cases:[
        {...context, id:'c1', kind:'duplicate', rows:[0,1]},
        {...context, id:'n1', kind:'notice', rows:[2], notice:{
          stop:'Torget', previous:'06:00', time:'05:54',
          url:'https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/',
        }},
      ],
    },
  }
}

function rejects(input, ...mutations) {
  for (const mutate of mutations) {
    const data = structuredClone(input)
    mutate(data, data.quality, ...data.quality.cases)
    assert.throws(() => parseReport(data), /Invalid/, String(mutate))
  }
}

test('legacy inputs remain readable without assigning any review metadata', () => {
  const legacy = sample()
  delete legacy.quality
  for (const row of legacy.rows) {
    if (row.before) delete row.before.stopIds
    if (row.after) delete row.after.stopIds
  }
  assert.equal(parseReport(legacy).quality, undefined)
  for (const quality of [null, [], {}, 'legacy', sample().quality]) {
    assert.throws(() => parseReport({...legacy, quality}))
  }
})

test('quality requires consistent source versions, dates, hashes and stop identities', () => {
  assert.deepEqual(parseReport(sample()).quality, sample().quality)
  rejects(sample(),
    d => { d.hashes[1] = 'not a digest' }, d => { d.hashes[1] = d.hashes[0] },
    (_, q) => { q.versions = [null] }, (_, q) => { q.versions[0] = 123 },
    (_, q) => { q.coverage[0] = ['2026-12-08', null] },
    (_, q) => { q.coverage[1] = [null, '2026-12-13'] },
    (_, q) => { q.coverage[0] = ['2026-02-29', null] },
    d => { d.rows[0].before.stopIds = ['A', 'B'] },
    d => { d.rows[0].before.stopIds[1] = '' },
    d => { d.rows[1].before.id = 'a' },
    d => { delete d.rows[2].after.stopIds },
  )
})

test('each review row has exactly one non-notice owner within its line and dates', () => {
  rejects(sample(),
    (_, q) => { q.cases.shift() }, (_, q, c) => { q.cases.push({...c,id:'c2'}) },
    (_, q, c, n) => { q.cases.push({...n}) }, (_, q, c) => { c.id = '__proto__' },
    (_, q, c) => { c.kind = 'published' }, (_, q, c) => { c.rows = [] },
    (_, q, c) => { c.rows = [0,1,1] }, (_, q, c) => { c.rows = [0,1,2] },
    (_, q, c) => { c.rows = [0,1.5] }, (_, q, c) => { c.rows = [0,9] },
    (_, q, c) => { c.route = '9' }, (_, q, c) => { c.agency = 'Elsewhere' },
    (_, q, c) => { c.oldDate = '2026-12-06' }, (_, q, c) => { c.kind = 'ambiguous' },
  )
})

test('only the first differing call within a same-side duplicate group qualifies', () => {
  const data = sample()
  const item = data.quality.cases[0]
  item.kind = 'conflict'
  item.conflict = {side:'before',index:1}
  data.rows[1].before.stopIds[1] = 'B2'
  parseReport(data)
  rejects(data,
    (_, q, c) => { c.conflict.index = -1 }, (_, q, c) => { c.conflict.index = 3 },
    (_, q, c) => { c.conflict.side = 'after' }, (_, q, c) => { c.conflict.index = 2 },
    (_, q, c) => { c.kind = 'duplicate'; c.conflict = null },
    d => { d.rows[1].before.stopIds[1] = 'B' },
    d => { d.rows[1].before.calls[0][3] = false },
    d => { d.rows[1].after = d.rows[1].before; d.rows[1].before = null },
    d => { d.rows[1].before.time = d.rows[1].before.calls[0][2] = 21001 },
  )
  data.rows[1].before.stopIds[1] = 'B'
  data.rows[1].before.calls[1][2]++
  parseReport(data)
})

test('conflict evidence isolates trips with the same departure and ignores related alternatives', () => {
  const data = sample()
  const item = data.quality.cases[0]
  item.kind = 'conflict'
  item.conflict = {side:'before',index:1}
  // The same onward candidate connects an unrelated duplicate departure,
  // one uncertain match and the duplicate group that actually differs.
  for (const id of ['e','f','g']) {
    const before = journey(id)
    before.time = before.calls[0][2] = id === 'g' ? 20900 : 20800
    data.rows.push({...data.rows[0], reason:id === 'g' ? 'uncertain_match' : 'duplicate',
      before, alternatives:['h']})
  }
  data.rows[4].before.stopIds[1] = 'B2'
  data.rows.push({...data.rows[0], before:null, after:journey('h'),
    reason:'uncertain_match', alternatives:['a','b','e','f','g']})
  item.rows.push(3,4,5,6)
  data.counts.review = 6
  const report = parseReport(data)
  assert.deepEqual(conflictMembers(report,item).map(trip => trip.id), ['e','f'])
  data.rows[1].before.calls[1][4] = false
  assert.deepEqual(conflictMembers(parseReport(data),item).map(trip => trip.id), ['a','b'])
})

test('a shorter duplicate can lack a final call that the longest journey has', () => {
  const data = sample()
  const item = data.quality.cases[0]
  item.kind = 'conflict'
  item.conflict = {side:'before',index:3}
  const side = data.rows[1].before
  side.stopIds.push('C2')
  side.calls.push(['Hamnen',22300,null,false,true,true])
  side.arrival = 22300
  assert.deepEqual(conflictMembers(parseReport(data),item).map(t => t.calls.length), [3,4])
})

test('coverage counts correspond to the visible line and may include other boarding stops', () => {
  const data = sample()
  data.rows.pop()
  delete data.counts.unchanged
  for (const row of data.rows) row.reason = 'coverage_gap'
  data.quality.cases.pop()
  const item = data.quality.cases[0]
  item.kind = 'coverage'
  item.counts = [2, null, 2, 0]
  data.quality.coverage = [[null,null],[null,null]]
  parseReport(data)
  rejects(data,
    (_, q, c) => { c.counts = [1,null,2,0] }, (_, q, c) => { c.counts = [3,null,2,0] },
    (_, q, c) => { c.counts = [2,null,null,0] }, (_, q, c) => { c.counts = [2,-1,2,0] },
    (_, q, c) => { c.counts = [2,0,2,0] },
    (_, q) => { q.coverage[0] = [null,line.oldDate] },
    (_, q) => { q.coverage[1] = [line.oldDate,line.newDate] },
    (_, q, c) => { c.counts = [2,2,0] }, (_, q, c) => { c.kind = 'timing'; c.counts = null },
  )
  data.board = 'Station'
  item.counts[0] = 3
  parseReport(data)
  item.counts[3] = 1
  assert.throws(() => parseReport(data))
})

test('timing and ambiguous cases agree with the underlying reasons', () => {
  const data = sample()
  const item = data.quality.cases[0]
  for (const row of data.rows.slice(0,2)) row.reason = 'unreliable_time'
  item.kind = 'timing'
  parseReport(data)
  data.rows[1].reason = 'uncertain_match'
  assert.throws(() => parseReport(data))
  item.kind = 'ambiguous'
  parseReport(data)
})

test('a retained notice requires the exact published boarding time and stop in both files', () => {
  rejects(sample(),
    (_, q, c, n) => { n.rows = [0] }, (_, q, c, n) => { n.rows = [1,2] },
    (_, q, c, n) => { n.notice.previous = null }, (_, q, c, n) => { n.notice.previous = '06:01' },
    (_, q, c, n) => { n.notice.stop = 'Torget södra' },
    d => { d.rows[2].after.calls[1][0] = 'Torget östra' },
    d => { d.rows[2].before.calls[1][3] = d.rows[2].after.calls[1][3] = false },
    d => { d.rows[2].before.calls[1][5] = d.rows[2].after.calls[1][5] = false },
  )
})

test('a same-stop pairing cannot hide a different operator or intermediate stop',()=>{
  const data = sample()
  data.quality.cases.pop()
  rejects(data, d=>{d.rows[2].after.agency='Another operator'},
    d=>{d.rows[2].after.calls[1][0]='Another place'})
  data.rows[2].after.calls[1][0]='  TORGET '
  parseReport(data)
})

test('notice-only findings allow no retained trip, but reject invalid times and unsafe links', () => {
  const data = sample()
  const item = data.quality.cases[1]
  item.rows = []
  item.notice.previous = null
  parseReport(data)
  rejects(data,
    (_, q, c, n) => { n.notice.time = '24:26' }, (_, q, c, n) => { n.notice.previous = 'undefined' },
    (_, q, c, n) => { n.notice.stop = '' }, (_, q, c, n) => { n.notice = null },
    (_, q, c, n) => { n.newDate = '2026-12-21' },
  )
  for (const url of [
    'https://blekingetrafiken.se.example.org/a', 'https://blekingetrafiken.se@example.org/a',
    'http://www.blekingetrafiken.se/a', 'https://blekingetrafiken.se:444/a',
    'https://blekingetrafiken.se/a?key=1', 'https://www.blekingetrafiken.se/a#section',
    'javascript:alert(1)',
  ]) {
    item.notice.url = url
    assert.throws(() => parseReport(data), /Invalid/, url)
  }
})
