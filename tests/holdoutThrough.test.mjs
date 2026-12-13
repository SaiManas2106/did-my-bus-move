import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {parseReport} from '../src/report.ts'
import {checkBoarding} from '../src/boarding.ts'

// Rebuild both dates with all towns sharing the line number. No generated
// dashboard files, network access or private regional copy are required.
const study=JSON.parse(readFileSync(new URL('../validation/holdout26/result.json',import.meta.url),'utf8'))
const {cases,dates}=study.holdoutJanuary
const report=parseReport(JSON.parse(execFileSync('python',['-X','utf8','-c',`
from engine.report import compare_feeds
from datetime import date
from pathlib import Path
import json
folder=Path('validation/holdout26/fixtures')
print(json.dumps(compare_feeds(folder/'blekinge-20261125.zip',folder/'blekinge-20261209.zip',
    [(date(2026,12,16),date(2027,1,6))], routes={'2'}, agency='Blekingetrafiken')))
`],{cwd:new URL('../',import.meta.url),encoding:'utf8',maxBuffer:8*1024*1024})))
const time=s=>s.split(':').reduce((n,t)=>n*60+Number(t),0)*60
const scope={route:'2',agency:'Blekingetrafiken',oldDate:dates[0],newDate:dates[1]}
const query=({from,to,before})=>({...scope,from,to,at:time(before)})
const question=id=>query(cases.find(c=>c.id===id))
const collision=question('H226'), firstLoop=question('H306')
const trip=(r,id)=>r.rows.find(x=>x.before?.id===id).before
const first='100032000002000002', second='100032000007000003'
const direct='100032000010000002', reverse='100032000705000002'

function reordered(){
  const r=structuredClone(report)
  r.rows.reverse()
  for(const item of r.quality.cases) item.rows=item.rows.map(i=>r.rows.length-1-i)
  return parseReport(r)
}

function extra(r,id,from,to,at){
  const before={
    id,agency:scope.agency,direction:'',headsign:to[1],from:from[1],to:to[1],time:at,arrival:at+60,
    stopIds:[from[0],to[0]],calls:[[from[1],at,at,true,false,true],[to[1],at+60,at+60,false,true,true]],
  }
  r.rows.push({route:'2',oldDate:dates[0],newDate:dates[1],before,after:null,kind:'removed',
    reason:'unpaired',alternatives:[]})
  r.counts.removed++
}

function undecided(r,q){
  const result=checkBoarding(parseReport(r),q)
  assert.ok(['held','missing'].includes(result.decision),JSON.stringify(result))
  assert.equal(result.throughReview,undefined)
  assert.equal(result.competingDirection,undefined)
  assert.equal(result.earlier,null)
  assert.equal(result.later,null)
}

test('the 33 original partials retain their history and only one gains a decision',()=>{
  assert.deepEqual(report.hashes,[study.fixtures['20261125'],study.fixtures['20261209']])
  assert.equal(report.through,undefined)
  assert.equal(cases.filter(c=>c.reason==='partial').length,33)
  const changed=[]
  for(const c of cases){
    const result=checkBoarding(report,query(c))
    if(result.decision!==c.decision) changed.push(c.id)
    if(c.reason==='partial'){
      const original=checkBoarding(report,query(c),'pre-north')
      assert.equal(original.decision,'held')
      assert.equal(original.throughReview,undefined)
      assert.equal(original.competingDirection,undefined)
    }
  }
  assert.deepEqual(changed,['H226'])
})

test('all 32 weekday church loops show both trip records without authorizing a connection',()=>{
  const reversed=reordered()
  const records=cases.filter(c=>c.from==='Asarum kyrka'&&c.to==='Mörrum Stationsvägen')
  assert.equal(records.length,32)
  let sameMinute=0
  for(const c of records){
    const q=query(c), result=checkBoarding(report,q)
    assert.deepEqual(checkBoarding(reversed,q),result)
    assert.deepEqual([result.decision,result.reason,result.earlier,result.later],['held','partial',null,null])
    assert.equal(result.through,undefined)
    assert.equal(result.split,null)
    const proof=result.throughReview
    const a=trip(report,proof.incoming), b=trip(report,proof.outgoing)
    assert.equal(a.calls[15][2],q.at)
    assert.equal(a.arrival,b.time)
    assert.deepEqual(proof,{incoming:a.id,outgoing:b.id,stop:'Mörrums kyrka',stopId:'740011106',
      at:a.arrival,arrival:b.calls[3][1],revisitedAt:b.calls[4][1],returnsAt:b.calls[13][1]})
    assert.ok([240,300].includes(proof.arrival-proof.at))
    assert.ok(proof.revisitedAt>=proof.arrival && proof.returnsAt>proof.revisitedAt)
    if(proof.revisitedAt===proof.arrival) sameMinute++
  }
  assert.equal(sameMinute,7)
  const holiday=report.rows.map(r=>r.after).filter(t=>t?.stopIds.includes('740010042')&&t.to==='Mörrums kyrka')
  assert.equal(holiday.length,16)
  for(const incoming of holiday){
    const candidates=report.rows.filter(({after:t})=>t?.from===incoming.to&&t.time===incoming.arrival)
    assert.equal(candidates.length,1)
    assert.deepEqual(candidates[0].after.stopIds.slice(0,5),
      ['740011106','740017979','740011107','740011108','740011106'])
  }
})

test('only explicit links in a simulated copy enable all 32 journeys through the church',()=>{
  // The actual archives have no stay-aboard declarations. Supply the edges
  // on a copy only, so this test contributes nothing to the study score.
  const simulated=structuredClone(report)
  simulated.through=[]
  for (const side of ['before','after']){
    const trips=simulated.rows.flatMap(row=>row[side]?[row[side]]:[])
    for (const leg of trips.filter(t=>t.stopIds.includes('740010042')&&t.to==='Mörrums kyrka')){
      const next=trips.filter(t=>t.from===leg.to&&t.time===leg.arrival)
      assert.equal(next.length,1)
      simulated.through.push({...scope,side,stopId:'740011106',incoming:leg.id,outgoing:next[0].id})
    }
  }
  assert.equal(simulated.through.length,48)
  const result=parseReport(simulated)
  const beforeOnly=parseReport({...simulated,through:simulated.through.filter(l=>l.side==='before')})
  const afterOnly=parseReport({...simulated,through:simulated.through.filter(l=>l.side==='after')})
  const records=cases.filter(c=>c.from==='Asarum kyrka'&&c.to==='Mörrum Stationsvägen')
  assert.equal(records.length,32)
  for(const c of records){
    const q=query(c), v=checkBoarding(result,q)
    assert.deepEqual([v.decision,v.reason,v.anchors,v.sameMinute],['warn','absent',1,0])
    assert.equal(v.later,c.firstAfter?time(c.firstAfter):null)
    assert.equal(v.through[0].side,'before')
    assert.equal(v.through[0].incoming,v.oldId)
    assert.ok(v.through.slice(1).length>0 && v.through.slice(1).every(l=>l.side==='after'))
    for(const partial of [report,beforeOnly,afterOnly]){
      const answer=checkBoarding(partial,q)
      assert.equal(answer.decision,'held')
      assert.equal(answer.earlier,null)
      assert.equal(answer.later,null)
    }
  }
})

test('a clock overlap alone cannot describe a loop with broken access, timing or identity',()=>{
  for(const change of [
    (a,b)=>a.calls[15][3]=false,
    (a,b)=>a.calls.at(-1)[4]=false,
    (a,b)=>b.calls[0][3]=false,
    (a,b)=>b.calls[3][4]=false,
    (a,b)=>b.calls[4][5]=false,
    (a,b)=>b.calls[13][1]=null,
    (a,b)=>b.stopIds[1]='unverified',
    (a,b)=>b.stopIds[4]='other church',
    (a,b)=>b.stopIds[13]='other origin',
    (a,b)=>b.calls[1][1]--,
    (a,b)=>b.headsign='Another terminus',
    (a,b)=>{b.time+=60; b.calls[0][1]=b.calls[0][2]=b.time},
  ]){
    const r=structuredClone(report)
    change(trip(r,first),trip(r,second))
    undecided(r,firstLoop)
  }
})

test('competing church boundaries or explicit links touching either leg suppress the inferred outline',()=>{
  for(const incoming of [true,false]){
    const r=structuredClone(report), church=['740011106','Mörrums kyrka'], other=['x','Other']
    const at=trip(r,first).arrival
    extra(r,'peer',incoming?other:church,incoming?church:other,incoming?at-60:at)
    undecided(r,firstLoop)
    const linked=structuredClone(report)
    const t=trip(linked,incoming?first:second)
    const boundary=incoming?[t.stopIds[0],t.from]:[t.stopIds.at(-1),t.to]
    extra(linked,'peer',incoming?other:boundary,incoming?boundary:other,incoming?t.time-60:t.arrival)
    linked.through=[{...scope,side:'before',stopId:boundary[0],
      incoming:incoming?'peer':t.id,outgoing:incoming?t.id:'peer'}]
    undecided(linked,firstLoop)
  }
})

test('H226 uses the reversed eight-stop path and distinguishes the two hospital stops',()=>{
  const answer=checkBoarding(report,collision)
  assert.deepEqual(checkBoarding(reordered(),collision),answer)
  assert.deepEqual(answer.competingDirection,{towards:direct,competing:reverse,
    reachesAt:time('07:41'),via:'Sjukhuset',viaId:'740010755',viaAt:time('07:32'),
    terminal:'Karlshamn Resecentrum',terminalAt:time('07:44'),sharedStops:8})
  assert.equal(answer.destinationId,'740032538')
  assert.deepEqual([answer.decision,answer.reason,answer.earlier,answer.later],
    ['warn','absent',time('07:09'),time('08:09')])
})

test('ambiguous direction, a shortened route, an uncertain endpoint or a possible onward trip stays open',()=>{
  for(const change of [
    (a,b)=>a.calls[11][4]=false,
    (a,b)=>a.calls[10][5]=false,
    (a,b)=>a.direction='1',
    (a,b)=>a.stopIds[6]='another platform',
    (a,b)=>b.calls[8][5]=false,
    (a,b)=>b.calls[8][3]=false,
    (a,b)=>b.direction='0',
    (a,b)=>b.stopIds[8]='740032538',
    (a,b)=>b.calls[8][0]='Other hospital',
    (a,b)=>b.stopIds[14]='another platform',
    (a,b)=>b.headsign='New terminus',
    (a,b)=>{b.calls.shift();b.stopIds.shift();b.from=b.calls[0][0];b.time=b.calls[0][2]},
  ]){
    const r=structuredClone(report)
    change(trip(r,direct),trip(r,reverse))
    undecided(r,collision)
  }
  const r=structuredClone(report)
  extra(r,'possible',['740000073','Karlshamn Resecentrum'],['x','Other'],time('07:44'))
  undecided(r,collision)
})

test('H226 never borrows a different date or a damaged holiday pattern',()=>{
  for(const change of [
    t=>t.calls[10][5]=false,
    t=>t.calls[11][4]=false,
    t=>t.stopIds[9]='changed',
    t=>t.calls[7][1]=t.calls[7][2]=time('07:10'),
    t=>t.calls[24][1]=t.calls[24][2]=++t.arrival,
  ]){
    const r=structuredClone(report)
    const next=r.rows.find(x=>x.after?.id==='100032000172000002').after
    change(next)
    undecided(r,collision)
  }
  const dated=structuredClone(report)
  const newDate='2027-01-13'
  dated.pairs[0][1]=newDate
  for(const row of dated.rows) row.newDate=newDate
  for(const item of dated.quality.cases) item.newDate=newDate
  undecided(dated,{...collision,newDate})
})

// Optional source audit. The regional ZIP is external to this repository.
// Check its identity before opening it and never fetch anything during tests.
if(process.env.HOLDOUT26_REGIONAL_ZIP) test('regional trip directions, platforms and 48 coincident timings',()=>{
  const raw=JSON.parse(execFileSync('python',['-X','utf8','-c',`
from collections import Counter
from csv import DictReader
from datetime import date
from hashlib import sha256
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile
from engine.gtfs import read_feed
import json, os

path=Path(os.environ['HOLDOUT26_REGIONAL_ZIP'])
if sha256(path.read_bytes()).hexdigest() != 'a71844a7b12938740ad094c8cb1729c2b4d630f2b533280683b59f1d2955f341':
    raise ValueError('Different regional archive')
with ZipFile(path) as z:
    def rows(name):
        return DictReader(TextIOWrapper(z.open(name+'.txt'),encoding='utf-8-sig'))
    feed,=rows('feed_info')
    source={r['trip_id']:r for r in rows('trips') if r['route_id']=='9011010003200000'}
    result={'feed':feed['feed_id'],'version':feed['feed_version'],
            'transfers':Counter(r['transfer_type'] for r in rows('transfers')),
            'block':any(r.get('block_id') for r in source.values())}
days={date(2026,12,16),date(2027,1,6)}
for day,trips in read_feed(path,days,{'2'},agency='Blekinge').items():
    selected=[t for t in trips if t.trip_id in source]
    loops,collision=[],{}
    for t in selected:
        origin=next((s for s in t.stops if s.name=='Asarum kyrka'),None)
        if origin and t.stops[-1].name=='Mörrums kyrka':
            end=t.stops[-1]
            u,=[v for v in selected if v.stops[0].name==end.name and v.stops[0].departure==end.arrival]
            a,b=source[t.trip_id],source[u.trip_id]
            dest,=[s for s in u.stops if s.name=='Mörrum Stationsvägen']
            loops.append([[s//60 for s in (origin.departure,end.arrival,dest.arrival)],
                          end.source_id,u.stops[0].source_id,u.stops[4].source_id,
                          a['direction_id'],b['direction_id'],
                          a['samtrafiken_internal_trip_number']==b['samtrafiken_internal_trip_number']])
        for s in t.stops:
            if s.name=='City Gross' and s.departure==27300:
                collision[t.trip_id]=[source[t.trip_id]['direction_id'],s.source_id,
                    [[c.name,c.arrival] for c in t.stops if c.name.startswith('Sjukhuset')]]
    result[str(day)]={'trips':len(selected),'loops':sorted(loops),'collision':collision}
print(json.dumps(result))
`],{cwd:new URL('../',import.meta.url),encoding:'utf8'}))
  assert.deepEqual([raw.feed,raw.version,raw.block,raw.transfers],['SE-bt','2026-12-09',false,{'1':189}])
  assert.deepEqual(raw[dates[0]].collision,{
    '100032000010000002':['0','9022010003007002',[['Sjukhuset Länsmansvägen',27660],['Sjukhuset',27679]]],
    '100032000705000001':['1','9022010003007001',[['Sjukhuset',27124]]],
  })
  assert.deepEqual(raw[dates[1]].collision,{})
  for(const [index,side] of ['before','after'].entries()){
    const observed=raw[dates[index]]
    assert.equal(observed.trips,index?33:112)
    const trips=report.rows.map(r=>r[side]).filter(Boolean)
    const expected=trips.filter(t=>t.to==='Mörrums kyrka'&&t.stopIds.includes('740010042')).map(t=>{
      const links=trips.filter(u=>u.from===t.to&&u.time===t.arrival)
      assert.equal(links.length,1)
      const minutes=[t.calls[15][2],t.arrival,links[0].calls[3][1]].map(v=>v/60)
      return [minutes,'9022010003064002','9022010003064002','9022010003064001','0','1',false]
    }).sort(([a],[b])=>a[0]-b[0])
    assert.deepEqual(observed.loops,expected)
  }
})
