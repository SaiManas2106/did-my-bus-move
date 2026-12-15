import {test} from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {prepareAutomatic} from '../src/automatic.ts'
import {checkedAdvice,priorAdvice} from '../src/sourceAgreement.ts'
import {checkBoarding} from '../src/boarding.ts'
import {scaleQuestion} from '../src/scaleStudy.ts'
import study from '../validation/departures/result.json' with {type:'json'}
import holds from '../validation/departures/withheld.json' with {type:'json'}
import replay from '../validation/departures/automatic.json' with {type:'json'}
import resolution from '../validation/departures/resolve.json' with {type:'json'}

// Build directly from the two fixed ZIPs. No dependency on generated public reports.
const inputs=JSON.parse(execFileSync('python',['-X','utf8','-c',`
from validation.departures.predict import *
from validation.departures.inventory import ROUTES
verify(HERE / 'fixtures', FILES)
paths=[HERE/'fixtures'/f'blekinge-{s}.zip' for s in FILES]
print(compact({r:archive(paths,r,DATES[i])[0] for r,i in ROUTES.items()}))
`],{maxBuffer:24*1024*1024,encoding:'utf8'}))
const checker={}
for(const [route,report] of Object.entries(inputs)){
  checker[route]=await prepareAutomatic(report)
  assert.ok(checker[route])
}
const query=id=>{
  const group=study.groups.find(g=>g.cases.some(c=>c.id===id))
  return scaleQuestion(group,group.cases.find(c=>c.id===id))
}
// Exhaustive regression over the transcribed grids, including the development
// and held-out pairs. Expected minutes never enter the production checker.
test('all 8,183 eligible direct boarding questions on the six approved grids agree or remain held',()=>{
  const groups=JSON.parse(execFileSync('python',['-X','utf8','-c',`
from itertools import permutations
from validation.departures.predict import compact, grids, minutes
from validation.departures.inventory import ROUTES
groups=[]
for g in grids():
    if g['route'] not in ROUTES:
        continue
    names=g['stops']
    directions=[]
    for i,j in permutations(range(len(names)),2):
        old=list(minutes(g,'old',i,j))
        if old:
            directions.append([names[i], names[j], old, list(minutes(g,'later',i,j))])
    groups.append(dict(route=g['route'],dates=g['dates'],directions=directions))
print(compact(groups))
`],{maxBuffer:2*1024*1024,encoding:'utf8'}))
  const totals={}
  for(const g of groups){
    const counts={changed:0,same:0,held:0}
    for(const [from,to,old,later] of g.directions){
      for(const time of old){
        const {answer}=checker[g.route](scaleQuestion(g,{from,to,time}))
        if(answer!=='held'){
          assert.equal(answer,later.includes(time)?'same':'changed',JSON.stringify({route:g.route,from,to,time}))
        }
        counts[answer]++
      }
    }
    totals[g.route]=counts
  }
  assert.deepEqual(totals,{
    '1':{changed:2456,same:1271,held:0},
    '2':{changed:2020,same:69,held:11},
    '4':{changed:871,same:48,held:20},
    '5':{changed:1297,same:3,held:105},
    '175':{changed:0,same:2,held:0},
    '362':{changed:0,same:10,held:0},
  })
})

test('all 1,942 local links reconstruct the selected boarding and decision, including each disputed clock',()=>{
  const decisions=new Map(replay.cases.map(c=>[c.id,c]))
  const disputed=new Map(resolution.cases.map(c=>[c.id,c]))
  let reopened=0,held=0
  for(const g of study.groups){
    if(!g.cases.length)continue
    if(g.route==='562'){
      for(const c of g.cases){
        const answer=decisions.get(c.id)
        assert.equal(answer.answer,'held')
        assert.equal(answer.originId,null)
        assert.equal(answer.destinationId,null)
      }
      continue
    }
    const stops=new Map(),boardings=new Set()
    for(const {before} of inputs[g.route].rows){
      if(!before)continue
      before.calls.forEach(([name,,at,pickup,,exact],i)=>{
        const id=before.stopIds[i]
        if(stops.has(id))assert.equal(stops.get(id),name)
        stops.set(id,name)
        if(i<before.calls.length-1&&pickup&&exact&&at!==null)boardings.add([id,at].join('/'))
      })
    }
    for(const c of g.cases){
      const {originId,destinationId,answer}=decisions.get(c.id)
      const note=disputed.get(c.id)
      const time=note?.route==='2'?note.archived:c.time
      const from=stops.get(originId),to=stops.get(destinationId)
      assert.ok(from&&to&&from!==to,c.id)
      const q=scaleQuestion(g,{from,to,time})
      assert.ok(boardings.has([originId,q.at].join('/')),c.id)
      assert.equal(checker[g.route](q).answer,answer,c.id)
      if(answer==='held'){
        assert.equal(note?.answer,'held',c.id)
        held++
      }
      reopened++
    }
  }
  assert.equal(reopened,1942)
  assert.equal(held,12)
})

test('exact stop identities, direction, duplicate paths and dated links produce schedule facts only',()=>{
  for(const [id,answer,method] of [['D0337','changed','direct'],['D1555','same','direct'],
    ['D1281','changed','direct'],['D1676','changed','planner']]){
    const q=query(id)
    const result=checker[q.route](q)
    assert.equal(result.answer,answer)
    assert.equal(result.method,method)
    assert.equal(result.previous,'held')
    assert.ok(result.originId&&result.destinationId)
    for(const k of ['decision','earlier','later','oldId','newId','draft'])assert.ok(!(k in result))
    assert.equal(checker[q.route]({...q,from:result.from,to:result.to}).answer,answer)
  }
})
test('unverified clocks, stop identity and ambiguous paths cannot gain automatic authority',()=>{
  for(const entry of holds.filter(h=>h.route!=='562')){
    const q=query(entry.id)
    for(const time of entry.times){
      const [h,m]=time.split(':').map(Number)
      assert.equal(checker[q.route]({...q,at:3600*h+60*m}).answer,'held')
    }
  }
  for(const id of ['D1629','D1721','D1829','D1921'])assert.equal(checker['5'](query(id)).answer,'held')
  const q=query('D1676')
  for(const patch of [{from:'NKT'}, {newDate:'2027-01-02'}, {oldDate:'2026-12-19'},
    {agency:'Other'}, {route:'15'}, {at:q.at+1}, {at:17999}, {at:82800}, {to:q.from}])
    assert.equal(checker['5']({...q,...patch}).answer,'held')
})
test('both express clocks remain disputed toward every downstream stop without altering the prior comparison',()=>{
  const ends=['Ramdala','Ekedalsvägen','Jämjö centrum','Klakebäcksvägen','Jämjö Parkvägen']
  for(const id of ['D0962','D0966','D0968']){
    const q=query(id)
    for(const to of ends){
      const mapped={...q,to,from:'Sturkövägen vägskäl E22',at:q.at-60}
      const raw=checkBoarding(inputs['2'],mapped)
      if(to==='Jämjö centrum')assert.ok(['warn','quiet'].includes(priorAdvice(mapped,raw).decision))
      assert.equal(checkedAdvice(mapped,raw).decision,'held')
      assert.equal(checker['2']({...q,to}).answer,'held')
      assert.equal(checker['2'](mapped).answer,'held')
    }
  }
})
test('a report label, matching counts and copied digests cannot authenticate edited schedules',async()=>{
  for(const edit of [
    r=>r.rows.pop(),r=>r.rows.push(r.rows[0]),r=>r.rows.reverse(),
    r=>r.hashes.reverse(),r=>r.source='local',r=>r.quality.versions.reverse(),
    r=>r.pairs[0].reverse(),r=>r.rows[0].route='55',
    r=>r.rows.find(x=>x.before).before.agency='Other',
    r=>r.rows.find(x=>x.after).after.stopIds[1]='740999999',
    r=>r.rows.find(x=>x.after).after.calls[1][2]+=60,
    r=>r.rows.find(x=>x.before).before.calls[1][3]=false,
    r=>r.rows.find(x=>x.before).before.calls[1][5]=false,
  ]){
    const changed=structuredClone(inputs['5'])
    edit(changed)
    let result=null
    try{result=await prepareAutomatic(changed)}catch(e){assert.match(e.message,/Invalid or unsupported/)}
    assert.equal(result,null)
  }
})
test('mutating an object during verification cannot swap the private comparison',async()=>{
  const file=structuredClone(inputs['5'])
  const pending=prepareAutomatic(file)
  file.rows.length=0
  file.hashes.reverse()
  const check=await pending
  assert.deepEqual(check(query('D1676')),checker['5'](query('D1676')))
})
