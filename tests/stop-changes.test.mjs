import test from 'node:test'
import assert from 'node:assert/strict'
import {stopChanges} from '../src/stopChanges.ts'

function sample() {
  const calls = [['Start',null,3600,true,false,true],['Town',3800,3900,true,true,true],['End',4500,null,false,true,true]]
  const before = {stopIds:['01','02','03'],calls,from:'Start',time:3600}
  const after = structuredClone(before)
  after.calls[1][1]+=60
  after.calls[1][2]+=60
  return {rows:[{kind:'changed',route:'150',newDate:'2026-12-19',before,after}]}
}
test('count a single permitted departure per changed visit, with arrival as a fallback',()=>{
  const report=sample()
  const stops=stopChanges(report,'150')
  assert.equal(stops[0].shifts.length,1)
  assert.equal(stops[0].shifts[0].before,3900)
  assert.equal(stops[0].shifts[0].arrival,false)
  report.rows[0].after.calls[1][3]=false
  assert.equal(stopChanges(report,'')[0].shifts[0].arrival,true)
  report.rows[0].before.calls[1][4]=false
  assert.deepEqual(stopChanges(report,''),[])
})
test('exclude uncertain journeys, changed stop identity, untimed calls and other routes',()=>{
  for (const change of [r=>r.kind='review',r=>r.kind='stop_pattern',r=>r.after.stopIds[1]='04',
    r=>r.before.calls[1][5]=false,r=>r.route='600',r=>r.after=null]){
    const report=sample()
    change(report.rows[0])
    assert.deepEqual(stopChanges(report,'150'),[])
  }
})
