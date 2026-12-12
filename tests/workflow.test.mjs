import test from 'node:test'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { readFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { parseReport, conflictMembers } from '../src/report.ts'
import { variants } from '../src/reviews.ts'

// Run exactly the CLI a reviewer would run, then use the browser's parser on
// the result. The sample archives are part of the checkout, no network needed.
function load(t, date, oldDay, newDay, route, board) {
  const dir = mkdtempSync(join(tmpdir(),'dmbm-report-'))
  t.after(()=>rmSync(dir,{recursive:true,force:true}))
  const filename = join(dir,'report.json')
  const archive = stamp=>'validation/archive/fixtures/blekinge-202612'+stamp+'.zip'
  execFileSync('python',['-X','utf8','-m','engine',archive(date),archive('10'),
    '--pair','2026-12-'+oldDay,'2026-12-'+newDay,'--route',route,
    ...(board ? ['--board',board] : []),'--output',filename])
  return parseReport(JSON.parse(readFileSync(filename,'utf8')))
}

test('a Rosenholm filter retains the competing Silleboda calls in the browser',t=>{
  const report = load(t,'03','12','19','150','Rosenholm')
  const item = report.quality.cases.find(c=>c.kind==='conflict')
  assert.equal(item.rows.length,4)
  assert.equal(item.conflict.index,28)
  assert.equal(conflictMembers(report,item).length,3)
  assert.deepEqual(variants(report,item).map(g=>[g[0].stopIds[28],g.length]).sort(),
    [['740032087',2],['740032108',1]])
})

test('the 600 gap stays one case and disappears when comparing two covered Mondays',t=>{
  const gap = load(t,'03','07','14','600')
  assert.deepEqual(gap.counts,{review:44})
  assert.equal(gap.quality.cases.length,1)
  assert.deepEqual(gap.quality.cases[0].counts,[0,44,44,44])
  const revision = load(t,'10','07','14','600')
  assert.deepEqual(revision.quality.cases,[])
  assert.deepEqual(revision.counts,{earlier:1,unchanged:43})
})
