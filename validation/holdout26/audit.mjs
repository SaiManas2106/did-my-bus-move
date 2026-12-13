// Exercise the actual published checker on the distributable reports in both
// row orders. The expected decision, score and second printed time are never inputs.
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import { parseReport } from './frozen/src/report.ts'
import { checkBoarding } from './frozen/src/boarding.ts'

const published={
  "src/boarding.ts": "f5e0cca792131491257a212785e52e3cfe6023bfc2c7a9c0aaa2cfa4b903c6f1",
  "src/report.ts": "2d3155ed5089da97c0136ed8db4d7d9d3e8abf9c022bad287ca0afd7d0085286",
  "src/serviceCalendar.ts": "ce12b289a6e5911aa83cde29771aa8c8a9d3d04222e56470fbfab2b886622117",
  "src/stopIdentity.ts": "7fb2f426f8c3834093d737b1dd82744754c7f799de51a1fe43dc36476002d289",
  "src/weekdayEvidence.ts": "e8b1a8e768be9552e8616e5104dea1f5aea03cfe55da9ec477caebd2abcb61cf",
  "src/pairedLoop.ts": "b1db1e9e3b33933027163d4c897bebc8f77c3caff4dcf419947854176e58d49f",
  "src/loopBoarding.ts": "0148dcfdb4093714fa28e5d8662b1bee9f2f3cf92a19098a3affa8fb22b1b635",
  "src/distantBoarding.ts": "7f406912a8aba350b31fd310f4b84cd4441844b7e2df8f50da465043b5497ec2",
  "validation/boarding/run.mjs": "ba84dd9b65d85e5fbd52e016afcc2c0f04e985ae77c36637a349d5753abdf0a9"
}
for(const [file,pin] of Object.entries(published)){
  const content=readFileSync(new URL('./frozen/'+file,import.meta.url),'utf8').replaceAll('\r\n','\n')
  assert.equal(createHash('sha256').update(content).digest('hex'),pin,
    file+' differs from 8f15278. Preserve the frozen implementation for this study before revising it.')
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
    assert.notEqual(outcome,'falseWarning',id+' false warning')
    assert.notEqual(outcome,'miss',id+' incorrect quiet')
  }
}
assert.equal(cases.size,388)
assert.equal(cases.size,study.summary.replayed)
console.log(cases.size,'original predictions reproduced from the published reports in both row orders.')
