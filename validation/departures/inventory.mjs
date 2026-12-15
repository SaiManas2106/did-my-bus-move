import {readFileSync} from 'node:fs'
import {parseReport} from '../../src/report.ts'
import {archiveSignature} from '../../src/archiveSignature.ts'

const inventory={}
for(const path of process.argv.slice(2)){
  const report=parseReport(JSON.parse(readFileSync(path,'utf8')))
  const {route,oldDate,newDate}=report.rows[0]
  if(inventory[route]||report.rows.some(row=>row.route!==route||row.oldDate!==oldDate||row.newDate!==newDate))
    throw Error('Expected exactly one complete report per route')
  inventory[route]={oldDate,newDate,hash:await archiveSignature(report)}
}
console.log(JSON.stringify(inventory))
