import test from 'node:test'
import assert from 'node:assert/strict'
import {parseMonitor,checkedPublicationLag} from '../src/monitor.ts'
import {checkedPilotWeek} from '../src/Transition.ts'
import {weekFixture} from './transitionFixture.mjs'

const example=weekFixture()

test('local pilot audit concurs with the calendar, exact departure cutoff and all scheduled stops',()=>{
  const data=parseMonitor(example,'local')
  const report=checkedPilotWeek(data)
  assert.deepEqual(report,data.pilotWeek)
  assert.equal(report.rows.length,9)
  assert.deepEqual(report.rows[0].onOrAfter,{checks:2,covered:2,current:2,measured:2,matched:2,beforeDeparture:1})
  assert.equal(report.rows[8].before.matched,2)
  assert.equal(report.rows[8].onOrAfter.matched,0)
  assert.equal(report.baseline.evidence.results[6].records.length,3)
})

test('inconsistent route, date, time, hash and row data disable only the optional weekly evidence',()=>{
  for(const change of [
    d=>{delete d.pilotWeek},d=>{d.pilotWeek=null},
    d=>{d.pilotWeek.baseline.id=d.events[1].id},
    d=>{d.pilotWeek.baseline.evidence.sha256='f'.repeat(64)},
    d=>{d.pilotWeek.rows[0].date='2026-12-20'},
    d=>{d.pilotWeek.rows[8].arrival='05:50'},
    d=>{d.pilotWeek.rows[5].route='1'},
    d=>{d.pilotWeek.rows[5].onOrAfter.current=1},
    d=>{d.pilotWeek.rows[8].fromId='740000069'},
    d=>{d.pilotWeek.observations.reverse()},
    d=>{d.pilotWeek.baseline.evidence.results[0].records[0].arrival++},
    d=>{d.pilotWeek.baseline.evidence.results[5].records.pop()},
    d=>{d.events[0].pilotEvidence.results[0].records[0].reason='invalid'},
    d=>{d.events[0].pilotEvidence.results[0].records[0].arrival=null},
    d=>{d.events[0].pilotEvidence.results[5].records[0].trip=d.events[0].pilotEvidence.results[5].records[1].trip},
  ]){
    const changed=structuredClone(example)
    change(changed)
    const data=parseMonitor(changed,'local')
    assert.equal(checkedPilotWeek(data),null)
    assert.deepEqual(checkedPublicationLag(data),example.publicationLag)
  }
  const replay={...example,mode:'demo'}
  delete replay.latestPublication
  assert.equal(checkedPilotWeek(parseMonitor(replay,'demo')),null)
})
