import {readFileSync} from 'node:fs'
import {deepStrictEqual} from 'node:assert'
import {parseReport} from '../../src/report.ts'
import {scaleQuestion} from '../../src/scaleStudy.ts'
import {compare} from './transfer.mjs'

// Only original minutes, names and the authenticated reports enter this process.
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
    const result=compare(report,q)
    deepStrictEqual(result,compare(flipped,q),'Row order changed '+c.id)
    return {id:c.id,...result}
  })
})
process.stdout.write(JSON.stringify(answers))
