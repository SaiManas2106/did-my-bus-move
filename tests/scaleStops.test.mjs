import test,{after} from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdtempSync,readFileSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {parseReport} from '../src/report.ts'
import {resolvedQuery} from '../src/scaleStops.ts'

const dir=mkdtempSync(join(tmpdir(),'scale-identity-'))
after(()=>rmSync(dir,{recursive:true,force:true}))
const study=JSON.parse(readFileSync('validation/scale/result.json'))
const groups=study.groups.map((g,i)=>({...g,i,cases:g.cases.filter(c=>c.reason==='unknown_stop')}))
  .filter(g=>g.cases.length)
execFileSync('python',['-X','utf8','-c',`
from pathlib import Path
import sys
from validation.scale.predict import grids, archive, FILES, HERE, write_report
paths = [HERE/'fixtures'/f'blekinge-{s}.zip' for s in FILES]
plans = grids()
for group in sys.argv[2:]:
    report, issue = archive(plans[int(group)], paths)
    if issue:
        raise ValueError(issue)
    write_report(report, Path(sys.argv[1])/(group+'.json'))
`,dir,...groups.map(g=>String(g.i))],{timeout:120_000})
const reports=new Map(groups.map(g=>[g.route,parseReport(JSON.parse(readFileSync(join(dir,g.i+'.json'))))]))
const renamed=new Map([
  ['Amiralen','Karlskrona Amiralen'],['Kungsplan','Karlskrona Kungsplan'],
  ['Sturkövägen','Sturkövägen vägskäl E22'],['Motellet','Karlskrona Mariedal Motellet'],
  ['Tingsryd terminal','Tingsryd busstation'],['Karlshamns resecentrum','Karlshamn Resecentrum'],
  ['Ronneby resecentrum','Ronneby Resecentrum'],
])
function query(g,c=g.cases[0]){
  const [h,m]=c.time.split(':').map(Number)
  return Object.freeze({agency:'Blekingetrafiken',route:g.route,from:c.from,to:c.to,at:h*3600+m*60,
    oldDate:g.dates[0],newDate:g.dates[1]})
}
const supported=groups.filter(g=>!['4','8'].includes(g.route))
function patched(report,side,index,change){
  const row=structuredClone(report.rows[index])
  change(row[side],row)
  return {...report,rows:report.rows.with(index,row)}
}

test('retest translates 1104 of 1186 unknown names without creating an answer or editing either input',()=>{
  let mapped=0,held=0
  for(const g of groups){
    const report=reports.get(g.route)
    const snapshot=JSON.stringify(report)
    for(const c of g.cases){
      const q=query(g,c)
      const next=resolvedQuery(report,q)
      if(!supported.includes(g)){
        assert.equal(next,null,c.id)
        held++
        continue
      }
      assert.deepEqual(next,{...q,from:renamed.get(q.from)??q.from,to:renamed.get(q.to)??q.to},c.id)
      assert.notDeepEqual(next,q)
      assert.equal(resolvedQuery(report,next),null)
      mapped++
    }
    assert.equal(JSON.stringify(report),snapshot)
  }
  assert.deepEqual([mapped,held],[1104,82])
})

test('six identical station records in both extracts, with optional dated regional platform reconciliation',()=>{
  const counts=JSON.parse(execFileSync('python',['-X','utf8','-c',`
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from collections import defaultdict
import os, sys, json
from validation.holiday26.assisted import rows, require
from validation.scale.predict import HERE, FILES
# National name and coordinates, regional parent station and label.
stations = {
    '740031800': ('Karlskrona Amiralen','56.197291','15.644462','9021010001041000','Amiralen'),
    '740020510': ('Karlskrona Kungsplan','56.165202','15.586841','9021010001001000','Kungsplan'),
    '740022583': ('Sturkövägen vägskäl E22','56.184353','15.719820','9021010001139000','Sturkövägen'),
    '740024915': ('Karlskrona Mariedal Motellet','56.196749','15.611360','9021010001022000','Motellet'),
    '740000385': ('Tingsryd busstation','56.523997','14.975528','9021010063400000','Tingsryd terminal'),
    '740000073': ('Karlshamn Resecentrum','56.176512','14.868018','9021010093001000','Karlshamn Resecentrum'),
}
for stamp in FILES:
    with ZipFile(HERE/'fixtures'/f'blekinge-{stamp}.zip') as z:
        catalogue = list(rows(z,'stops'))
        for sid,(name,lat,lon,_,_) in stations.items():
            found = [(s['stop_id'],s['stop_name'],s['stop_lat'],s['stop_lon']) for s in catalogue
                     if s['stop_id']==sid or s['stop_name'].casefold()==name.casefold()]
            require(found==[(sid,name,lat,lon)], 'Ambiguous national station')
checked = 0
if archive := os.getenv('SCALE_BLEKINGE_ZIP'):
    require(sha256(Path(archive).read_bytes()).hexdigest() ==
            'a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341','Different regional edition')
    with ZipFile(archive) as z:
        stops = {r['stop_id']:r for r in rows(z,'stops')}
        for _,_,_,parent,label in stations.values():
            require(stops[parent]['stop_name']==label and stops[parent]['location_type']=='1','Different parent')
        routes = {r['route_id']:r['route_short_name'] for r in rows(z,'routes')}
        trips = {t['trip_id']:(t['service_id'],routes[t['route_id']]) for t in rows(z,'trips')}
        active = {(r['service_id'],r['date']) for r in rows(z,'calendar_dates') if r['exception_type']=='1'}
        calls = defaultdict(list)
        for t in rows(z,'stop_times'):
            s=stops[t['stop_id']]
            calls[t['trip_id']].append((s['parent_station'],s['platform_code']))
    for i,ids in [(0,['740031800','740020510']),(1,['740031800','740022583']),(6,['740000073']),
                  (10,['740000073','740000385']),(11,['740024915'])]:
        report=json.loads((Path(sys.argv[1])/f'{i}.json').read_bytes())
        for row in report['rows']:
            for key,day in [('before','oldDate'),('after','newDate')]:
                trip=row[key]
                if not trip:
                    continue
                for sid in ids:
                    if sid not in trip['stopIds']:
                        continue
                    service,route=trips[trip['id']]
                    require(route==row['route'] and (service,row[day].replace('-','')) in active,'Inactive trip')
                    bays=[bay for parent,bay in calls[trip['id']] if parent==stations[sid][3]]
                    require(len(bays)==1 and bays[0],'Missing or repeated regional bay')
                    checked+=1
print(json.dumps([len(stations)*len(FILES),checked]))
`,dir],{timeout:60_000}))
  assert.deepEqual(counts,[12,process.env.SCALE_BLEKINGE_ZIP?851:0])
})

test('hospital and loop questions remain unanswered when one of the source days lacks the physical stop',()=>{
  const trips=(route,side)=>reports.get(route).rows.map(r=>r[side]).filter(Boolean)
  const touches=(route,side,id)=>trips(route,side).filter(t=>t.stopIds.includes(id)).length
  assert.equal(trips('8','before').length,2)
  assert.equal(touches('8','before','740024365'),0)
  assert.equal(touches('8','after','740024365'),28)
  assert.equal(touches('4','before','740032423'),6)
  assert.equal(touches('4','after','740032423'),0)
})

test('cross-operator, unselected, out-of-window and partial comparisons cannot establish aliases',()=>{
  for(const g of supported){
    const report=reports.get(g.route)
    const q=query(g)
    const expected=resolvedQuery(report,q)
    assert.ok(expected)
    const spaced=s=>'  '+s.toUpperCase().normalize('NFD')+'  '
    assert.deepEqual(resolvedQuery(report,{...q,from:spaced(q.from),to:spaced(q.to)}),expected)
    for(const edit of [{route:'8'},{agency:'Skånetrafiken'},{from:'Amiral'},{to:'Kungsplan västra'},
      {at:q.at+1},{at:17940},{at:82800},{at:NaN},{oldDate:q.newDate},{newDate:q.oldDate}])
      assert.equal(resolvedQuery(report,{...q,...edit}),null)
    for(const edit of [{source:'local'},{board:'Kungsplan'},{pairs:[]},{hashes:report.hashes.toReversed()},
      {quality:undefined},{quality:{...report.quality,versions:['2026-12-03','2026-12-09']}},
      {rows:report.rows.slice(1)},{rows:report.rows.concat(report.rows[0])}])
      assert.equal(resolvedQuery({...report,...edit},q),null)
    assert.deepEqual(resolvedQuery({...report,rows:report.rows.toReversed()},q),expected)
  }
})

test('the same minute cannot rescue a changed neighbor, conflicting label, repeated stop or missing ID',()=>{
  const examples={'1':'740031800','2':'740022583','5':'740000073','370':'740000385','150':'740024915'}
  for(const g of supported){
    const report=reports.get(g.route)
    const q=query(g)
    for(const side of ['before','after']){
      const id=examples[g.route]
      const pos=report.rows.findIndex(row=>row[side]?.stopIds.includes(id))
      const trip=report.rows[pos][side]
      const i=trip.stopIds.indexOf(id)
      const near=i===0?1:i-1
      for(const mutate of [
        t=>t.stopIds=undefined,t=>t.stopIds[i]='different',t=>t.stopIds[near]='different',
        t=>t.stopIds[near]=id,t=>t.calls[i][0]='different name',t=>t.calls[near][0]=t.calls[i][0],
        t=>t.agency='Other',t=>t.calls.pop(),(t,row)=>row.reason='coverage_gap',
        (t,row)=>row.newDate='2027-01-03',
      ])assert.equal(resolvedQuery(patched(report,side,pos,mutate),q),null,g.route+' '+side)
    }
  }
})

test('the original needs one permitted, exact and ordered timed pair, and the target needs valid arrivals',()=>{
  for(const g of supported){
    const report=reports.get(g.route)
    const q=query(g)
    const {from,to}=resolvedQuery(report,q)
    for(const side of ['before','after']){
      const pos=report.rows.findIndex(row=>{
        const calls=row[side]?.calls??[]
        const a=calls.findIndex(c=>c[0]===from)
        const b=calls.findIndex(c=>c[0]===to)
        return a>=0 && b>a && (side==='after'||calls[a][2]===q.at)
      })
      const calls=report.rows[pos][side].calls
      const a=calls.findIndex(c=>c[0]===from)
      const b=calls.findIndex(c=>c[0]===to)
      for(const mutate of [
        t=>t.calls[a][3]=false,t=>t.calls[b][4]=false,
        t=>t.calls[a][5]=false,t=>t.calls[b][5]=false,
        t=>t.calls[a][2]=null,t=>t.calls[b][1]=null,
        t=>t.calls[b][1]=t.calls[a][2]-60,
      ])assert.equal(resolvedQuery(patched(report,side,pos,mutate),q),null)
      if(side==='before')assert.equal(resolvedQuery(patched(report,side,pos,t=>t.calls[a][2]++),q),null)
    }
  }
})
