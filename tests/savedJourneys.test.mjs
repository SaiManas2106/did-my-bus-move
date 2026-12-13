import test from 'node:test'
import assert from 'node:assert/strict'
import { checkBoarding } from '../src/boarding.ts'
import { parseMonitor, monitorReport } from '../src/monitor.ts'
import {
  journeyFrom, journeyKey, editJourneys, decodeJourneys, journeyLimit, snapshot, storageKey, recheck,
} from '../src/savedJourneys.ts'

const date = '2026-12-14' // Monday, Stockholm
const now = Date.parse(date+'T08:10:00Z')
const query = {agency:'Blekingetrafiken', route:'600', from:'Centralen', to:'Kyrkan',
  oldDate:date, newDate:date, at:7*3600+2}

function comparison({mode='local', shift=0, ids=['a','b'], at=query.at, day=date, route=query.route}={}) {
  const {agency,from,to} = query
  function side(id,time) {
    const arrival = time+600
    return {agency,id,from,to,direction:'',headsign:to,time,arrival,stopIds:ids,
      calls:[[from,time,time,true,false,true],[to,arrival,arrival,false,true,true]]}
  }
  const kind = !shift ? 'unchanged' : shift<0 ? 'earlier' : 'later'
  const row = {route,oldDate:day,newDate:day,before:side('old',at),after:side('new',at+shift),
    kind,reason:'same_stops',alternatives:[]}
  const entry = {
    id:'0'.repeat(24), status:'updated', checked:date+'T08:00:00Z', version:date,
    previous:'2026-12-07', digest:'f'.repeat(64), inputs:['a'.repeat(64),'b'.repeat(64)],
    published:date, start:day, end:day, report:true, issue:null, skipped:[], diagnostics:[],
  }
  const data = parseMonitor({
    format:'bus-monitor/1',mode,days:1,routes:['600','150'],intervalMinutes:null,nextCheck:null,events:[entry],
  },mode)
  const report = monitorReport({
    format:'did-my-bus-move/1',source:'synthetic',board:null,hashes:[...entry.inputs],pairs:[[day,day]],
    counts:{[kind]:1},rows:[row],quality:{versions:[entry.previous,entry.version],coverage:[[day,day],[day,day]],cases:[]},
  },entry,data.routes)
  return {mode,entry,data,report}
}

const anchor = checkBoarding(comparison().report,query)
const saved = journeyFrom(query,anchor)

function memory(initial=null) {
  let raw = initial
  return {
    getItem(key) { assert.equal(key,storageKey); return raw },
    setItem(key,value) { assert.equal(key,storageKey); raw=value },
    removeItem(key) { assert.equal(key,storageKey); raw=null },
  }
}

test('only an identified direct boarding on matching service weekdays can be saved',()=>{
  assert.deepEqual(saved,{agency:query.agency,route:'600',from:'Centralen',to:'Kyrkan',
    originId:'a',destinationId:'b',at:query.at,weekday:1})
  const warned = checkBoarding(comparison({shift:60}).report,query)
  assert.deepEqual(journeyFrom(query,warned),saved)
  for (const change of [{decision:'held'},{decision:'missing'},{destinationId:null},{originId:null},
    {oldId:null},{anchors:2},{split:{}},{destinationId:'a'}]) {
    assert.equal(journeyFrom(query,{...anchor,...change}),null)
  }
  assert.equal(journeyFrom({...query,newDate:'2026-12-15'},anchor),null)
  assert.equal(journeyFrom({...query,newDate:'2026-12-21'},anchor).weekday,1)
  assert.equal(journeyFrom({...query,at:90000},anchor).weekday,1)
})

test('identity uses ordered IDs, line, agency, weekday and exact seconds, never transient labels or trip IDs',()=>{
  const key = journeyKey(saved)
  assert.equal(journeyKey({...saved,from:'Centralen B'}),key)
  for (const change of [{originId:'b',destinationId:'a'},{originId:'c'},{destinationId:'c'},
    {route:'150'},{agency:'Another'},{weekday:0},{at:saved.at+1}]) {
    assert.notEqual(journeyKey({...saved,...change}),key)
  }
})

test('writes merge against the latest snapshot, suppress duplicates and protect a stale clear',()=>{
  const store = memory()
  const add = journey=>editJourneys({type:'add',journey},store)
  const remove = journey=>editJourneys({type:'remove',journey},store)
  assert.deepEqual(decodeJourneys(snapshot(store)),{items:[],issue:null})
  assert.equal(add(saved),null)
  const expected = snapshot(store)
  assert.equal(add({...saved,from:'Renamed'}),null)
  assert.equal(snapshot(store),expected)
  const extra = {...saved,weekday:3}
  assert.equal(add(extra),null)
  assert.equal(editJourneys({type:'clear',expected},store),'changed')
  assert.deepEqual(decodeJourneys(snapshot(store)).items,[saved,extra])
  assert.equal(remove(saved),null)
  assert.equal(remove(saved),null)
  assert.deepEqual(decodeJourneys(snapshot(store)).items,[extra])
  assert.equal(remove(extra),null)
  assert.equal(snapshot(store),null)
})

test('malformed, duplicated and oversized lists stay untouched until explicitly cleared',()=>{
  for (const raw of ['','not-json','{}','[null]',JSON.stringify([saved,saved]),' '.repeat(65536)+'[]',
    ...[{at:-1},{at:360000},{at:5.1},{weekday:7},{route:''},{from:'a\nb'},{destinationId:'a'},
      {from:' KYRKAN'},{oldId:'transient'}].map(change=>JSON.stringify([{...saved,...change}]))]) {
    const store = memory(raw)
    assert.deepEqual(decodeJourneys(snapshot(store)),{items:[],issue:'corrupt'})
    assert.equal(editJourneys({type:'add',journey:saved},store),'corrupt')
    assert.equal(snapshot(store),raw)
    assert.equal(editJourneys({type:'clear',expected:raw},store),null)
    assert.equal(snapshot(store),null)
  }
})

test('disabled storage, quota, concurrent changes and a full list fail visibly',()=>{
  const edit = {type:'add',journey:saved}
  const denied = {...memory(),getItem(){throw new DOMException('Denied','SecurityError')}}
  assert.equal(decodeJourneys(snapshot(denied)).issue,'blocked')
  assert.equal(editJourneys(edit,denied),'blocked')
  const full = {...memory(),setItem(){throw new DOMException('Full','QuotaExceededError')}}
  assert.equal(editJourneys(edit,full),'quota')
  assert.equal(snapshot(full),null)
  const silent = {...memory(),setItem(){}}
  assert.equal(editJourneys(edit,silent),'changed')
  let reads=0, writes=0
  const conflict = {getItem(){return reads++ ? '[]' : null},setItem(){writes++}}
  assert.equal(editJourneys(edit,conflict),'changed')
  assert.equal(writes,0)
  const list = Array.from({length:journeyLimit},(_,at)=>({...saved,at}))
  const store = memory(JSON.stringify(list))
  assert.equal(editJourneys(edit,store),'full')
  assert.deepEqual(decodeJourneys(snapshot(store)).items,list)
})

function held(context,issue,journey=saved,time=now) {
  const result = recheck(journey,context,time)
  assert.equal(result.decision,'held')
  assert.equal(result.issue,issue)
}

test('rechecks the original departure at second resolution instead of following a nearby trip',()=>{
  assert.equal(recheck(saved,comparison(),now).decision,'quiet')
  // The saved time is 07:00:02. Any other second within the displayed
  // minute fails the exact check but cannot justify a passenger warning.
  for (let second=0;second<60;second++) {
    const shift=second-query.at%60
    if (!shift) continue
    const uncertain=recheck(saved,comparison({shift}),now)
    assert.equal(uncertain.decision,'held')
    assert.equal(uncertain.issue,'unresolved')
    assert.equal(uncertain.result.reason,'uncertain')
    assert.equal(uncertain.result.earlier,null)
    assert.equal(uncertain.result.later,null)
  }
  for (const shift of [-60,-3,58,60]) {
    const moved=recheck(saved,comparison({shift}),now)
    assert.equal(moved.decision,'warn')
    assert.equal(moved.result[shift<0?'earlier':'later'],query.at+shift)
    assert.equal(moved.date,date)
  }
  held(comparison({at:query.at-1}),'unresolved')
  held(comparison({ids:['new-origin','b']}),'identity')
  held(comparison({ids:['a','new-destination']}),'identity')
  held(comparison(),'unsupported',{...saved,agency:'Other'})
  held(comparison(),'unsupported',{...saved,route:'5'})
  held(comparison({route:'150'}),'coverage')
  held(comparison(),'coverage',{...saved,weekday:5})
})

test('dated archive replays cannot turn into local claims, and unavailable or unmatched reports are held',()=>{
  const demo = comparison({mode:'demo'})
  assert.equal(recheck(saved,demo,Date.parse('2029-01-01')).decision,'quiet')
  held({...demo,mode:'local'},'offline')
  held({mode:'local'},'offline')
  held({...comparison(),loading:true},'loading')
  held({...comparison(),entry:undefined},'noReport')
  held({...comparison(),report:null},'invalid')
  const mismatched = comparison()
  mismatched.report.hashes[1]='7'.repeat(64)
  held(mismatched,'invalid')
})

function reaffirm(context) {
  const latest = {...context.entry,id:'1'.repeat(24),checked:date+'T08:05:00Z',
    status:'unchanged',previous:date,report:false,inputs:null}
  context.data.events.unshift(latest)
  return latest
}

test('only a consecutive same-digest check can reaffirm the last compared edition',()=>{
  const context = comparison()
  const latest = reaffirm(context)
  assert.equal(recheck(saved,context,now).decision,'quiet')
  for (const [change,issue] of [
    [{status:'failed',issue:'source'},'blocked'],[{status:'held',issue:'coverage'},'blocked'],
    [{status:'baseline'},'older'],[{status:'reissued'},'older'],[{status:'updated'},'older'],
    [{digest:'d'.repeat(64)},'older'],[{version:'2026-12-15'},'older'],
    [{published:'2026-12-15'},'pending'],[{skipped:[date]},'coverage'],
  ]) {
    const next = comparison()
    Object.assign(reaffirm(next),change)
    held(next,issue)
  }
  latest.status='failed'
  latest.issue='source'
  reaffirm(context)
  held(context,'older')
})

test('a monitor without two editions explains the wait without asking for an unavailable report',()=>{
  const context = comparison()
  Object.assign(context.entry,{status:'baseline',previous:null,report:false,inputs:null})
  context.report=null
  held(context,'waiting')
  context.entry.published='2026-12-15'
  held(context,'pending')
  context.data.events=[]
  held(context,'waiting')
})

test('a missed publication reading never restores a reassuring saved result',()=>{
  const context = comparison()
  context.entry.published='2026-12-15'
  const latest = reaffirm(context)
  latest.published=null
  held(context,'pending')
  context.entry.published=null
  held(context,'publication')
  context.entry.published=date
  held(context,'publication')
  latest.published='2026-12-13'
  held(context,'publication')
  latest.published=date
  assert.equal(recheck(saved,context,now).decision,'quiet')
})

test('Stockholm service dates, stale checks, publication age and interrupted polling prevent stale reassurance',()=>{
  const context = comparison()
  const midnight = Date.parse('2026-12-14T23:00:00Z')
  assert.equal(recheck(saved,context,midnight-1).decision,'quiet')
  held(context,'coverage',saved,midnight)
  held(context,'stale',saved,now+86400000)
  held(context,'stale',saved,now-3600000)
  context.data.retrying=true
  context.data.nextCheck='2026-12-14T11:00:00Z'
  held(context,'stale')
  context.data.retrying=false
  assert.equal(recheck(saved,context,now).decision,'quiet')
  context.data.nextCheck='2026-12-14T08:01:00Z'
  held(context,'stale')
  const old = comparison()
  old.entry.version='2026-12-06'
  held(old,'stale')
})
