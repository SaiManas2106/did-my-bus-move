import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import test from 'node:test'
import {parseReport} from '../src/report.ts'
import {remap} from '../validation/departures/locations.mjs'

// Build from the two fixed ZIPs only. No operator reference, predictions or
// score file is needed to exercise the resolver.
const input=JSON.parse(execFileSync('python',['-X','utf8','-c',`
from collections import defaultdict
from datetime import date
import json, os
from pathlib import Path
from zipfile import ZipFile
from engine.report import compare_feeds
from validation.archive.extract import digest
from validation.holiday26.assisted import rows, require
files=[Path('validation/departures/fixtures')/f'blekinge-{d}.zip' for d in ('20261212','20261214')]
require([digest(p) for p in files]==[
    '7d306c11d31902fc4a42beff9ca1f2d2e760609dcab0cb612e263b167dcef380',
    '7c9d5aef5a386d7c3e1aaca8949f3db51487b5aacf69b489b866d37cba4f8588',
], 'Other timetable editions')
stations={
    '740022583':('Sturkövägen vägskäl E22','56.184353','15.719820','9021010001139000','Sturkövägen'),
    '740031800':('Karlskrona Amiralen','56.197291','15.644462','9021010001041000','Amiralen'),
    '740031859':('Uranvägen Torskors','56.214581','15.638894','9021010001101000','Uranvägen Torskors'),
    '740000771':('Holmsjö station','56.421736','15.542441','9021010001350000','Holmsjö'),
}
for path in files:
    with ZipFile(path) as z:
        catalogue=list(rows(z,'stops'))
        for sid,(name,lat,lon,_,_) in stations.items():
            matched=[(s['stop_id'],s['stop_name'],s['stop_lat'],s['stop_lon']) for s in catalogue
                     if s['stop_id']==sid or s['stop_name'].casefold()==name.casefold()]
            require(matched==[(sid,name,lat,lon)],'Ambiguous station')
        require([s['stop_id'] for s in catalogue if s['stop_name']=='Torskors']==['740011646'],
                'Do not merge the two neighbouring stops')
reports={}
for route,pair in {'2':('20261217','20261231'),'4':('20261218','20270101'),'175':('20261216','20270113')}.items():
    data=compare_feeds(*files,[tuple(map(date.fromisoformat,pair))],routes={route},agency='Blekingetrafiken')
    data['source']='archive'
    reports[route]=data
checked=split=0
if archive:=os.getenv('DEPARTURES_BLEKINGE_ZIP'):
    path=Path(archive)
    require(digest(path)=='a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341',
            'Other regional edition')
    with ZipFile(path) as z:
        stops={s['stop_id']:s for s in rows(z,'stops')}
        routes={s['route_id']:s['route_short_name'] for s in rows(z,'routes') if s['agency_id']=='100000000000000001'}
        trips={t['trip_id']:(t['service_id'],routes[t['route_id']]) for t in rows(z,'trips')}
        active={(e['service_id'],e['date']) for e in rows(z,'calendar_dates') if e['exception_type']=='1'}
        calls=defaultdict(list)
        for c in rows(z,'stop_times'):
            if trips[c['trip_id']][1] in reports:
                calls[c['trip_id']].append((int(c['stop_sequence']),stops[c['stop_id']]))
    for route,report in reports.items():
        for row in report['rows']:
            for side,day in [('before','oldDate'),('after','newDate')]:
                t=row[side]
                if not t or not stations.keys() & set(t['stopIds']):
                    continue
                service,line=trips[t['id']]
                require(line==route and (service,row[day].replace('-','')) in active,'Different line or service date')
                route_calls=[s for _,s in sorted(calls[t['id']],key=lambda item:item[0])]
                if t['stopIds'][0]=='740031821':
                    centre=route_calls[7:9]
                    require([s['parent_station'] for s in centre]==['9021010001601000']*2 and
                            [s['platform_code'] for s in centre]==['D','A'] and t['stopIds'][7]=='740023372',
                            'Different centre calls on Varvet return')
                    del route_calls[7]  # Match national departure position after the arrival bay.
                    split+=1
                require(len(route_calls)==len(t['stopIds']),'Different stop count')
                for sid,stop in zip(t['stopIds'],route_calls,strict=True):
                    if sid not in stations:
                        continue
                    parent,label=stations[sid][3:]
                    require(stops[parent]['stop_name']==label and stops[parent]['location_type']=='1' and
                            stop['parent_station']==parent and stop['platform_code'] in ('A','B') and
                            sum(s['parent_station']==parent for s in route_calls)==1,'Different station or bay')
                    checked+=1
print(json.dumps(dict(reports=reports,regional=[checked,split])))
`],{maxBuffer:4_000_000,timeout:90_000}))
const reports=Object.fromEntries(Object.entries(input.reports).map(([k,v])=>[k,parseReport(v)]))
const query=(route,from,to,at)=>Object.freeze({
  route,agency:'Blekingetrafiken',from,to,at,oldDate:reports[route].pairs[0][0],newDate:reports[route].pairs[0][1],
})
const sturko='Sturkövägen vägskäl E22',amiralen='Karlskrona Amiralen',uran='Uranvägen Torskors'
const examples=[
  ['2','Jämjö Parkvägen','Sturkövägen',18720,'Jämjö Parkvägen',sturko],
  ['2','Sturkövägen','Jämjö Parkvägen',20340,sturko,'Jämjö Parkvägen'],
  ['2','Sturkövägen','Amiralen',19260,sturko,amiralen],
  ['2','Amiralen','Sturkövägen',19740,amiralen,sturko],
  ['2','Amiralen','Karlskrona centrum',19860,amiralen,'Karlskrona centrum'],
  ['2','Karlskrona centrum','Amiralen',18900,'Karlskrona centrum',amiralen],
  ['2','Sturkövägen','Amiralen',22140,sturko,amiralen],
  ['2','Karlskrona centrum','Amiralen',52980,'Karlskrona centrum',amiralen],
  ['4','Rödebyholm','Uranvägen',19260,'Rödebyholm',uran],
  ['4','Uranvägen','Rödebyholm',20580,uran,'Rödebyholm'],
  ['4','Uranvägen','Bergåsa station',19920,uran,'Bergåsa station'],
  ['4','Bergåsa station','Uranvägen',20040,'Bergåsa station',uran],
  ['175','Eringsboda','Holmsjö',23160,'Eringsboda','Holmsjö station'],
  ['175','Holmsjö','Eringsboda',62100,'Holmsjö station','Eringsboda'],
]

test('only the names change for each verified direction and the two Varvet branches',()=>{
  assert.deepEqual(input.regional,process.env.DEPARTURES_BLEKINGE_ZIP?[480,17]:[0,0])
  const before=JSON.stringify(reports)
  for(const [route,a,b,time,from,to] of examples){
    const report=reports[route], q=query(route,a,b,time)
    const mapped=remap(report,q)
    assert.deepEqual(mapped,{...q,from,to})
    assert.deepEqual(remap({...report,rows:report.rows.toReversed()},q),mapped)
    assert.equal(remap(report,mapped),null)
  }
  assert.equal(JSON.stringify(reports),before)
})

test('Uranvägen and Torskors remain distinct, absent January Amiralen and competing originals stay held',()=>{
  for(const [a,b,time] of [
    ['Uranvägen','Bergåsa station',27000],['Bergåsa station','Uranvägen',60240],
    ['Rödeby centrum','Amiralen',22140],['Amiralen','Karlskrona centrum',22860],
    ['Rödebyholm','Torskors',19260],['Rödeby centrum','Uranvägen',19260],
  ])assert.equal(remap(reports['4'],query('4',a,b,time)),null)
})

test('wrong edition, date, service, unknown query, timing or truncated report never establishes identity',()=>{
  const r=reports['2'], q=query(...examples[0])
  for(const change of [{source:'local'},{board:'Sturkövägen'},{hashes:r.hashes.toReversed()},
    {pairs:[...r.pairs,...r.pairs]},{rows:r.rows.slice(1)},{quality:undefined},
    {quality:{...r.quality,versions:['2026-12-12','2026-12-13']}}])assert.equal(remap({...r,...change},q),null)
  for(const change of [{route:'4'},{agency:'Another'},{oldDate:'2026-12-18'},{newDate:q.oldDate},{at:18721},
    {at:82800},{at:17940},{at:18780},{from:q.to,to:q.from},{to:'Sturkövägen E22'},{to:'Lyckeby centrum'}]){
    assert.equal(remap(r,{...q,...change}),null)
  }
})

test('altered order, extra calls, duplicate names, missing IDs and access changes invalidate translation',()=>{
  const report=reports['2'],q=query(...examples[0])
  for(const side of ['before','after']){
    const index=report.rows.findIndex(row=>row[side]?.stopIds[0]==='740010723')
    for(const mutate of [
      t=>t.stopIds.reverse(),t=>t.stopIds.splice(1,1),t=>t.stopIds[1]='740031800',t=>t.stopIds=null,
      t=>t.calls[1][0]='Amiralen',t=>t.calls[1][0]=amiralen,t=>t.calls[0][3]=false,
      t=>t.calls[1][4]=false,t=>t.calls[1][5]=false,t=>t.calls[0][2]=null,t=>t.calls[0][2]++,
      t=>t.agency='Other',t=>t.id=report.rows.find((row,i)=>i!==index&&row[side])[side].id,
    ]){
      const row=structuredClone(report.rows[index])
      mutate(row[side])
      assert.equal(remap({...report,rows:report.rows.with(index,row)},q),null)
    }
  }
})

test('a same-minute match cannot stand in for the missing express, terminal or intermediate path',()=>{
  for(const route of ['2','4','175']){
    const r=reports[route],q=query(...examples.find(row=>row[0]===route))
    const index=r.rows.findIndex(row=>row.before?.stopIds[0]===(route==='175'?'740010297':'740031821'))
    const row=structuredClone(r.rows[index])
    row.before.stopIds[1]='740099999'
    assert.equal(remap({...r,rows:r.rows.with(index,row)},q),null)
  }
})
