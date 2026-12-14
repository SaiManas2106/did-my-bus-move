// The normal checker sees only query fields and a locally regenerated GTFS report.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {parseReport} from '../../src/report.ts'
import {checkBoarding} from '../../src/boarding.ts'
import {resolveForward} from '../../src/forwardStops.ts'

const inputs=JSON.parse(readFileSync(0,'utf8'))
const checked=inputs.map(({file,hash,queries})=>{
  const bytes=readFileSync(file)
  assert.equal(createHash('sha256').update(bytes).digest('hex'),hash)
  const report=parseReport(JSON.parse(bytes))
  const flipped=structuredClone(report)
  flipped.rows.reverse()
  for(const item of flipped.quality.cases)item.rows=item.rows.map(i=>flipped.rows.length-1-i)
  const reverse=parseReport(flipped)
  return queries.map(q=>{
    const before=checkBoarding(report,q)
    const next=resolveForward(report,q)
    assert.deepEqual(resolveForward(reverse,q),next)
    if(!next)return {before,answer:before,aliases:null}
    assert.deepEqual([before.decision,before.reason],['missing','unknown_stop'])
    const answer=checkBoarding(report,next)
    assert.deepEqual(checkBoarding(reverse,next),answer)
    return {before,answer,aliases:{mappedFrom:next.from,mappedTo:next.to}}
  })
})
process.stdout.write(JSON.stringify(checked))
