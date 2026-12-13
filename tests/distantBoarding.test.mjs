import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {checkBoarding} from '../src/boarding.ts'
import {distantBoarding} from '../src/distantBoarding.ts'
import {journeyFrom} from '../src/savedJourneys.ts'
import {preview} from '../src/notice.ts'
import {parseReport} from '../src/report.ts'

// Build from the original slices. A clean checkout has no public comparisons.
// Independently enumerate services explicitly enabled on each actual date.
const raw=execFileSync('python',['-X','utf8','-c',`
import csv, io, json, zipfile
from datetime import date
from pathlib import Path
from engine.report import compare_feeds
files=[Path('validation/independent/fixtures')/f'blekinge-{s}.zip' for s in ('20261203','20261210')]
dates=(date(2026,12,18),date(2026,12,25))
report=compare_feeds(*files,[dates],routes={'500','630'},agency='Blekingetrafiken')
report['source']='archive'
service=[]
reverse_days=[]
for path,day in zip(files,dates,strict=True):
    with zipfile.ZipFile(path) as archive:
        def records(name):
            with io.TextIOWrapper(archive.open(name+'.txt'),encoding='utf-8-sig') as file:
                return list(csv.DictReader(file))
        agencies={r['agency_id'] for r in records('agency') if r['agency_name']=='Blekingetrafiken'}
        routes={r['route_id']:r['route_short_name'] for r in records('routes') if r['agency_id'] in agencies}
        stamp=day.strftime('%Y%m%d')
        exceptions=records('calendar_dates')
        trips=records('trips')
        active={r['service_id'] for r in exceptions
                if r['date']==stamp and r['exception_type']=='1'}
        assert not any(r['service_id'] in active and r['date']==stamp and r['exception_type']=='2'
                       for r in exceptions)
        assert not any(r['friday']=='1' and r['start_date']<=stamp<=r['end_date'] for r in records('calendar'))
        service.append({line:sorted(r['trip_id'] for r in trips
                       if r['service_id'] in active and routes.get(r['route_id'])==line) for line in ['500','630']})
        # Check the two unqualified columns on p. 3 of the 630 publication.
        bus={t['trip_id']:t['service_id'] for t in trips if routes.get(t['route_id'])=='630'}
        calls=[c for c in records('stop_times') if c['stop_id']=='740032600' and c['trip_id'] in bus
               and c['departure_time'] in ('06:22:00','06:20:00')]
        reverse_days.append({d:sorted(c['departure_time'] for c in calls if any(
            r['service_id']==bus[c['trip_id']] and r['date']==d and r['exception_type']=='1'
            for r in exceptions)) for d in ('20261211','20261218')})
print(json.dumps([report,service,reverse_days]))
`],{cwd:new URL('../',import.meta.url),encoding:'utf8'})
const [data,service,reverseDays]=JSON.parse(raw)
const archive=parseReport(data)
const printed=JSON.parse(readFileSync(new URL('../validation/independent/printed.json',import.meta.url)))
const scope={agency:'Blekingetrafiken',oldDate:'2026-12-18',newDate:'2026-12-25'}
const berg='740000572', fage='740001062', jamjo='740000333', jams='740000488', puka='740032600'
const minutes=s=>Number(s.slice(0,2))*60+Number(s.slice(3))
const south={...scope,route:'500',from:'Bergkvara busstation',to:'Fågelmara',at:minutes('06:37')*60}
const west={...scope,route:'630',from:'Jämshög',to:'Pukaviks rondell',at:minutes('05:24')*60}
const direct=(r,q=south,a=berg,b=fage)=>distantBoarding(r,q,a,b)

function changes(mutator) {
  const result=structuredClone(archive)
  mutator(result)
  return result
}

function earlierOrLater(r,side,line) {
  return r.rows.filter(row=>row.route===line && row[side]).map(row=>row[side])
}

test('calendar exceptions explicitly enable every trip in the comparison on the two service dates',()=>{
  for (const [i,side] of ['before','after'].entries()) for(const route of ['500','630']) {
    const trips=earlierOrLater(archive,side,route)
    assert.equal(trips.length,route==='500'?[20,6][i]:[12,15][i])
    assert.deepEqual(trips.map(t=>t.id).sort(),service[i][route])
  }
})

test('holiday gaps are file comparisons only and cannot create a saved journey or alert draft',()=>{
  for(const q of [south,west]){
    const result=checkBoarding(archive,q)
    assert.equal(result.reason,'distant')
    assert.equal(journeyFrom(q,result),null)
    const {agency,route,from,to,at}=q
    const saved={agency,route,from,to,at,weekday:5,originId:result.originId,destinationId:result.destinationId}
    const finding={date:q.newDate,decision:'warn',issue:null,result}
    const now=Date.parse('2026-12-24T11:00:00Z')
    assert.deepEqual(preview(null,saved,'demo',finding,now),{state:'blocked',draft:null})
  }
})

test('both calendar editions distinguish the two morning columns on line 630',()=>{
  assert.equal(reverseDays.length,2)
  for (const days of reverseDays) assert.deepEqual(days,{'20261211':['06:22:00'],'20261218':['06:20:00']})
})

test('all originally held line 500 and verified 630 gaps use dated direct services from the correct grid',()=>{
  const counts={}
  for (const [route,pairs] of [
    ['500',[[berg,fage],[fage,jamjo],[jamjo,fage],[fage,berg]]],
    ['630',[[jams,puka],[puka,jams]]],
  ]) {
    const grid=printed.grids[route]
    const path=route==='500'?[berg,fage,jamjo]:[null,jams,null,puka]
    for (const [from,to] of pairs) {
      const i=path.indexOf(from), j=path.indexOf(to)
      const dir=i<j?'forward':'reverse'
      const pos=dir==='forward'?i:path.length-1-i
      const departures=block=>grid[block][dir].flatMap(p=>p.columns.map(c=>minutes(c.split(' ')[pos])*60))
      const expected=departures('sunday')
      for (const at of departures('from14')) {
        const q={...scope,route,from:grid.stops[i],to:grid.stops[j],at}
        const result=checkBoarding(archive,q)
        const evidence=direct(archive,q,from,to)
        if (from===puka && at===minutes('06:22')*60) {
          assert.equal(result.reason,'publication')
          assert.equal(evidence,null)
          continue
        }
        if (expected.some(t=>Math.abs(at-t)<=7200)) {
          assert.equal(evidence,null)
          assert.equal(result.reason,expected.includes(at)?'retained':'absent')
          assert.equal(result.distant,undefined)
          continue
        }
        assert.equal(result.decision,'warn')
        assert.equal(result.reason,'distant')
        assert.equal(result.earlier,null)
        assert.equal(result.later,null)
        assert.equal(result.newId,null)
        assert.equal(result.sameMinute,0)
        assert.equal(result.anchors,1)
        assert.deepEqual(result.distant,evidence)
        assert.equal(evidence.notice,printed.notices.holiday.url)
        assert.equal(evidence.grid,printed.sources[route].url+'#page='+grid.sunday[dir][0].page)
        assert.deepEqual(evidence.departures.map(d=>d.at),expected)
        for(const departure of evidence.departures) {
          const t=earlierOrLater(archive,'after',route).find(trip=>trip.id===departure.id)
          const a=t.stopIds.indexOf(from), b=t.stopIds.indexOf(to)
          assert.ok(a>=0 && a<b && t.calls[a][3] && t.calls[b][4])
          assert.equal(t.calls[a][2],departure.at)
        }
        counts[route]=(counts[route]??0)+1
      }
    }
  }
  assert.deepEqual(counts,{'500':14,'630':4})
})

test('direction is proved on every record, including a pair outside the original study',()=>{
  const through={...south,to:'Jämjö centrum'}
  assert.equal(checkBoarding(archive,through).reason,'distant')
  assert.deepEqual(direct(archive,through,berg,jamjo),direct(archive))
  assert.equal(direct(archive,through,berg,fage),null)
  assert.equal(direct(archive,south,fage,berg),null)
  assert.equal(direct(archive,{...south,at:south.at+60}),null)
  assert.equal(direct(archive,{...south,at:south.at+1}),null)
  assert.equal(direct(archive,{...south,at:0}),null)
  assert.equal(direct(archive,{...south,to:'Sandås'},berg,'740052041'),null)
  const raw={...west,from:'Jämshög Bygatan'}
  assert.deepEqual(checkBoarding(archive,raw).distant,direct(archive,west,jams,puka))
  assert.equal(direct(archive,{...raw,from:'Jämshög centrum'},jams,puka),null)
})

test('the 119-minute option stays nearby and a night run cannot become a daytime option',()=>{
  const reverse={...west,from:west.to,to:west.from,at:minutes('07:03')*60}
  const answer=checkBoarding(archive,reverse)
  assert.equal(answer.later-reverse.at,119*60)
  assert.equal(answer.reason,'absent')
  assert.equal(direct(archive,reverse,puka,jams),null)
  const morning={...reverse,at:minutes('06:20')*60}
  const evidence=checkBoarding(archive,morning).distant
  assert.equal(evidence.departures.length,7)
  assert.equal(evidence.departures.at(-1).at,minutes('21:02')*60)
  const damaged=changes(r=>{earlierOrLater(r,'after','630').find(t=>t.time>86400).calls[1][5]=false})
  assert.equal(checkBoarding(parseReport(damaged),morning).decision,'held')
})

test('trip identifiers, row order and quality case order do not decide who replaces a trip',()=>{
  const reversed=changes(r=>{
    r.rows.reverse()
    r.quality.cases.reverse()
    for (const c of r.quality.cases) c.rows=c.rows.map(i=>r.rows.length-1-i).reverse()
    for (const row of r.rows) {
      for (const t of [row.before,row.after]) if (t) t.id='other-'+t.id
      row.alternatives=row.alternatives.map(id=>'other-'+id).reverse()
    }
    r.hashes=['a'.repeat(64),'b'.repeat(64)]
  })
  for (const q of [south,west]) {
    const actual=checkBoarding(parseReport(reversed),q)
    const expected=checkBoarding(archive,q)
    assert.deepEqual(actual.distant.departures,expected.distant.departures.map(d=>({...d,id:'other-'+d.id})))
    assert.equal(actual.newId,null)
  }
})

test('a different date, agency, source or calendar never inherits the exception',()=>{
  for(const scope of [
    {oldDate:'2026-12-11'},{newDate:'2026-12-26'},{newDate:'2027-01-01'},
    {agency:'Another operator'},{route:'501'},
  ]) assert.equal(direct(archive,{...south,...scope}),null)
  for(const mutate of [
    r=>{r.source='local'},r=>{r.source='synthetic'},r=>{r.board=south.from},
    r=>{delete r.quality},r=>{r.quality.versions[0]=null},r=>{r.quality.versions[1]='2026-12-11'},
    r=>{r.quality.coverage[1][1]='2026-12-24'},r=>{r.quality.coverage[0][0]='2026-12-19'},
    r=>{r.hashes[1]=r.hashes[0]},r=>{r.pairs[0][1]='2026-12-26'},
    r=>{r.through=[{route:'500'}]},r=>{r.rows[0].oldDate='2026-12-11'},
    r=>{r.quality.cases[0].kind='coverage'},r=>{r.quality.cases[0].kind='conflict'},
  ]) assert.equal(direct(changes(mutate)),null,mutate.toString())
})

test('every line trip matters, including records in the opposite direction and past midnight',()=>{
  for(const [q,a,b] of [[south,berg,fage],[west,jams,puka]]) {
    for(const [index,row] of archive.rows.entries()) if (row.route===q.route) {
      for (const side of ['before','after']) if (row[side]) {
        const missing=changes(r=>{r.rows[index][side]=null})
        assert.equal(direct(missing,q,a,b),null,side+' '+index)
        const altered=changes(r=>{r.rows[index][side].calls[1][2]+=1})
        assert.equal(direct(altered,q,a,b),null,side+' '+index)
      }
    }
  }
})

test('a filtered schedule still passing the report parser cannot prove absence',()=>{
  const r=changes(r=>{
    const i=r.rows.findIndex(row=>row.route==='500' && row.kind==='removed' && row.before.time>south.at)
    r.rows.splice(i,1)
    r.counts.removed--
    for (const c of r.quality.cases) c.rows=c.rows.map(k=>k>i?k-1:k)
  })
  assert.equal(checkBoarding(parseReport(r),south).reason,'no_nearby')
  const duplicate=changes(r=>{
    const row=structuredClone(r.rows.find(row=>row.route==='500' && row.kind==='removed'))
    row.before.id='second-record'
    r.rows.push(row)
    r.counts.removed++
  })
  assert.equal(checkBoarding(parseReport(duplicate),south).decision,'held')
})

test('uncertain, conflicting, restricted, extra and duplicate records cannot support a warning',()=>{
  for(const mutate of [
    t=>{t.stopIds[3]=t.stopIds[4]},t=>{t.stopIds[3]='unknown'},t=>{t.calls[3][0]='Different stop'},
    t=>{t.calls[4][3]=false},t=>{t.calls[14][4]=false},t=>{t.calls[14][5]=false},
    t=>{t.calls[4][1]=null},t=>{t.calls[4][2]=null},t=>{t.calls[4][2]+=60},
    t=>{t.calls[4][2]=south.at},t=>{t.agency='Different operator'},t=>{t.direction='1'},
    t=>{t.calls.splice(7,1);t.stopIds.splice(7,1)},t=>{t.headsign='A different destination'},
    t=>{t.calls.reverse();t.stopIds.reverse()},
  ]) {
    const damaged=changes(r=>mutate(earlierOrLater(r,'after','500').find(t=>t.stopIds[4]===berg)))
    assert.equal(direct(damaged),null,mutate.toString())
  }
  for(const mutate of [
    r=>{r.rows[1].alternatives=[]},r=>{r.rows[1].alternatives.push(r.rows[1].alternatives[0])},
    r=>{r.rows[1].alternatives.push('other')},r=>{r.rows[0].reason='coverage_gap'},
    r=>{r.rows[1].reason='duplicate'},r=>{r.rows[1].reason='unreliable_time'},
    r=>{r.rows[1].before.id=r.rows[0].before.id},
    r=>{r.rows[1].alternatives=[r.rows.find(row=>row.kind==='unchanged').after.id]},
  ]) assert.equal(direct(changes(mutate)),null,mutate.toString())
})
