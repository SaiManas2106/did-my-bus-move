import test from 'node:test'
import assert from 'node:assert/strict'
import {weekdayConflict} from '../src/weekdayEvidence.ts'
import {checkBoarding} from '../src/boarding.ts'
import {parseReport} from '../src/report.ts'
import {journeyFrom,recheck} from '../src/savedJourneys.ts'
import {preview} from '../src/notice.ts'

const agency='Blekingetrafiken', route='630'
const oldDate='2026-12-11', newDate='2026-12-18'
const base={agency,route,oldDate,newDate,from:'Pukaviks rondell',to:'Kylinge',at:382*60}
const grid='https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf#page=3'
const pukavik='740032600', kylinge='740010864', jamshog='740000488', norra='740032879'
const seconds=minutes=>minutes*60
const printed=[
  ['740032450',356,358],['740000073',365,367],['740010755',369,371],
  [pukavik,380,382],[kylinge,385,387],[jamshog,393,395],['740011176',401,403],[norra,407,409],
]

test('630 page 3 · the two columns cover only listed downstream pairs and exact seconds',()=>{
  for(const [i,[from,early,late]] of printed.entries()){
    for(const [j,[to]] of printed.entries()){
      for(const at of [early*60,late*60]){
        const q={...base,at}
        const check=(old,current)=>weekdayConflict(q,from,to,old,current)
        const expected={grid,minutes:[early,late].map(seconds)}
        assert.deepEqual(check([{}],[]),i<j?{...expected,missingOn:[newDate]}:null)
        assert.deepEqual(check([],[{}]),i<j?{...expected,missingOn:[oldDate]}:null)
        assert.deepEqual(check([],[]),i<j?{...expected,missingOn:[oldDate,newDate]}:null)
        assert.equal(check([{}],[{}]),null)
        for(const offset of [-1,1,60]){
          assert.equal(weekdayConflict({...q,at:at+offset},from,to,[],[]),null)
        }
      }
    }
  }
})

test('630 page 3 · an ordinary weekday must be missing within the published period',()=>{
  const check=(patch={},from=pukavik,to=kylinge)=>weekdayConflict({...base,...patch},from,to,[{}],[])
  for(const date of ['2026-08-10','2026-12-18','2027-06-11']){
    assert.deepEqual(check({newDate:date}),{grid,minutes:[380,382].map(seconds),missingOn:[date]})
  }
  for(const date of ['2026-08-07','2027-06-14','2026-12-12','2026-12-13',
    '2026-12-24','2026-12-25','2026-12-26','2026-12-31','2027-01-01','2027-01-06']){
    assert.equal(check({newDate:date}),null,date)
  }
  for(const patch of [{agency:'blekingetrafiken'},{agency:'Other'},{route:'600'},{route:'0630'}]){
    assert.equal(check(patch),null)
  }
  assert.equal(check({},pukavik,'740032687'),null)
  assert.equal(check({},'740032687',jamshog),null)
  assert.deepEqual(weekdayConflict({...base,newDate:oldDate},pukavik,kylinge,[],[]).missingOn,[oldDate])
})

// Two synthetic trips use the 28 calls from the archived return segment.
// The first column boards at 06:22, the second at 06:20. The archived
// S Kylinge call can coincide with a printed Kylinge time on the other bus.
const calls=[
  '032600 382 Pukaviks rondell','032684 382 Ö Sandbäck','032685 384 V Sandbäck',
  '032686 385 Målen','032687 385 S Kylinge','010864 387 Kylinge väg 121',
  '032688 387 Värhult','010130 388 Boa','010468 389 Gränum Stationsvägen','032781 390 S Röan',
  '011290 390 Röan','032780 391 Skrivarehagen','032779 393 Höjdaliden','000488 395 Jämshög Bygatan',
  '032882 395 Kyrkovägen','032880 398 Traktorvägen','032785 399 Agrasjö','032786 399 Oredslund östra',
  '032787 400 Hantverkshuset','032788 400 Ekhagsvägen','032789 401 Läkarstationen Olofström',
  '011176 403 Olofström Resecentrum','032771 404 Aniara','032772 405 Gamla torg',
  '032875 406 Volvo huvudkontoret','032790 407 V Storgatan','032874 407 IUC','032879 409 Norra Vilboken',
]
function trip(id,offset){
  const stops=calls.map((row,i)=>{
    const time=seconds(Number(row.slice(7,10))+offset)
    return [row.slice(11),time,time,i<calls.length-1,i>0,true]
  })
  return {id,agency,headsign:'Norra Vilboken',direction:'',from:stops[0][0],to:stops.at(-1)[0],
    calls:stops,stopIds:calls.map(row=>'740'+row.slice(0,6)),time:stops[0][2],arrival:stops.at(-1)[1]}
}
function report({oldDate,newDate},oldOffset=0,newOffset=-2){
  const before=trip('old',oldOffset), after=trip('new',newOffset)
  const kind=oldOffset===newOffset?'unchanged':oldOffset>newOffset?'earlier':'later'
  return parseReport({
    format:'did-my-bus-move/1',source:'synthetic',board:null,hashes:['a'.repeat(64),'b'.repeat(64)],
    pairs:[[oldDate,newDate]],counts:{[kind]:1},
    rows:[{route,oldDate,newDate,before,after,kind,reason:'same_stops',alternatives:[]}],
    quality:{versions:['2026-12-03','2026-12-10'],coverage:[
      ['2026-12-01','2026-12-31'],['2026-12-01','2026-12-31'],
    ],cases:[]},
  })
}

for(const [names,raw,ids,minute] of [
  [['Pukaviks rondell','Kylinge'],['Pukaviks rondell','Kylinge väg 121'],[pukavik,kylinge],382],
  [['Kylinge','Jämshög'],['Kylinge väg 121','Jämshög Bygatan'],[kylinge,jamshog],387],
  [['Kylinge','Norra Vilboken'],['Kylinge väg 121','Norra Vilboken'],[kylinge,norra],387],
  [['Jämshög','Norra Vilboken'],['Jämshög Bygatan','Norra Vilboken'],[jamshog,norra],395],
]){
  for(const [from,to] of [names,raw]){
    test('630 publication · '+from+' → '+to+' holds the same two minutes without suggesting a substitute',()=>{
      const source=report(base)
      for(const offset of [0,-2]){
        const query={...base,from,to,at:seconds(minute+offset)}
        const result=checkBoarding(source,query)
        assert.deepEqual([result.decision,result.reason],['held','publication'])
        assert.deepEqual([result.originId,result.destinationId],ids)
        assert.deepEqual([result.anchors,result.sameMinute],offset?[0,1]:[1,0])
        assert.deepEqual(result.publication,{grid,minutes:[minute-2,minute].map(seconds),
          missingOn:[offset?oldDate:newDate]})
        assert.equal(result.earlier,null)
        assert.equal(result.later,null)
        assert.equal(result.distant,undefined)
        assert.equal(journeyFrom(query,result),null)
        const retained=checkBoarding(report(query,offset,offset),query)
        assert.equal(retained.decision,'quiet')
        assert.equal(retained.publication,undefined)
      }
    })
  }
}

test('630 · a holiday difference is distinct from a missing ordinary Friday',()=>{
  const query={...base,to:'Jämshög',oldDate:newDate,newDate:'2026-12-25'}
  const source=report(query,-2,40)
  const ordinaryMissing=checkBoarding(source,query)
  assert.equal(ordinaryMissing.reason,'publication')
  assert.deepEqual(ordinaryMissing.publication.missingOn,[newDate])
  const holidayMissing=checkBoarding(source,{...query,at:380*60})
  assert.equal(holidayMissing.publication,undefined)
  assert.equal(holidayMissing.decision,'warn')
  const outside=checkBoarding(report(base,1,-2),{...base,at:383*60})
  assert.equal(outside.publication,undefined)
  assert.equal(outside.decision,'warn')
})

test('630 · unresolved identity, incomplete files and coverage take precedence',()=>{
  for(const [expected,change] of [
    ['identity',s=>{s.rows[0].after.calls[5][0]='S Kylinge'}],
    ['incomplete',s=>{delete s.rows[0].before.stopIds}],
    ['coverage',s=>{s.rows[0].reason='coverage_gap'}],
  ]){
    const source=report(base)
    change(source)
    const result=checkBoarding(source,base)
    assert.equal(result.reason,expected)
    assert.equal(result.publication,undefined)
    assert.equal(result.decision,'held')
  }
})

test('630 · a saved commute with conflicting evidence withdraws its earlier preview',()=>{
  const q={...base,oldDate:newDate}
  const now=Date.parse('2026-12-13T10:00:00Z')
  const source=report(q)
  const journey=journeyFrom(q,checkBoarding(report(q,0,0),q))
  assert.ok(journey)
  const entry={id:'a',status:'changed',report:'a',start:newDate,end:newDate,skipped:[],
    previous:'2026-12-03',version:'2026-12-10',inputs:source.hashes}
  const data={mode:'demo',routes:[route],events:[entry]}
  const finding=recheck(journey,{mode:'demo',data,entry,report:source},now)
  assert.equal(finding.decision,'held')
  assert.equal(finding.result.reason,'publication')
  assert.deepEqual(finding.result.publication.missingOn,[newDate])
  const earlier=checkBoarding(source,{...q,to:'Kylinge väg 121'},'pre-north')
  const previous=preview(null,journey,'demo',{date:newDate,decision:'warn',issue:null,result:earlier},now).draft
  assert.ok(previous)
  for(const prior of [null,previous]){
    assert.deepEqual(preview(prior,journey,'demo',finding,now),{state:'blocked',draft:null})
  }
})
