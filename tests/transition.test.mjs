import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {parseMonitor,checkedPublicationLag} from '../src/monitor.ts'
import {checkedPilotWeek} from '../src/Transition.ts'
import {checkedAssessment} from '../src/TransitionAssessment.ts'
import {clockReview} from '../src/TransitionClock.ts'
import {weekFixture} from './transitionFixture.mjs'

const example=weekFixture()

test('calendar review matches the CLI for every pilot window using a fixed synthetic clock',()=>{
  const week=checkedPilotWeek(parseMonitor(example,'local'))
  const assessment=checkedAssessment(week,example.pilotAssessment)
  const times=['2026-12-14T04:28:00Z','2026-12-14T23:00:00Z','2026-12-15T04:28:00Z',
    '2026-12-19T04:16:00Z','2026-12-20T05:00:00Z']
  const compare=`
import json,sys
from datetime import datetime
from monitor.review import review
week,times=json.load(sys.stdin)
print(json.dumps([review(week,datetime.fromisoformat(t),360) for t in times]))
`
  const expected=JSON.parse(execFileSync('python',['-X','utf8','-c',compare],{encoding:'utf8',
    input:JSON.stringify([week,times])}))
  const first=week.observations[0].checked
  for(const [i,t] of times.entries()){
    const actual=clockReview(assessment,first,Date.parse(t),360,expected[i].estimatedNext)
    assert.deepEqual(actual.toSorted((a,b)=>(a.date+a.departure).localeCompare(b.date+b.departure)),expected[i].rows)
  }
  assert.equal(clockReview(assessment,first,Date.parse(times[0])-1,360,null),null)
  assert.equal(clockReview(assessment,first,Date.parse(times[1]),null,null)[1].nextSlot,'unknown')
  assert.equal(clockReview(assessment,first,Date.parse(times[1]),360,times[2])[1].nextSlot,'tooLate')
  assert.equal(clockReview({...assessment,historyPruned:true},times[0],Date.parse(times[1]),360,null)[0].state,'partialHistory')
  assert.equal(assessment.rows[1].verdict,'pending')
})

test('open matches are provisional and later conflicting evidence cannot certify a departure',()=>{
  const week=checkedPilotWeek(parseMonitor(example,'local'))
  const first=week.observations[0].checked
  const partial={...week,observations:week.observations.slice(0,2)}
  const before=checkedAssessment(partial,undefined)
  assert.equal(clockReview(before,first,Date.parse('2026-12-14T04:27:59Z'),360,null)[0].state,'provisional')
  const conflict=structuredClone(week)
  conflict.observations.at(-1).evidence.results[0]={outcome:'missing',records:[]}
  const latest=checkedAssessment(conflict,undefined)
  const row=clockReview(latest,first,Date.parse('2026-12-14T04:28:00Z'),360,null)[0]
  assert.deepEqual([row.state,row.lastBefore.result,row.lastLater.result],['mixed','match','missing'])
})

test('service-day assessment reproduces the backend including Stockholm midnight, gaps and strict cutoffs',()=>{
  const week=checkedPilotWeek(parseMonitor(example,'local'))
  const result=checkedAssessment(week,example.pilotAssessment)
  assert.deepEqual(result,example.pilotAssessment)
  assert.deepEqual(checkedAssessment(week,undefined),result)
  const first=result.rows[0]
  assert.equal(first.verdict,'timely')
  assert.equal(first.beforeMatches,1)
  assert.equal(first.laterMatches,1)
  assert.equal(first.firstMatch,'2026-12-14T00:00:00+01:00')
  assert.equal(first.lastMatch,'2026-12-14T05:28:00+01:00')
  assert.equal(first.gapSeconds,19680)
  assert.equal(result.rows[8].verdict,'pending')
  assert.deepEqual(result.latestSource,{version:'2026-12-10',published:'2026-12-10',ageDays:4,state:'aligned'})
  assert.equal(checkedAssessment(week,{...result,latestSource:null}),null)
  assert.equal(checkedAssessment(week,{...result,lastCheck:null}),null)
  const pending=checkedAssessment({...week,observations:[{...week.observations[0],published:'2026-12-11'}]},undefined)
  assert.equal(pending.latestSource.state,'behind')
  assert.equal(pending.rows[0].verdict,'pending')
  for(const mutate of [
    r=>{r.verdict='late'},r=>{r.firstMatch=null},r=>{r.beforeMatches=2},
    r=>{r.gapSeconds=0},r=>{r.checks[0].eligible=false},r=>{r.checks[1].secondsToDeparture=1},
    r=>{r.checks.pop()},r=>{r.checks.reverse()},r=>{r.firstLater=r.lastBefore},
  ]){
    const stale=structuredClone(result)
    mutate(stale.rows[0])
    assert.equal(checkedAssessment(week,stale),null)
  }
})

test('a later unconfirmed check cannot preserve an earlier match as the verdict',()=>{
  const week=checkedPilotWeek(parseMonitor(example,'local'))
  const prior=week.observations[1]
  const atCutoff=week.observations[2]
  const inspect=observations=>checkedAssessment({...week,observations},undefined).rows[0]
  assert.equal(inspect([atCutoff]).verdict,'late')
  assert.equal(inspect([prior,{...prior,published:'2026-12-11'},atCutoff]).verdict,'interrupted')
  assert.equal(inspect([{...prior,version:'2026-12-01',published:'2026-12-01'}]).verdict,'stale')
  assert.equal(inspect([{...prior,start:'2026-12-13'}]).verdict,'outsideWindow')
  assert.equal(inspect([{...prior,published:null}]).verdict,'noSignal')
  assert.equal(inspect([{...prior,evidence:null}]).verdict,'noCapture')
  const absent=structuredClone(atCutoff)
  absent.evidence.results[0]={outcome:'noService',records:[]}
  assert.equal(inspect([absent]).verdict,'noService')
  assert.equal(inspect([prior,absent]).verdict,'mixed')
  assert.equal(inspect([{...prior,checked:'2026-12-15T00:00:00Z',localDate:'2026-12-15'}]).verdict,'gap')
})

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
