import {readFileSync} from 'node:fs'
import {deepStrictEqual,ok} from 'node:assert'
import {parseReport} from '../../src/report.ts'
import {prepareAutomatic} from '../../src/automatic.ts'
import {scaleQuestion} from '../../src/scaleStudy.ts'

// Never send the expected answer or a question identifier to the checker.
const groups=JSON.parse(readFileSync(0,'utf8'))
const answers=[]
for(const {file,route,dates,questions} of groups){
  const report=parseReport(JSON.parse(readFileSync(file,'utf8')))
  const reversed=structuredClone(report)
  reversed.rows.reverse()
  for(const c of reversed.quality.cases)c.rows=c.rows.map(i=>reversed.rows.length-1-i)
  const check=await prepareAutomatic(report)
  const flip=await prepareAutomatic(parseReport(reversed))
  ok(check&&flip,'Unverified line '+route)
  answers.push(questions.map(c=>{
    deepStrictEqual(Object.keys(c).sort(),['from','id','time','to'])
    const q=scaleQuestion({route,dates},c)
    const result=check(q)
    deepStrictEqual(result,flip(q),'Row order changed '+c.id)
    const {previous,answer,method,reason}=result
    const stops=process.argv.includes('--stops')?{originId:result.originId,destinationId:result.destinationId}:{}
    return {id:c.id,previous,answer,method,reason,...stops}
  }))
}
process.stdout.write(JSON.stringify(answers))
