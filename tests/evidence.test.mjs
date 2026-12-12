import test from 'node:test'
import assert from 'node:assert/strict'
import { changes, verifiedOn } from '../src/schedule.ts'
import { evaluate } from '../validation/evidence.mjs'

test('the three pilot records match the frozen December evidence', () => {
  const report = evaluate()
  assert.deepEqual(report.errors, [])
  assert.deepEqual([report.explicit, report.derivable, report.pilot, report.count], [9, 12, 18, 18])
  assert.deepEqual([report.datedMatches, report.datedCount], [9, 9])
  assert.deepEqual([report.withheld, report.excludedCount], [7, 7])
})

test('the benchmark detects incorrect stops, clock times and invented predecessors', () => {
  const changed = structuredClone(changes)
  changed.find(c => c.route === '150').from = 'Kallinge F17'
  changed.find(c => c.route === '600').time = '05:30'
  changed.find(c => c.route === '1').previous = '05:51'
  const report = evaluate(changed)
  assert.equal(report.datedMatches, 2)
  assert.ok(report.errors.some(e => e.includes('Kallinge torg')))
  assert.ok(report.errors.some(e => e.includes('600 time')))
  assert.ok(report.errors.some(e => e.includes('1 before')))
})

test('publishing all dates as verified fails even when all nine observed times match', () => {
  const report = evaluate(changes, () => true)
  assert.equal(report.datedMatches, 9)
  assert.equal(report.withheld, 0)
  assert.equal(report.errors.length, 7)
})

test('verification is specific to a departure and extra dates require evidence', () => {
  const edited = structuredClone(changes)
  const saturdayOnly = edited.find(c => c.route === '150')
  saturdayOnly.verifiedDates.pop()
  assert.equal(verifiedOn(saturdayOnly, '2026-12-20'), false)
  assert.equal(verifiedOn(edited.find(c => c.route === '1'), '2026-12-20'), true)
  assert.equal(evaluate(edited).datedMatches, 8)
  saturdayOnly.verifiedDates.push('2026-12-20', '2026-12-27')
  assert.equal(verifiedOn(saturdayOnly, '2026-12-27'), false)
  assert.ok(evaluate(edited).errors.some(e => e.includes('150 verified dates')))
  assert.ok(evaluate([...changes, {...saturdayOnly, route:'999'}]).errors.length > 0)
})
