// The production boarding check and calendar guard, exercised on real filtered reports.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {parseReport} from '../../src/report.ts'
import {checkBoarding} from '../../src/boarding.ts'
import {journeyFrom} from '../../src/savedJourneys.ts'
import {calendarIssue,calendarOptions,serviceMoment} from '../../src/serviceCalendar.ts'

const [school,holiday]=process.argv.slice(2).map(p=>parseReport(JSON.parse(readFileSync(p,'utf8'))))
function inspect(report,day,route,from,to,at,expectedDecision,expectedReason,expectedIssue) {
  const q={agency:'Blekingetrafiken',route,from,to,at,oldDate:day,newDate:day}
  if (report===school) q.newDate='2026-11-27'
  const result=calendarOptions(q,checkBoarding(report,q))
  const issue=calendarIssue(q,result)
  assert.deepEqual([result.decision,result.reason,issue],[expectedDecision,expectedReason,expectedIssue],
    day+' · '+route+' · '+at)
  assert.equal(!!journeyFrom(q,result),expectedDecision==='quiet' && !expectedIssue)
  return result
}
inspect(school,'2026-11-20','250','Bräkne-Hoby station','Ronneby Resecentrum',26640,'held','school','school')
for(const [day] of holiday.pairs) {
  const weekday=day==='2026-12-23'
  inspect(holiday,day,'600','Ronneby Resecentrum','Karlskrona Kungsplan',19680,
    weekday?'quiet':'held',weekday?'retained':'coverage',null)
  inspect(holiday,day,'1','Lyckeby Slottsbacken','Saltö',18960,
    weekday?'missing':'quiet',weekday?'unavailable':'retained',null)
}
for (const [service,boarding,decision,reason,issue] of [
  ['2026-12-24','2026-12-25','quiet','retained','holiday'],
  ['2026-12-25','2026-12-26','held','uncertain',null],
  ['2026-12-31','2027-01-01','quiet','retained',null],
]) {
  inspect(holiday,service,'150','Kallinge torg','Karlskrona centrum',90300,decision,reason,issue)
  assert.deepEqual(serviceMoment(service,90300),{day:boarding,clock:'01:05',instant:Date.parse(boarding+'T00:05:00Z')})
}
const evening=inspect(holiday,'2026-12-24','150','Karlskrona centrum','Kallinge torg',80100,'quiet','retained',null)
assert.equal(evening.earlier,76500)
assert.equal(evening.later,null)
console.log('19 boarding and calendar checks matched, including three overnight examples at 25:05.')
