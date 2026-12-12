// Independent consistency checks over complete dated comparison reports.
// Run after npm run boarding. Never rewrite a score or pass labels to the checker.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { parseReport } from '../../src/report.ts'
import { checkBoarding } from '../../src/boarding.ts'

const read = path => JSON.parse(readFileSync(new URL(path,import.meta.url),'utf8'))
const dataset = read('result.json')
const phases = ['transition','control','holdout','verification']
const agency = 'Blekingetrafiken'
const seen = new Set()
let rechecks = 0, manual = 0, inspections = 0

function reverse(report) {
  const flipped = structuredClone(report)
  flipped.rows.reverse()
  for (const item of flipped.quality.cases) {
    item.rows = item.rows.map(index=>report.rows.length-1-index)
  }
  return parseReport(flipped)
}

function oldName(rows,route,id) {
  const names = new Set()
  for (const r of rows) {
    if (r.route !== route || r.before?.agency !== agency) continue
    r.before.calls.forEach((c,i)=>{
      if (r.before.stopIds[i] === id) names.add(c[0])
    })
  }
  assert.equal(names.size,1,'Expected one original spelling for stop '+id)
  return [...names][0]
}

// Sample intermediate and initial stops outside the PDF selection process.
// Check against raw ordered calls independently of trip pairing or reference labels.
function inspect(report,flipped) {
  for (const [index,row] of report.rows.entries()) {
    if (!row.before || index%11 !== 0) continue
    const {agency,calls} = row.before
    const j = calls.length-1
    for (const i of new Set([0,Math.floor(j/2)])) {
      const q = {agency,route:row.route,oldDate:row.oldDate,newDate:row.newDate,
        from:calls[i][0],to:calls[j][0],at:calls[i][2]}
      const d = checkBoarding(report,q)
      assert.equal(d.decision,checkBoarding(flipped,q).decision)
      if (!['warn','quiet'].includes(d.decision)) continue
      function exists(side,at) {
        return report.rows.some(r=>r.route===q.route && r.oldDate===q.oldDate && r.newDate===q.newDate &&
          r[side]?.agency===agency && r[side].calls.some((start,idx)=>
            start[0]===q.from && start[2]===at && start[3] && start[5] &&
            r[side].calls.slice(idx+1).some(end=>end[0]===q.to && end[4] && end[5] && end[1]>=at)))
      }
      assert.ok(exists('before',q.at))
      assert.equal(exists('after',q.at),d.decision==='quiet')
      for (const option of [d.earlier,d.later]) if (option!==null) assert.ok(exists('after',option))
      inspections++
    }
  }
}

for (const sample of ['summer','city','stable','extra','regional']) {
  const report = parseReport(read('../../public/comparisons/'+sample+'.json'))
  const flipped = reverse(report)
  for (const phase of phases) {
    const [oldDate,newDate] = dataset[phase].dates
    for (const c of dataset[phase].cases.filter(c=>c.sample===sample)) {
      assert.ok(!seen.has(c.id))
      seen.add(c.id)
      const [h,m] = c.before.split(':').map(Number)
      const q = {agency,route:c.route,oldDate,newDate,from:c.from,to:c.to,at:h*3600+m*60}
      const original = checkBoarding(report,q,'original-boarding')
      assert.equal(original.decision,c.decision,c.id)
      assert.deepEqual(original,checkBoarding(flipped,q,'original-boarding'),c.id)
      const current = checkBoarding(report,q)
      assert.deepEqual(current,checkBoarding(flipped,q),c.id)
      if (c.route!=='154') assert.deepEqual(current,original,c.id)
      if (c.anchors || c.split) {
        const from = oldName(report.rows,c.route,c.originId)
        const to = oldName(report.rows,c.route,c.destinationId)
        assert.deepEqual(checkBoarding(report,{...q,from,to}),{...original,mapping:null},c.id)
        rechecks++
      }
      // Post-test diagnostic only. The short names must still be unresolved
      // in the confirmation run. See confirmation/README.md for the source checks.
      if (c.route==='154') {
        assert.equal(c.reason,'unknown_stop')
        const names = {Horn:'Hasslö Horn kyrka',Näsvägen:'Hasslö Näsvägen'}
        const result = checkBoarding(report,{...q,from:names[q.from],to:names[q.to]})
        assert.ok(current.mapping)
        assert.deepEqual({...current,mapping:null},result,c.id)
        assert.equal(result.anchors,1)
        assert.equal(result.reason,'absent')
        manual++
      }
    }
  }
  inspect(report,flipped)
}
assert.equal(seen.size,161)
assert.equal(rechecks,147)
assert.equal(manual,10)
assert.ok(inspections>200)
console.log(seen.size,'order checks,',rechecks,'stop-ID rechecks,',inspections,'raw call checks')
console.log(manual,'line 154 absences after manual name selection. Excluded from the frozen score.')
