import test from 'node:test'
import assert from 'node:assert/strict'
import { changes, difference, stockholmDay, dateLabel, cardUrl, effective, planner, notice } from '../src/schedule.ts'

test('the three checks refer to distinct, dated departures', () => {
  assert.deepEqual(changes.map(c => [c.route, c.previous, c.time, c.arrival, c.first]), [
    ['150', '06:08', '06:00', '06:43', '2026-12-19'],
    ['600', '05:30', '05:28', '05:59', '2026-12-14'],
    ['1', undefined, '05:16', '05:48', '2026-12-19'],
  ])
  assert.equal(new Set(changes.map(c => c.id)).size, changes.length)
  for (const c of changes) {
    const range = c.service === 'weekends' ? [6, 0] : [1, 2, 3, 4, 5]
    const day = new Date(effective + 'T12:00Z')
    while (!range.includes(day.getUTCDay())) day.setUTCDate(day.getUTCDate() + 1)
    assert.equal(day.toISOString().slice(0,10), c.first)
    for (const url of [c.timetable, c.pdf, notice, planner]) assert.equal(new URL(url).protocol, 'https:')
  }
})

test('shifts and additional services are distinct in both languages', () => {
  assert.deepEqual(changes.map(c => difference(c, 'en')), ['8 min earlier', '2 min earlier', 'New departure'])
  assert.deepEqual(changes.map(c => difference(c, 'sv')), ['8 min tidigare', '2 min tidigare', 'Ny avgång'])
  assert.equal(difference({...changes[0], previous:'05:56'}, 'sv'), '4 min senare')
})

test('switches days at Stockholm midnight even on a device overseas', () => {
  assert.equal(stockholmDay(new Date('2026-12-13T22:59:59Z')), '2026-12-13')
  assert.equal(stockholmDay(new Date('2026-12-13T23:00:00Z')), effective)
  assert.equal(stockholmDay(new Date('2026-07-14T22:00:00Z')), '2026-07-15')
  assert.match(dateLabel('2026-12-19','en'), /Sat.*19 Dec/)
  assert.match(dateLabel('2026-12-14','sv'), /mån.*14 dec/)
})

test('share links drop unrelated queries, keep only language and the selected id', () => {
  for (const c of changes) {
    const url = cardUrl('http://localhost:5173/?token=remove-me#old','sv',c.id)
    assert.equal(url,'http://localhost:5173/?lang=sv#' + c.id)
  }
})
