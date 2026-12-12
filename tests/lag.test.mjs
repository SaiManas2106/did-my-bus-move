import test from 'node:test'
import assert from 'node:assert/strict'
import {parseMonitor,checkedPublicationLag,pendingPublication} from '../src/monitor.ts'
import {lagFixture,pending,publication,resolved} from './lagFixture.mjs'

test('the browser independently reproduces the backend timing report across Stockholm midnight',()=>{
  const data=lagFixture(resolved)
  const report=checkedPublicationLag(parseMonitor(data,'local'))
  assert.deepEqual(report,data.publicationLag)
  assert.deepEqual(report.editions.map(e=>e.outcome),['superseded','accepted'])
  assert.deepEqual(report.editions.map(e=>e.waitSeconds),[null,30600])
  assert.equal(report.editions[1].spanSeconds,15520)
  assert.equal(report.transition.checksBefore,2)
  assert.equal(report.transition.checksOnOrAfter,3)
  assert.equal(report.transition.currentChecks,1)
  assert.equal(report.missingSignals,1)
  assert.equal(report.unusableChecks,1)
})

test('old manifests, simulated replays and inconsistent optional fields never change the alert inputs',()=>{
  const good=lagFixture(pending.slice(0,2))
  const copy=structuredClone(good)
  for(const change of [
    d=>{delete d.publicationLag}, d=>{d.publicationLag=null}, d=>{d.historyPruned=1},
    d=>{d.publicationLag.editions[0].outcome='accepted'},
    d=>{d.publicationLag.editions[0].waitSeconds=0},
    d=>{d.publicationLag.editions[0].spanSeconds=999},
    d=>{d.publicationLag.longestGapSeconds=5},
    d=>{d.publicationLag.transition.currentChecks=1},
    d=>{d.publicationLag.observations.reverse()},
    d=>{d.publicationLag.observations[0].acceptedVersion='2026-12-11'},
    d=>{d.publicationLag.unknown='unexpected field'},
    d=>{d.publicationLag.historyPruned=true},
    d=>{d.events[0].skipped=['2026-12-14']},
  ]){
    const changed=structuredClone(good)
    change(changed)
    const data=parseMonitor(changed,'local')
    assert.equal(checkedPublicationLag(data),null)
    assert.equal(pendingPublication(data),publication)
  }
  assert.equal(checkedPublicationLag(parseMonitor({...good,mode:'demo'},'demo')),null)
  assert.deepEqual(good,copy)
})

test('the browser keeps a remembered signal separate from an observed date after pruning',()=>{
  const data=lagFixture([pending[2]],{historyPruned:true,latestPublication:publication})
  const report=checkedPublicationLag(parseMonitor(data,'local'))
  assert.deepEqual(report,data.publicationLag)
  assert.equal(report.historyPruned,true)
  assert.equal(report.editions[0].firstSignal,null)
  assert.equal(report.editions[0].outcome,'unknown')
  assert.equal(report.editions[0].waitSeconds,null)
  const empty=lagFixture([])
  assert.deepEqual(checkedPublicationLag(parseMonitor(empty,'local')),empty.publicationLag)
})
