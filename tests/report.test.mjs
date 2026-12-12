import assert from 'node:assert/strict'
import test from 'node:test'
import { kinds, parseReport, reasons } from '../src/report.ts'

function side(id, time, arrival = time + 900) {
  return {
    id, agency: 'Test', direction: '', headsign: '', from: 'Åsen', to: 'Viken', time, arrival,
    calls: [
      ['Åsen', null, time, true, false, true],
      ['Torget', null, null, true, true, false],
      ['Viken', arrival, null, false, true, true],
    ],
  }
}

function report() {
  const [oldDate, newDate] = ['2024-02-29', '2024-03-07']
  return {
    format: 'did-my-bus-move/1', source: 'local', board: null,
    hashes: ['a'.repeat(64), '0'.repeat(64)], pairs: [[oldDate, newDate]],
    counts: { earlier: 1 },
    rows: [{
      oldDate, newDate, route: '007', kind: 'earlier', reason: 'same_stops',
      before: side('00052', 87000), after: side('A23', 86280), alternatives: [],
    }],
  }
}

test('all supported sources retain text IDs, overnight seconds and untimed stops', () => {
  for (const source of ['local', 'archive', 'synthetic']) {
    const data = report()
    data.source = source
    data.board = 'Åsen'
    assert.deepEqual(parseReport(JSON.parse(JSON.stringify(data))), data)
  }
})

test('paired changes, single-sided changes and reviews use distinct shapes', () => {
  const data = report()
  const {before, after} = data.rows[0]
  const cases = [
    ['earlier', 'same_stops', before, after],
    ['later', 'same_stops', after, before],
    ['changed', 'same_stops', before, side('Q', before.time, before.arrival + 1)],
    ['unchanged', 'same_stops', before, side('R', before.time)],
    ['stop_pattern', 'shared_stops', before, after],
    ['added', 'unpaired', null, after],
    ['removed', 'unpaired', before, null],
    ['review', 'uncertain_match', before, null, ['Q', 'R']],
    ['review', 'boarding_change', before, after],
  ]
  data.rows = cases.map(([kind, reason, before, after, alternatives = []]) =>
    ({...data.rows[0], kind, reason, before, after, alternatives}))
  data.counts = Object.fromEntries(kinds.map(kind => [kind, kind === 'review' ? 2 : 1]))
  assert.equal(parseReport(data).rows.length, cases.length)
  assert.ok(reasons.includes('coverage_gap'))
})

test('invalid format, dates, hashes or totals are rejected, including extra count keys', () => {
  const valid = report()
  for (const value of [
    null, [], {}, {...valid, source:'operator'}, {...valid, format:'did-my-bus-move/2'},
    {...valid, board:' '}, {...valid, hashes:['short', 'bad']}, {...valid, rows:[]},
    {...valid, counts:{earlier:2}}, {...valid, counts:{earlier:'1'}},
    {...valid, counts:{earlier:1, extra:0}}, {...valid, pairs:[]},
    {...valid, pairs:[...valid.pairs, ...valid.pairs]}, {...valid, pairs:[['2024-02-22','2024-02-29']]},
  ]) assert.throws(() => parseReport(value))
  for (const [oldDate, newDate] of [
    ['2024-02-30','2024-03-08'], ['2024-03-07','2024-02-29'], ['2024-02-29','2024-03-01'],
  ]) {
    const data = report()
    data.pairs = [[oldDate, newDate]]
    Object.assign(data.rows[0], {oldDate, newDate})
    assert.throws(() => parseReport(data))
  }
})

test('invalid sides, impossible changes and inconsistent stop details fail closed', () => {
  for (const mutate of [
    row => { row.before = null }, row => { row.route = 7 }, row => { row.reason = 'unknown' },
    row => { row.kind = 'later' }, row => { row.kind = 'added'; row.reason = 'unpaired' },
    row => { row.kind = 'published' }, row => { row.kind = 'review'; row.reason = 'same_stops' },
    row => { row.alternatives = [{}] }, row => { row.before.id = 52 },
    row => { row.before.direction = '9' }, row => { row.before.calls[0][0] = 'Another stop' },
    row => { row.before.calls[0][2]++ }, row => { row.before.calls[1][1] = -1 },
    row => { row.before.calls[1][2] = 1000 }, row => { row.before.calls[1][3] = 1 },
    row => { row.after.calls[2].pop() }, row => { row.after.calls[2][1] = null },
    row => { row.after.arrival = row.after.calls[2][1] = 360000 },
  ]) {
    const data = report()
    mutate(data.rows[0])
    data.counts = {[data.rows[0].kind]:1}
    assert.throws(() => parseReport(data), String(mutate))
  }
})

test('local report limits reject over 20,000 rows or over 500 calls', () => {
  const data = report()
  const [row] = data.rows
  assert.throws(() => parseReport({...data, rows:Array(20001).fill(row), counts:{earlier:20001}}))
  for (const item of [row.before, row.after]) item.calls.splice(1, 0, ...Array(497).fill(item.calls[1]))
  assert.equal(parseReport(data).rows[0].before.calls.length, 500)
  for (const item of [row.before, row.after]) item.calls.splice(1, 0, item.calls[1])
  assert.throws(() => parseReport(data))
})
