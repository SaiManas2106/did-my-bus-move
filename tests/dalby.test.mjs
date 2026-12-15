import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {parseReport} from '../src/report.ts'
import {passDalby} from '../validation/departures/dalby.mjs'

const source = `from validation.departures.predict import archive, HERE, FILES, DATES, compact
print(compact(archive([HERE/'fixtures'/f'blekinge-{s}.zip' for s in FILES],'5',DATES[1])[0]))`
const report = parseReport(JSON.parse(execFileSync('python',['-X','utf8','-c',source],{maxBuffer:20*1024*1024})))
const observed = JSON.parse(readFileSync(new URL('../validation/departures/dalby.json', import.meta.url)))
const origins = ['Bergåsa station','NKT Arena Karlskrona','Dalby']
const at = value=>Number(value.slice(0,2))*3600+Number(value.slice(3))*60
const query=(i,t)=>({route:'5',agency:'Blekingetrafiken',oldDate:'2026-12-18',newDate:'2027-01-01',
  from:origins[i],to:i===1?'Roslundavägen':'Nättraby hörnet',at:at(t)})

test('each dated direct itinerary supports only its permitted timed segments in either row order',()=>{
  const reversed=structuredClone(report)
  reversed.rows.reverse()
  for(const item of reversed.quality.cases)item.rows=item.rows.map(i=>reversed.rows.length-1-i)
  const minutes=origins.map(()=>new Set())
  for(const window of observed.searches.filter(w=>w.day==='2026-12-18')){
    for(const [,clocks] of window.journeys){
      const offset=window.origin==='D'?2:0
      for(let i=offset;i<3;i++){
        const q=query(i,clocks[i-offset])
        assert.equal(passDalby(report,q),'changed')
        assert.equal(passDalby(reversed,q),'changed')
        minutes[i].add(q.at)
      }
    }
  }
  assert.deepEqual(minutes.map(s=>s.size),[45,45,47])
  assert.equal(observed.passengerAlerts,false)
})

test('the 22:25 path never supplies a decision, including intermediate boardings',()=>{
  for(const [i,t] of ['22:32','22:41','22:48'].entries())assert.equal(passDalby(report,query(i,t)),null)
  assert.equal(passDalby(report,{...query(0,'22:25'),from:'Karlskrona centrum'}),null)
  assert.equal(passDalby(report,query(0,'22:02')),'changed')
})

test('no authority for the express bypass, unrelated branches or reverse travel',()=>{
  assert.equal(passDalby(report,query(0,'15:06')),null)
  assert.equal(passDalby(report,query(0,'07:41')),null)
  assert.equal(passDalby(report,query(1,'14:34')),null)
  assert.equal(passDalby(report,query(2,'05:10')),'changed')
  assert.equal(passDalby(report,query(0,'07:59')),'changed')
  for(const edit of [{route:'15'},{agency:'Another operator'},{oldDate:'2026-12-19'},
    {newDate:'2026-12-25'},{at:at('06:18')+1},{from:'Nättraby Dalby'},
    {from:'Nättraby hörnet',to:'Dalby'},{to:'Roslundavägen'}]){
    assert.equal(passDalby(report,{...query(2,'06:18'),...edit}),null)
  }
})

test('unverified sources, new notices and filtered reports fail closed',()=>{
  const q=query(1,'06:09')
  for(const edit of [
    r=>{r.source='local'},r=>{r.hashes[1]='0'.repeat(64)},r=>{r.quality.versions.reverse()},
    r=>{r.pairs[0].reverse()},r=>{r.rows.pop()},r=>{r.through=[{}]},
    r=>{r.quality.cases.push({kind:'notice'})},r=>{r.rows[0].route='55'}
  ]){
    const changed=structuredClone(report)
    edit(changed)
    assert.equal(passDalby(changed,q),null)
  }
})

test('the complete source must agree on each trip, station, permission and handoff',()=>{
  const q=query(0,'06:00')
  for(const edit of [
    (first,next)=>{next.time+=60},
    (first,next)=>{next.stopIds[0]='740011166'},
    (first,next)=>{next.calls[6][4]=false},
    (first,next)=>{next.calls[0][3]=false},
    first=>{first.calls[5][3]=false},
    first=>{first.calls.at(-1)[5]=false},
    first=>{first.agency='Different'},
    (first,next,later)=>{later.calls[5][2]=q.at},
    (first,next,later)=>{later.stopIds[5]=later.stopIds[4]},
    (first,next,later,all)=>{all.rows[0].after=structuredClone(later)}
  ]){
    const changed=structuredClone(report)
    const first=changed.rows.find(r=>r.before?.time===at('05:53')).before
    const next=changed.rows.find(r=>r.before?.time===at('06:18') && r.before.from==='Nättraby Dalby').before
    const later=changed.rows.find(r=>r.after?.time===at('08:44')).after
    edit(first,next,later,changed)
    assert.equal(passDalby(changed,q),null)
  }
})

test('planner replay rejects missing, repeated and disputed observations',()=>{
  execFileSync('python',['-X','utf8','-c',`from validation.departures.dalby_planner import verify, FILE
import json
for change in ['missing','duplicate','disputed','route']:
    data = json.loads(FILE.read_bytes())
    trips = data['searches'][0]['journeys']
    if change == 'missing':
        trips.pop()
    elif change == 'duplicate':
        trips[1] = trips[0]
    elif change == 'disputed':
        trips[0][1] = ['22:32', '22:41', '22:48', '22:50', '22:54']
    else:
        data['path'][0] = 'other'
    try:
        verify(data)
    except ValueError:
        continue
    raise AssertionError(change)`])
})
