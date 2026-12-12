// Read exactly what the local dashboard receives. All stops and feeds are synthetic.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {parseMonitor, monitorReport, selectedCheck} from '../../src/monitor.ts'
import {recheck} from '../../src/savedJourneys.ts'
import {preview} from '../../src/notice.ts'

const timeline=JSON.parse(readFileSync(process.argv[2],'utf8'))
const reports=new Map()
const results={observations:0,blocked:0,changed:0,unchanged:0}
for (const {now,status,report,expected} of timeline) {
  const data=parseMonitor(status,'local')
  const latest=data.events[0]
  if (report) reports.set(latest.id,monitorReport(report,latest,data.routes))
  const entry=selectedCheck(data,'')
  const context={mode:'local',data,entry,report:reports.get(entry.id)}
  const weekday=(new Date(latest.start+'T00:00:00Z').getUTCDay()+1)%7
  const trip={agency:'Blekingetrafiken',from:'Test North',to:'Test South',
    originId:'91001',destinationId:'91002',route:'600',weekday,at:6*3600+(expected.old??30)*60}
  const when=Date.parse(now)
  const finding=recheck(trip,context,when)
  const notice=preview(null,trip,'local',finding,when)
  results.observations++
  if (expected.blocked) {
    assert.equal(finding.decision,'held',now)
    assert.equal(notice.draft,null,now)
    results.blocked++
  } else if (report) {
    const changed=expected.old!==expected.new
    assert.equal(finding.decision,changed?'warn':'quiet',now)
    assert.equal(!!notice.draft,changed,now)
    if (changed) {
      assert.deepEqual(notice.draft.options.map(o=>o.clock),['06:'+expected.new],now)
      results.changed++
    } else results.unchanged++
  }
  // The control journey stays exactly the same in every file.
  const control={...trip,route:'1',at:6*3600}
  const stable=recheck(control,context,when)
  assert.notEqual(stable.decision,'warn',now)
  assert.equal(preview(null,control,'local',stable,when).draft,null,now)
  if (expected.blocked) assert.equal(stable.decision,'held',now)
  else if (report) assert.equal(stable.decision,'quiet',now)
}
assert.ok(results.changed && results.unchanged && results.blocked)
process.stdout.write(JSON.stringify(results))
