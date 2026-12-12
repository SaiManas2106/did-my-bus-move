// The same production code used by the local app. Only the timetable and
// old query fields cross this boundary, never any expected or measured result.
import { readFileSync } from 'node:fs'
import { parseReport } from '../../src/report.ts'
import { checkBoarding } from '../../src/boarding.ts'

const inputs = JSON.parse(readFileSync(0,'utf8'))
const output = inputs.map(({file, queries})=>{
  const report = parseReport(JSON.parse(readFileSync(file,'utf8')))
  return queries.map(q=>checkBoarding(report,q))
})
process.stdout.write(JSON.stringify(output))
