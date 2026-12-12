import test from 'node:test'
import assert from 'node:assert/strict'
import { calendarOffset, firstPendingObservation, pendingPublication, parseMonitor, monitorReport, selectedCheck, summarize } from '../src/monitor.ts'
import { labels } from '../src/monitorText.ts'

const start = '2026-12-14'
const check = {
  id:'a'.repeat(24), status:'updated', checked:'2026-12-10T09:00:00Z',
  start, end:start, report:true, version:'2026-12-10', previous:'2026-12-03', published:null,
  digest:'c'.repeat(64), inputs:['a'.repeat(64),'b'.repeat(64)], issue:null, skipped:[], diagnostics:[],
}
const repeat = {
  ...check, id:'b'.repeat(24), status:'unchanged', checked:'2026-12-11T09:00:00Z',
  previous:check.version, inputs:null, report:false,
}
const replay = {
  format:'bus-monitor/1', mode:'demo', intervalMinutes:null, nextCheck:null,
  routes:['150'], days:1, events:[repeat,check],
}
const live = {...replay, mode:'local', intervalMinutes:360, nextCheck:'2026-12-11T15:00:00Z'}

function trip(kungsplan) {
  return {
    id:'01', agency:'Blekingetrafiken', headsign:'', direction:'', from:'Kallinge torg', to:'Karlskrona centrum',
    time:20700, arrival:24240, stopIds:['A','B','C'],
    calls:[
      ['Kallinge torg',null,20700,true,false,true],
      ['Karlskrona Kungsplan',kungsplan,kungsplan,true,true,true],
      ['Karlskrona centrum',24240,null,false,true,true],
    ],
  }
}

function report() {
  return {
    format:'did-my-bus-move/1', source:'local', board:null, pairs:[[start,start]],
    hashes:[...check.inputs], quality:{versions:[check.previous,check.version], coverage:[[null,null],[null,null]], cases:[]},
    rows:[{route:'150',oldDate:start,newDate:start,before:trip(24120),after:trip(24060),
      kind:'changed',reason:'same_stops',alternatives:[]}],
    counts:{changed:1},
  }
}

test('default to the latest report even when a later check has no new file', () => {
  const data = parseMonitor(replay,'demo')
  assert.equal(selectedCheck(data,''),check)
  assert.equal(selectedCheck(data,'removed-from-history'),check)
  assert.equal(selectedCheck(data,repeat.id),repeat)
  assert.equal(selectedCheck(parseMonitor({...live,events:[]},'local'),''),undefined)
  assert.equal(selectedCheck({...data,events:[repeat]},''),repeat)
})

test('only a pending local publication shows its earliest retained observation, even across a missed reading', () => {
  const pending = {...repeat,published:'2026-12-11'}
  const first = {...pending,id:'c'.repeat(24),checked:'2026-12-10T23:10:00Z'}
  const missed = {...repeat,id:'d'.repeat(24),checked:'2026-12-11T03:00:00Z'}
  const data = parseMonitor({...live,events:[pending,missed,first,{...check,published:check.version}]},'local')
  assert.equal(firstPendingObservation(data),first.checked)
  assert.equal(firstPendingObservation({...data,mode:'demo'}),null)
  assert.equal(firstPendingObservation({...live,events:[]}),null)
  assert.equal(firstPendingObservation({...live,events:[pending,check]}),pending.checked)
  assert.equal(firstPendingObservation({...live,events:[missed,first]}),first.checked)
  assert.equal(firstPendingObservation({...live,events:[missed,check]}),null)
  for (const change of [{version:null},{published:repeat.version},{published:'2026-12-08'}]) {
    assert.equal(firstPendingObservation({...live,events:[{...pending,...change},first]}),null)
  }
})

test('a pending publication survives history pruning without inventing a first observation',()=>{
  const data = parseMonitor({...live,latestPublication:'2026-12-11',retrying:true},'local')
  assert.equal(pendingPublication(data),'2026-12-11')
  assert.equal(firstPendingObservation(data),null)
  assert.equal(pendingPublication({...data,latestPublication:repeat.version}),null)
  assert.throws(()=>parseMonitor({...live,latestPublication:'2026-02-29'},'local'))
  assert.throws(()=>parseMonitor({...live,retrying:'false'},'local'))
  assert.throws(()=>parseMonitor({...replay,retrying:true},'demo'))
  assert.throws(()=>parseMonitor({...replay,latestPublication:repeat.version},'demo'))
})

test('service dates are offset from the selected Stockholm check day, including midnight and DST', () => {
  assert.equal(calendarOffset(start,'2026-12-13T22:59:59Z'),1)
  assert.equal(calendarOffset(start,'2026-12-13T23:00:00Z'),0)
  assert.equal(calendarOffset(start,'2026-12-14T23:00:00Z'),-1)
  assert.equal(calendarOffset('2026-06-05','2026-06-04T22:00:00Z'),0)
  assert.equal(calendarOffset('2026-03-30','2026-03-28T23:00:00Z'),1)
  assert.equal(calendarOffset('2026-10-26','2026-10-24T22:00:00Z'),1)
  assert.equal(calendarOffset(undefined,check.checked),null)
  assert.equal(calendarOffset(start,null),null)
  assert.equal(labels.en.offset(calendarOffset(start,check.checked),true),'4 calendar days after this simulated check')
  assert.equal(labels.sv.offset(-1,false),'1 kalenderdag före den här kontrollen')
  assert.equal(labels.en.offset(0,false),'Same day as this check')
})

test('an archive replay cannot impersonate a local monitor or invent a report path', () => {
  assert.throws(()=>parseMonitor(replay,'local'))
  for (const bad of [
    {mode:'local'}, {format:'bus-monitor/2'}, {routes:['150','150']}, {events:[check,repeat]},
    {intervalMinutes:360,nextCheck:live.nextCheck}, {events:[repeat,repeat]}, {days:2}, {events:Array(61).fill(check)},
  ]) assert.throws(()=>parseMonitor({...replay,...bad},'demo'))
  for (const change of [
    {id:'../report.json'}, {id:'a'.repeat(23)+'/'}, {checked:'2026-02-29T00:00:00Z'},
    {checked:'2026-12-10T09:00:00.500Z'}, {published:'invalid'}, {digest:'fake'}, {report:false},
    {inputs:null}, {inputs:['abc','bad']}, {version:null}, {skipped:['2026-12-21']},
    {status:'success'}, {issue:'http://untrusted.invalid/'},
  ]) assert.throws(()=>parseMonitor({...replay,events:[{...check,...change}]},'demo'))
})

test('held checks carry scoped count diagnostics, while failed checks cannot claim a comparison', () => {
  const diagnostics = [{kind:'missing',date:start,route:'150',old:44,new:0}]
  const held = {...check,status:'held',issue:'coverage',diagnostics,published:'2026-12-11'}
  const data = parseMonitor({...live,events:[held]},'local')
  assert.equal(data.events[0].published,'2026-12-11')
  for (const bad of [{old:-1}, {route:'600'}, {new:44}, {date:'2026-12-13'}, {kind:'rise'}]) {
    assert.throws(()=>parseMonitor({...live,events:[{...held,diagnostics:[{...diagnostics[0],...bad}]}]},'local'))
  }
  const failed = {...repeat,status:'failed',issue:'source',digest:null,version:null}
  assert.equal(parseMonitor({...live,events:[failed]},'local').events[0].issue,'source')
  assert.throws(()=>parseMonitor({...live,events:[{...failed,report:true}]},'local'))
})

test('a report must match both input digests, release versions, dates, operator and route scope', () => {
  for (const mutate of [
    r=>{r.hashes[0]='d'.repeat(64)}, r=>{r.hashes[1]=check.digest}, r=>r.hashes.reverse(),
    r=>{r.quality.versions[0]='2026-12-02'}, r=>{r.rows[0].route='1'},
    r=>{r.rows[0].before.agency='Other'}, r=>{r.board='Kungsplan'},
    r=>{r.rows[0].oldDate=r.pairs[0][0]='2026-12-07'},
  ]) {
    const data = report()
    mutate(data)
    assert.throws(()=>monitorReport(data,check,replay.routes),String(mutate))
  }
  assert.throws(()=>monitorReport(report(),repeat,replay.routes))
  assert.throws(()=>monitorReport(report(),{...check,skipped:[start]},replay.routes))
})

test('stop timing changes are measured at the affected call without moving the origin', () => {
  const parsed = monitorReport(report(),check,replay.routes)
  const result = summarize(parsed)
  assert.deepEqual(result.days,[start])
  assert.equal(result.counts.times,1)
  const [shift] = result.shifts
  assert.equal(shift.row.before.calls[shift.index][0],'Karlskrona Kungsplan')
  assert.equal(shift.to-shift.from,-60)
  assert.equal(shift.row.before.time,shift.row.after.time)
  assert.equal(shift.arrival,false)
  assert.deepEqual(summarize(parsed,'600').shifts,[])
  parsed.rows[0].after.calls[1][5] = false
  assert.deepEqual(summarize(parsed).shifts,[])
})
