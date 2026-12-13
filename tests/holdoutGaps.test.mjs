import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {checkBoarding} from '../src/boarding.ts'
import {distantBoarding} from '../src/distantBoarding.ts'
import {mondayEvidence} from '../src/mondayEvidence.ts'
import {parseReport} from '../src/report.ts'

// Generate reports in memory from both releases, independent of the app build.
// Inspect the original archive calls before applying a calendar or route filter.
const raw=execFileSync('python',['-X','utf8','-c',`
import csv, io, json, zipfile
from datetime import date
from pathlib import Path
from engine.report import compare_feeds
files=[Path('validation/holdout26/fixtures')/f'blekinge-{s}.zip' for s in ('20261125','20261209')]
out=[]
for d1,d2,lines in [(17,24,{'1','3'}),(7,14,{'2'})]:
    report=compare_feeds(*files,[(date(2026,12,d1),date(2026,12,d2))],routes=lines,agency='Blekingetrafiken')
    report['source']='archive'
    out.append(report)
for path in files:
    with zipfile.ZipFile(path) as archive:
        def rows(table):
            with io.TextIOWrapper(archive.open(table+'.txt'),encoding='utf-8-sig') as file:
                yield from csv.DictReader(file)
        clocks={'740032616': {'21:07:00','21:17:00'}, '740000588': {'17:43:00'}}
        hits=[r['trip_id'] for r in rows('stop_times') if r['departure_time'] in clocks.get(r['stop_id'],())]
        routes={r['route_id'] for r in rows('routes') if r['route_short_name']=='2'}
        trips={r['trip_id']:r['service_id'] for r in rows('trips') if r['route_id'] in routes}
        served={r['trip_id'] for r in rows('stop_times') if r['stop_id']=='740032616' and r['trip_id'] in trips}
        active={d:{r['service_id'] for r in rows('calendar_dates') if r['date']==d and r['exception_type']=='1'}
                for d in ('20261207','20261214')}
        out.append([hits,[sum(trips[k] in services for k in served) for services in active.values()]])
print(json.dumps(out))
`],{cwd:new URL('../',import.meta.url),encoding:'utf8',maxBuffer:8*1024*1024})
const [eveRaw,mondayRaw,...absence]=JSON.parse(raw)
const eve=parseReport(eveRaw), monday=parseReport(mondayRaw)
const printed=JSON.parse(readFileSync(new URL('../validation/holdout26/printed.json',import.meta.url)))
const clock=s=>Number(s.slice(0,2))*3600+Number(s.slice(3))*60
const clocks=s=>s.split(' ').map(clock)
const query=(route,from,to,minute)=>({
  agency:'Blekingetrafiken', route,from,to,at:clock(minute),
  oldDate:route==='2'?'2026-12-07':'2026-12-17',newDate:route==='2'?'2026-12-14':'2026-12-24',
})
const han='740032616', mja='740000588'
const west=query('2','Hanöhus','Mjällby centrum','21:07')
const east=query('2','Mjällby centrum','Hanöhus','17:43')
const val=query('1','Valjeviken','Nexövägen','05:32')
const school=query('3','Hjortakrokskolan','Furulundsgymnasiet','16:46')

function mutate(report,change) {
  const copy=structuredClone(report)
  change(copy)
  return copy
}
function reversed(report) {
  return parseReport(mutate(report,r=>{
    r.rows.reverse()
    for (const c of r.quality.cases) c.rows=c.rows.map(i=>r.rows.length-1-i)
  }))
}

test('Christmas Eve confirms 6 original holds and 4 behind the printed stop name',()=>{
  let found=0
  for (const [route,from,to,old,holiday,page] of [
    ['1','Valjeviken','Nexövägen','05:32 06:37','08:38 10:38 13:12 15:12 17:12 19:12 21:12',1],
    ['3','Hjortakrokskolan','Furulundsgymnasiet','16:46 17:46','10:00 11:00 12:00 13:00',1],
    ['3','Furulundsgymnasiet','Norra Kämpaslätten','16:50 17:50','10:04 11:04 12:04 13:04',1],
    ['3','Norra Kämpaslätten','Furulundsgymnasiet','18:10 19:10','11:30 12:30 13:30 14:30',3],
    ['3','Furulundsgymnasiet','Hjortakrokskolan','18:23 19:23','11:43 12:43 13:43 14:43',3],
  ]) {
    for(const minute of old.split(' ')) {
      const q=query(route,from,to,minute)
      const answer=checkBoarding(eve,q)
      assert.equal(answer.decision,'warn')
      assert.equal(answer.reason,'distant')
      assert.equal(answer.distant.service,'saturdayNoNight')
      assert.equal(answer.distant.grid,printed.sources['04Solvesborg-'+route].url+'#page='+page)
      assert.equal(answer.anchors,1)
      assert.equal(answer.sameMinute,0)
      assert.equal(answer.earlier,null)
      assert.equal(answer.later,null)
      assert.equal(answer.newId,null)
      assert.deepEqual(answer.distant.departures.map(d=>d.at),clocks(holiday))
      for(const {id,at} of answer.distant.departures) {
        const trip=eve.rows.find(r=>r.after?.id===id).after
        const a=trip.stopIds.indexOf(answer.originId), b=trip.stopIds.indexOf(answer.destinationId)
        assert.ok(a>=0 && a<b && trip.calls[a][3] && trip.calls[b][4])
        assert.equal(trip.calls[a][2],at)
        assert.ok(Math.abs(at-q.at)>7200)
      }
      const full=name=>name==='Norra Kämpaslätten'?name+' Sölvesborg':name
      assert.deepEqual(checkBoarding(eve,{...q,from:full(from),to:full(to)}).distant,answer.distant)
      found++
    }
  }
  assert.equal(found,10)
})

test('normal nearby service and unverified stop pairs do not invoke the distant exception',()=>{
  const q={...val,at:clock('07:37')}
  const result=checkBoarding(eve,q)
  assert.equal(result.reason,'absent')
  assert.equal(result.later,clock('08:38'))
  assert.equal(result.distant,undefined)
  assert.equal(distantBoarding(eve,q,'740035431','740035437'),null)
  assert.equal(distantBoarding(eve,{...val,at:val.at+60},'740035431','740035437'),null)
  assert.equal(distantBoarding(eve,{...school,to:'Södra Kämpaslätten'},'740032694','740078426'),null)
  assert.equal(distantBoarding(eve,{...val,from:val.to,to:val.from},'740035437','740035431'),null)
})

test('reject a lost trip, broken loop or conflicting record in either direction',()=>{
  for (const [q,a,b,marker,total] of [[val,'740035431','740035437','740035431',24],
      [school,'740032694','740032695','740078425',18]]) {
    let count=0
    const copy=structuredClone(eve)
    for (const row of copy.rows) for (const side of ['before','after']) {
      const t=row[side]
      if (!t || row.route!==q.route || !t.stopIds.includes(marker)) continue
      row[side]=null
      assert.equal(distantBoarding(copy,q,a,b),null)
      row[side]=t
      t.calls[1][5]=false
      assert.equal(distantBoarding(copy,q,a,b),null)
      t.calls[1][5]=true
      count++
    }
    assert.equal(count,total)
  }
  for(const edit of [
    t=>{t.stopIds[3]=t.stopIds[4]}, t=>{t.calls[3][2]+=60}, t=>{t.calls[6][3]=false},
    t=>{t.calls[11][4]=false}, t=>{t.calls[3][0]='Similar stop'}, t=>{t.headsign='A different town'},
  ]) {
    const bad=mutate(eve,r=>edit(r.rows.find(row=>row.after?.stopIds.includes('740035431')).after))
    assert.equal(distantBoarding(bad,val,'740035431','740035437'),null)
  }
})

test('a shared line number cannot conceal an extra local stop in another town',()=>{
  for(const edit of [
    t=>{t.stopIds[2]='740032694'},t=>{t.calls[2][0]='Norra Kämpaslätten'},t=>{t.stopIds[2]='740078426'},
  ]) {
    const report=mutate(eve,r=>edit(r.rows.find(row=>row.route==='3' && row.after &&
      !row.after.stopIds.includes('740078425')).after))
    assert.equal(distantBoarding(report,school,'740032694','740032695'),null)
  }
})

test('missing Monday trips are absent before applying calendars, and only dated direct options are shown',()=>{
  assert.deepEqual(absence,[[[],[31,31]],[[],[31,31]]])
  for (const q of [west,{...west,at:clock('21:17')},east]) {
    const answer=checkBoarding(monday,q)
    assert.equal(answer.decision,'missing')
    assert.equal(answer.reason,'unavailable')
    assert.equal(answer.anchors,0)
    assert.equal(answer.sameMinute,0)
    for (const k of ['oldId','newId','earlier','later']) assert.equal(answer[k],null)
    assert.equal(answer.monday.grid,printed.sources['04Solvesborg-2'].url+'#page='+(q===east?5:2))
    for (const side of ['before','after']) {
      const listed=answer.monday[side]
      assert.deepEqual(listed.map(t=>t.at),clocks(q===east?'16:20 17:20 18:20 19:20':'19:41'))
      assert.deepEqual(listed.map(t=>t.arrival),clocks(q===east?'16:29 17:29 18:29 19:29':'19:52'))
      for (const option of listed) {
        const t=monday.rows.find(r=>r[side]?.id===option.id)[side]
        const a=t.stopIds.indexOf(answer.originId), b=t.stopIds.indexOf(answer.destinationId)
        assert.ok(a>=0 && a<b)
        assert.equal(t.calls[a][2],option.at)
        assert.equal(t.calls[b][1],option.arrival)
        assert.ok(Math.abs(q.at-option.at)<=7200)
      }
    }
  }
})

test('no Monday annotation for other minutes, opposite direction, incomplete or amended schedules',()=>{
  assert.equal(mondayEvidence(monday,west,mja,han),null)
  for(const at of clocks('20:12 20:22 21:06 21:08 19:41'))
    assert.equal(mondayEvidence(monday,{...west,at},han,mja),null)
  for (const change of [
    r=>{r.rows.pop()}, r=>{r.rows[0].reason='coverage_gap'},r=>{r.rows[0].before.agency='other'},
    r=>{r.quality.cases.push({route:'2',kind:'timing'})},
  ]) assert.equal(mondayEvidence(mutate(monday,change),west,han,mja),null)
  for (const side of ['before','after']) for (const edit of [
    (t,i)=>{t.calls[i][2]=west.at}, (t,i)=>{t.calls[i][3]=false}, (t,i)=>{t.calls[i+1][5]=false},
    (t,i)=>{t.stopIds[i+1]=han}, (t,i)=>{t.calls[i+1][0]='Another station'},
  ]) {
    const r=mutate(monday,r=>{
      const t=r.rows.map(row=>row[side]).find(t=>t.stopIds.includes(han) && t.calls[t.stopIds.indexOf(han)][2]===clock('19:41'))
      edit(t,t.stopIds.indexOf(han))
    })
    assert.equal(mondayEvidence(r,west,han,mja),null)
  }
})

test('both kinds of evidence require correct publication dates and are independent of row order',()=>{
  for (const [report,q,proof,a,b] of [[eve,school,distantBoarding,'740032694','740032695'],[monday,west,mondayEvidence,han,mja]]) {
    assert.deepEqual(checkBoarding(reversed(report),q),checkBoarding(report,q))
    for (const change of [
      r=>{r.source='local'},r=>{r.source='synthetic'},r=>{r.board=q.from},
      r=>{r.quality.versions[0]=null},r=>{r.quality.versions[1]='2026-12-10'},
      r=>{r.quality.coverage[1][1]='2026-12-01'},r=>{r.hashes[1]=r.hashes[0]},
      r=>{r.through=[{route:q.route}]},r=>{r.pairs[0][0]='2026-11-30'},
    ]) assert.equal(proof(mutate(report,change),q,a,b),null)
    for (const changed of [{agency:'Another operator'},{newDate:'2026-12-25'},{oldDate:'2026-12-01'}])
      assert.equal(proof(report,{...q,...changed},a,b),null)
  }
})
