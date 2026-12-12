// Use the UI's production functions without passing the printed results.
import { readFileSync } from 'node:fs'
import { parseReport } from '../../src/report.ts'
import { checkBoarding } from '../../src/boarding.ts'
import { inspectStopTime } from '../../src/stopTime.ts'

const {file,queries}=JSON.parse(readFileSync(0,'utf8'))
const report=parseReport(JSON.parse(readFileSync(file,'utf8')))
const results=queries.map(q=>{
  const result=checkBoarding(report,q)
  return {decision:result.decision,reason:result.reason,split:result.split,
    stopTime:inspectStopTime(report,q,result)}
})
process.stdout.write(JSON.stringify(results))
