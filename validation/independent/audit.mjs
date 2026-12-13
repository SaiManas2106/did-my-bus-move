// Exercise the actual published checker on the distributable reports in both
// row orders. The expected decision, score and second printed time are never inputs.
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import { parseReport } from './frozen/src/report.ts'
import { checkBoarding } from './frozen/src/boarding.ts'

const published={
  "src/report.ts": "2d3155ed5089da97c0136ed8db4d7d9d3e8abf9c022bad287ca0afd7d0085286",
  "src/boarding.ts": "90faea024e9b329f5a25275ee0fa0ebc5cd0f8bd6bd09a29c34c8c4cbcda48bd",
  "src/stopIdentity.ts": "2f4ed8bc2f9e64b0627fd394ce0323fc310b4782dbdef8aedb07b09f085d1bbc",
  "src/serviceCalendar.ts": "ce12b289a6e5911aa83cde29771aa8c8a9d3d04222e56470fbfab2b886622117",
  "validation/boarding/run.mjs": "ba84dd9b65d85e5fbd52e016afcc2c0f04e985ae77c36637a349d5753abdf0a9"
}
for(const [file,pin] of Object.entries(published)){
  const content=readFileSync(new URL('./frozen/'+file,import.meta.url),'utf8').replaceAll('\r\n','\n')
  assert.equal(createHash('sha256').update(content).digest('hex'),pin,
    file+' differs from 4e1fb8f. Preserve the frozen implementation for this study before revising it.')
}

const json=name=>JSON.parse(readFileSync(new URL(name+'.json',import.meta.url),'utf8'))
const study=json('result'), frozen=json('first')
const cases=new Set()
for (const [phase,answers] of Object.entries(frozen)){
  const {cases:questions,dates:[oldDate,newDate]}=study[phase]
  assert.equal(questions.length,answers.length,phase)
  const sample=questions[0].sample
  const report=parseReport(json('../../public/comparisons/'+sample))
  const reversed=structuredClone(report)
  reversed.rows.reverse()
  for (const issue of reversed.quality.cases) {
    issue.rows=issue.rows.map(i=>report.rows.length-1-i)
  }
  const other=parseReport(reversed)
  for(const [i,c] of questions.entries()){
    const {id,route,from,to,before}=c
    assert.equal(c.sample,sample,id)
    const key=JSON.stringify([route,from,to,before])
    assert.ok(!cases.has(key),id)
    cases.add(key)
    const [hour,minute]=before.split(':').map(Number)
    const query={agency:'Blekingetrafiken',route,oldDate,newDate,from,to,at:hour*3600+minute*60}
    const result=checkBoarding(report,query)
    assert.deepEqual(result,answers[i],id)
    assert.deepEqual(checkBoarding(other,query),answers[i],id+' reversed')
    const outcome=result.decision==='quiet' ? (c.retained?'correctQuiet':'miss')
      : result.decision==='warn' ? (c.retained?'falseWarning':'hit') : result.decision
    assert.equal(c.outcome,outcome,id)
  }
}
assert.equal(cases.size,274)
assert.equal(cases.size,study.summary.replayed)
console.log(cases.size,'original predictions reproduced from the published reports in both row orders.')
