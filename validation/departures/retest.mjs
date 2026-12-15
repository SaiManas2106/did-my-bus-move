// The only inputs here are the previous dates' questions and full timetable
// comparisons. Do not send print labels or scored answers to this process.
import {readFileSync} from 'node:fs'
import {deepStrictEqual} from 'node:assert'
import {parseReport} from '../../src/report.ts'
import {scaleQuestion} from '../../src/scaleStudy.ts'
import {checkBoarding} from '../../src/boarding.ts'
import {calendarIssue} from '../../src/serviceCalendar.ts'
import {checkedAdvice} from '../../src/sourceAgreement.ts'
import {translatedStop} from './transfer.mjs'
import {remap} from './locations.mjs'
import {direction} from './direction.mjs'
import {passDalby} from './dalby.mjs'

const answer=r=>r.decision==='warn'?'changed':r.decision==='quiet'?'same':'held'
function check(report,q){
  const read=query=>{
    const checked=checkedAdvice(query,checkBoarding(report,query))
    if(calendarIssue(query,checked))throw Error('Unexpected calendar')
    return checked
  }
  const first=read(q)
  const base={guarded:answer(first),initialReason:first.reason,answer:answer(first),reason:first.reason,method:'original'}
  if(first.dispute)return {...base,method:'dispute'}
  if(base.guarded!=='held')return base
  const corrected=first.reason==='unknown_stop'?(translatedStop(report,q)??remap(report,q)):null
  const query=corrected??q
  const current=corrected?read(query):first
  if(current.dispute)return {...base,method:'dispute',reason:current.reason}
  if(answer(current)!=='held')return {...base,method:'station',answer:answer(current),reason:current.reason}
  const opposite=direction(report,query,current)
  if(opposite)return {...base,method:'direction',answer:opposite,
    reason:current.reason==='uncertain'?'duplicateCheck':'reverseOnly'}
  if(q.route==='5'&&['split','unknown_stop'].includes(current.reason)){
    const linked=passDalby(report,q)
    if(linked)return {...base,method:'dalby',answer:linked,reason:'datedService'}
  }
  return {...base,method:corrected?'station':'original',reason:current.reason}
}

const groups=JSON.parse(readFileSync(0,'utf8'))
const answers=groups.map(({file,route,dates,questions})=>{
  const data=JSON.parse(readFileSync(file,'utf8'))
  const report=parseReport(data)
  const reversed=structuredClone(data)
  reversed.rows.reverse()
  for(const c of reversed.quality.cases)c.rows=c.rows.map(i=>reversed.rows.length-1-i)
  const flipped=parseReport(reversed)
  return questions.map(c=>{
    deepStrictEqual(Object.keys(c).sort(),['from','id','time','to'])
    const q=scaleQuestion({route,dates},c)
    const result=check(report,q)
    deepStrictEqual(result,check(flipped,q),'Row order changed '+c.id)
    return {id:c.id,...result}
  })
})
process.stdout.write(JSON.stringify(answers))
