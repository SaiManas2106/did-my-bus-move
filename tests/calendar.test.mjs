import test from 'node:test'
import assert from 'node:assert/strict'
import {checkBoarding} from '../src/boarding.ts'
import {calendarIssue, calendarOptions, holidayService, schoolConflict, serviceMoment, nextStockholmMidnight} from '../src/serviceCalendar.ts'
import {journeyFrom, recheck} from '../src/savedJourneys.ts'
import {parseMonitor, monitorReport} from '../src/monitor.ts'

const agency='Blekingetrafiken'
const fullDay=86400
const night=90300

test('edition age advances at Swedish midnight through short and long calendar days',()=>{
  for (const [before,after] of [
    ['2026-03-28T22:59:59.999Z','2026-03-28T23:00:00Z'],
    ['2026-03-28T23:00:00Z','2026-03-29T22:00:00Z'],
    ['2026-10-24T21:59:59.999Z','2026-10-24T22:00:00Z'],
    ['2026-10-24T22:00:00Z','2026-10-25T23:00:00Z'],
    ['2026-12-31T22:59:59Z','2026-12-31T23:00:00Z'],
  ]) assert.equal(nextStockholmMidnight(Date.parse(before)),Date.parse(after))
})

test('Stockholm service times retain seconds, leap days and previous service dates across New Year',()=>{
  for (const [service,at,day,clock,utc] of [
    ['2026-12-31',night,'2027-01-01','01:05','2027-01-01T00:05:00Z'],
    ['2026-12-31',0,'2026-12-31','00:00','2026-12-30T23:00:00Z'],
    ['2026-07-04',night+3,'2026-07-05','01:05:03','2026-07-04T23:05:03Z'],
    ['2024-02-28',fullDay,'2024-02-29','00:00','2024-02-28T23:00:00Z'],
    ['2026-12-28',359999,'2027-01-01','03:59:59','2027-01-01T02:59:59Z'],
  ]) assert.deepEqual(serviceMoment(service,at),{day,clock,instant:Date.parse(utc)})
})

test('incomplete or impossible service dates and times never produce an instant',()=>{
  const invalid={day:'',clock:'',instant:null}
  for(const date of ['2026-02-29','2026-04-31','0000-01-01','9999-12-31','2026-01-02T00:00:00Z',
    '2026-1-2','20260101','2026-W37-1','2026-01-01\n',null,5,undefined]) {
    assert.deepEqual(serviceMoment(date,night),invalid,String(date))
  }
  for(const time of [null,900.5,NaN,Infinity,'900',-1,360000]) {
    assert.deepEqual(serviceMoment('2026-01-01',time),invalid)
  }
})

test('missing, repeated and shifted local readings on both sides of daylight changes cannot be used for alerts',()=>{
  for (const [eve,transition,utc] of [
    ['2026-03-28','2026-03-29','2026-03-29T01:00:00Z'],
    ['2026-10-24','2026-10-25','2026-10-25T02:00:00Z'],
  ]) {
    for (const time of [0,3600,7200,9000,10799]) assert.equal(serviceMoment(transition,time).instant,null)
    assert.equal(serviceMoment(transition,10800).instant,Date.parse(utc))
    assert.ok(serviceMoment(eve,fullDay+7199).instant)
    for (const time of [7200,9000,10800]) assert.equal(serviceMoment(eve,fullDay+time).instant,null)
  }
})

test('the 2026 notice applies only to its named bus service dates',()=>{
  for(const [date,expected] of [
    ['2026-12-24','saturdayNoNight'],['2026-12-25','sundayWithNight'],['2026-12-26','sunday'],
    ['2026-12-31','saturday'],['2027-01-01','sunday'],['2027-01-06','sunday'],
    ['2026-12-23',undefined],['2027-12-24',undefined],['2027-01-07',undefined],
  ]) {
    assert.equal(holidayService(agency,date),expected)
    assert.equal(holidayService('Another operator',date),undefined)
  }
})

function context(day,at,{route='150',originId='a',destinationId='b',shift=0,mode='demo'}={}) {
  const q={agency,route,from:'From',to:'To',at,oldDate:day,newDate:day}
  const journey={agency,route,from:q.from,to:q.to,at,originId,destinationId,weekday:new Date(day+'T00:00:00Z').getUTCDay()}
  const trip=(id,time)=>({
    agency,id,from:q.from,to:q.to,time,arrival:time+600,stopIds:[originId,destinationId],headsign:'',direction:'',
    calls:[[q.from,time,time,true,false,true],[q.to,time+600,time+600,false,true,true]],
  })
  const kind=shift>0?'later':shift<0?'earlier':'unchanged'
  const event={id:'0'.repeat(24),status:'updated',checked:day+'T22:30:00Z',previous:'2026-01-01',
    version:day,start:day,end:day,published:day,digest:'f'.repeat(64),issue:null,skipped:[],diagnostics:[],
    report:true,inputs:['a'.repeat(64),'b'.repeat(64)]}
  const data=parseMonitor({format:'bus-monitor/1',mode,days:1,routes:[route],
    intervalMinutes:null,nextCheck:null,events:[event]},mode)
  const report=monitorReport({format:'did-my-bus-move/1',source:'synthetic',board:null,pairs:[[day,day]],
    hashes:event.inputs,counts:{[kind]:1},quality:{versions:[event.previous,day],coverage:[[day,day],[day,day]],cases:[]},
    rows:[{route,oldDate:day,newDate:day,before:trip('before',at),after:trip('after',at+shift),
      kind,reason:'same_stops',alternatives:[]}]},event,[route])
  return {q,journey,ctx:{mode,data,entry:event,report}}
}

test('the school-day hold requires the exact printed time, direction, date, operator and station identifiers',()=>{
  const options={route:'250',originId:'740000368',destinationId:'740000069'}
  const {q,ctx,journey}=context('2026-11-27',26640,options)
  assert.equal(schoolConflict(q,journey),true)
  assert.equal(schoolConflict({...q,newDate:'2026-12-04'},journey),true)
  for(const change of [{at:26641},{route:'150'},{agency:'Another'},{oldDate:'2026-11-20',newDate:'2026-11-20'}]) {
    assert.equal(schoolConflict({...q,...change},journey),false)
  }
  assert.equal(schoolConflict(q,{...journey,originId:'740032365'}),false)
  assert.equal(schoolConflict(q,{originId:journey.destinationId,destinationId:journey.originId}),false)
  const result=checkBoarding(ctx.report,q)
  assert.equal(result.reason,'school')
  assert.equal(journeyFrom(q,result),null)
  assert.equal(recheck(journey,ctx).issue,'school')
})

test('a calendar hold cannot turn a raw timetable result into reassurance, a save or a replacement',()=>{
  for(const [day,at,expected] of [['2026-03-29',9000,'clock'],['2026-10-24',fullDay+9000,'clock'],
      ['2026-12-24',night,'holiday']]) {
    const {q,ctx,journey}=context(day,at)
    const result=checkBoarding(ctx.report,q)
    assert.equal(result.decision,'quiet')
    assert.equal(calendarIssue(q,result),expected)
    assert.equal(journeyFrom(q,result),null)
    assert.deepEqual(recheck(journey,ctx),{date:day,decision:'held',issue:expected,result:null})
  }
  const eve=context('2026-12-24',23*3600+55*60,{shift:600})
  assert.equal(recheck(eve.journey,eve.ctx).issue,'holiday')
  const day=context('2026-12-24',7*3600,{shift:60})
  assert.equal(recheck(day.journey,day.ctx).decision,'warn')
})

test('a questionable nearby option never overrides a confirmed earlier trip or leaks into a warning',()=>{
  const {q,ctx}=context('2026-12-24',80100)
  const raw={...checkBoarding(ctx.report,q),earlier:76500,later:87300,
    through:[{side:'after',boarding:87300}]}
  for (const decision of ['quiet','warn']) {
    const checked=calendarOptions(q,{...raw,decision})
    assert.equal(checked.decision,decision)
    assert.equal(checked.earlier,76500)
    assert.equal(checked.later,null)
    assert.deepEqual(checked.through,[])
    assert.equal(calendarIssue(q,checked),null)
    assert.equal(raw.later,87300)
  }
  assert.equal(calendarIssue(q,calendarOptions(q,{...raw,decision:'warn',earlier:null})),'holiday')
})

test('the saved weekday follows the GTFS date while a late pickup remains eligible after Stockholm midnight',()=>{
  const day='2026-12-31'
  const {q,ctx,journey}=context(day,night,{mode:'local'})
  const result=checkBoarding(ctx.report,q)
  assert.deepEqual(journeyFrom(q,result),journey)
  assert.equal(journey.weekday,4)
  for(const now of ['2026-12-31T22:59:59Z','2026-12-31T23:00:00Z','2027-01-01T00:04:59Z']) {
    const finding=recheck(journey,ctx,Date.parse(now))
    assert.equal(finding.decision,'quiet')
    assert.equal(finding.date,day)
  }
  assert.equal(recheck(journey,ctx,NaN).issue,'invalid')
  assert.equal(recheck({...journey,weekday:5},ctx,Date.parse('2027-01-01T00:04:59Z')).issue,'coverage')
  ctx.entry.skipped=[day]
  assert.equal(recheck(journey,ctx,Date.parse('2027-01-01T00:04:59Z')).issue,'coverage')
})

test('lack of service remains a hold on a holiday even when an adjacent date has trips',()=>{
  const {journey,ctx}=context('2026-12-24',19680,{route:'600'})
  ctx.report.rows=[]
  assert.equal(recheck(journey,ctx).issue,'holiday')
  assert.equal(recheck(journey,ctx).decision,'held')
})
