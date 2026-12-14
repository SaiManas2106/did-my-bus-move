import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {weekFixture} from './transitionFixture.mjs'
import {parseMonitor,checkedPublicationLag} from '../src/monitor.ts'
import {checkedPilotWeek} from '../src/Transition.ts'
import {checkedVerification,verificationState} from '../src/TransitionVerification.ts'

const fixture=weekFixture()
const read=data=>checkedVerification(parseMonitor(data,'local'))
const clone=()=>structuredClone(fixture)
const changedHash='f'.repeat(64)

test('verified archive and actual dated checks are separate, with a strict Stockholm cutoff',async()=>{
  const result=await read(fixture)
  assert.deepEqual(result,fixture.pilotVerification)
  assert.deepEqual(result.baseline.rows.map(r=>r.trips),[1,1,1,1,1,3,3,1,1])
  const first=result.rows[0]
  assert.equal(first.state,'verified')
  assert.deepEqual(first.lastBefore,{id:fixture.events[1].id,state:'verified'})
  assert.deepEqual(first.lastLater,{id:fixture.events[0].id,state:'verified'})
  assert.equal(first.beforeCount,1)
  assert.equal(first.laterCount,1)
  assert.equal(verificationState(first,'open'),'provisional')
  assert.equal(verificationState(first,'closed'),'verified')
  for(const row of result.rows.slice(1)){
    assert.equal(row.state,'pending')
    assert.equal(row.beforeCount,0)
    assert.equal(verificationState(row,'open'),'pending')
    assert.equal(verificationState(row,'closed'),'missed')
  }
})

test('old records without the second reading are never backfilled from a matching ZIP',async()=>{
  const data=clone()
  delete data.events[1].pilotVerification
  assert.equal(await read(data),null)
  const first=data.pilotVerification.rows[0]
  first.lastBefore.state=first.state='unmeasured'
  first.beforeCount=0
  assert.deepEqual(await read(data),data.pilotVerification)
  delete data.events[0].pilotVerification
  first.lastLater.state='unmeasured'
  first.laterCount=0
  assert.deepEqual(await read(data),data.pilotVerification)
  for(const missing of [undefined,null]){
    data.pilotVerification=missing
    assert.equal(await read(data),null)
    assert.deepEqual(checkedPilotWeek(data),data.pilotWeek)
  }
})

test('altered proof, chronology and count claims cannot be promoted in the local monitor',async()=>{
  for(const change of [
    d=>{d.pilotVerification.format='pilot-verification/2'},
    d=>{d.pilotVerification.baseline=null},
    d=>{d.pilotVerification.baseline.sha256=changedHash},
    d=>{d.pilotVerification.baseline.captureSha256=changedHash},
    d=>{d.pilotVerification.baseline.version='2026-12-09'},
    d=>{d.pilotVerification.baseline.rows.pop()},
    d=>{d.pilotVerification.baseline.rows[0].trips=true},
    d=>{d.pilotVerification.baseline.rows[5].trips=1},
    d=>{d.pilotVerification.baseline.rows[0].nearby=1},
    d=>{d.pilotVerification.baseline.rows[0].state='disagrees'},
    d=>{d.pilotVerification.baseline.rows[2].other=true},
    d=>{d.pilotVerification.rows.reverse()},
    d=>{d.pilotVerification.rows[0].lastBefore.id=d.events[0].id},
    d=>{d.pilotVerification.rows[0].beforeCount=2},
    d=>{d.pilotVerification.rows[0].laterCount=0},
    d=>{d.pilotVerification.rows[0].departure='05:29'},
    d=>{d.pilotVerification.rows[1].state='verified'},
    d=>{d.events[0].pilotVerification=null},
    d=>{d.events[1].pilotVerification.format='pilot-cross-check/2'},
    d=>{d.events[1].pilotVerification.rows[0].state='provisional'},
    d=>{d.events[1].pilotVerification.rows[0].trips=-1},
    d=>{d.events[1].pilotVerification.rows[1].nearby=0.25},
    d=>{d.events[1].pilotVerification.version='2026-12-09'},
    d=>{d.events[1].pilotVerification.sha256=changedHash},
    d=>{d.events[1].pilotVerification.captureSha256=changedHash},
    d=>{d.events[1].pilotVerification.rows[6].trips=2},
    d=>{d.events[1].pilotVerification.rows[8].state='outside'},
    d=>{d.events[1].pilotVerification.rows[8].state='unconfirmed'},
    d=>{d.simulation=true},
  ]){
    const data=clone()
    change(data)
    assert.equal(await read(data),null,String(change))
    assert.deepEqual(checkedPilotWeek(data),fixture.pilotWeek)
    assert.deepEqual(checkedPublicationLag(data),fixture.publicationLag)
  }
  assert.equal(await checkedVerification({...fixture,mode:'demo'}),null)
})

test('changing a captured trip and its observation still breaks the event SHA-256',async()=>{
  const data=clone()
  data.events[1].pilotEvidence.results[0].records[0].trip='different'
  data.pilotWeek.observations[1].evidence.results[0].records[0].trip='different'
  assert.deepEqual(checkedPilotWeek(data),data.pilotWeek)
  assert.equal(await read(data),null)
})

test('a same-day reissue binds the verification to the second comparison input',async()=>{
  const data=clone()
  const event=data.events[0]
  event.report=true
  event.status=data.publicationLag.observations[2].status=data.pilotWeek.observations[2].status='reissued'
  event.inputs=[changedHash,event.pilotEvidence.sha256]
  assert.deepEqual(await read(data),data.pilotVerification)
  event.inputs.reverse()
  assert.equal(await read(data),null)
})

test('a later match cannot conceal disagreement, uncertainty or a damaged earlier check',async()=>{
  for(const state of ['disagrees','uncertain','invalid']){
    const data=clone()
    const before=data.events[1].pilotVerification
    if(state==='invalid')before.captureSha256=changedHash
    else before.rows[0]={state,trips:1,nearby:state==='uncertain'?1:0}
    assert.equal(await read(data),null)
    const row=data.pilotVerification.rows[0]
    row.lastBefore.state=state
    row.beforeCount=0
    row.state='mixed'
    assert.deepEqual(await read(data),data.pilotVerification)
    assert.equal(verificationState(row,'closed'),'mixed')
  }
})

test('a timetable match needs a current publication, unbroken history and a before-departure check',async()=>{
  // Exercise actual Python storage and capture with a synthetic clock. A
  // second reader can agree on the bytes even when no timely proof exists.
  const source=`
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from monitor.demo import archived
from monitor.lag import publication_lag
from monitor.run import check
from monitor.store import Store
out=[]
for stamp,published in [
    ('2026-12-14T04:27:59Z','2026-12-10'),
    ('2026-12-14T04:28:00Z','2026-12-10'),
    ('2026-12-14T04:00:00Z','2026-12-11'),
    ('2026-12-15T03:00:00Z','2026-12-10'),
    ('2026-12-14T04:28:00Z','2026-12-11'),
    ('2026-12-14T10:50:00Z',None),
]:
    with TemporaryDirectory() as folder:
        db=Store(Path(folder))
        check(db,fetch=archived('20261210'),advertised=lambda:published,
              now=datetime.fromisoformat(stamp),capture_week=True)
        data=db.status(include_week=True)
        out.append({**data,'publicationLag':publication_lag(data)})
print(json.dumps(out))
`
  const samples=JSON.parse(execFileSync('python',['-X','utf8','-c',source],{encoding:'utf8'}))
  for(const [i,state] of ['verified','late','unverifiedSource','missed','missed','missed'].entries()){
    const data=samples[i]
    const report=await read(data)
    assert.deepEqual(report,data.pilotVerification)
    assert.equal(report.rows[0].state,state)
    assert.equal(report.baseline.rows[0].state,'verified')
    assert.equal(report.rows[0].beforeCount,i===0?1:0)
    if(i>=4){
      // The first same-day observation was at or after departure. Its
      // timestamp closes the window even without a verified publication.
      assert.equal(report.rows[0].lastBefore,null)
      assert.deepEqual(report.rows[0].lastLater,{id:data.events[0].id,state:'unverifiedSource'})
      assert.equal(report.rows[0].laterCount,0)
      for(const invalid of ['pending','late','verified']){
        const stale=structuredClone(data)
        stale.pilotVerification.rows[0].state=invalid
        assert.equal(await read(stale),null)
      }
    }
  }
  const clipped=clone()
  clipped.historyPruned=clipped.publicationLag.historyPruned=clipped.pilotWeek.historyPruned=true
  // The oldest retained record is still before the first service day.
  assert.deepEqual(await read(clipped),clipped.pilotVerification)
  const partial=samples[0]
  partial.historyPruned=partial.publicationLag.historyPruned=partial.pilotWeek.historyPruned=true
  assert.equal(await read(partial),null)
  partial.pilotVerification.rows[0].state='partialHistory'
  assert.deepEqual(await read(partial),partial.pilotVerification)
})
