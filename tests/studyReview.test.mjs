import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {reviewSource, reviewBrief, cause, reviewQueue, needsReview} from '../src/studyReview.ts'
import {readJournal, emptyJournal, JournalError} from '../src/reviews.ts'

function data(study,run){
  const file=run && study!=='west'?'retest':'result'
  const report=JSON.parse(readFileSync(new URL('../validation/'+study+'/'+file+'.json',import.meta.url)))
  return {report,queue:reviewQueue(['Change','Control'].map(k=>report[study+k]),run)}
}

test('queues preserve every unresolved result and never treat a correct decision as a discrepancy',()=>{
  for(const [study,first,after] of [['north',30,6],['fresh',26,2],['west',45,8]]){
    const original=data(study,false), repeat=data(study,true)
    assert.equal(original.queue.length,first)
    assert.equal(repeat.queue.length,after)
    assert.ok(repeat.queue.every(q=>original.queue.some(o=>o.entry.id===q.entry.id)))
  }
  for(const outcome of ['miss','falseWarning','held','missing','disputed']){
    assert.ok(needsReview({outcome}))
  }
  for(const outcome of ['hit','correctQuiet'])assert.ok(!needsReview({outcome}))
  assert.equal(cause({outcome:'miss'}),'error')
  assert.equal(cause(data('fresh',false).queue[0].entry),'stop')
  assert.deepEqual(data('fresh',true).queue.map(q=>[q.entry.id,cause(q.entry)]),[['P19','minute'],['P25','minute']])
})

test('local history is bound to the reviewed sources, questions and round',async()=>{
  const {report,queue}=data('north',true)
  const src=await reviewSource(report,'north',true,queue)
  const active=emptyJournal(src,src.digest)
  const note={caseId:'N13',outcome:'confirmed',at:'2026-12-13T10:20:30.000Z',evidence:'Example source for the test only.'}
  const raw=JSON.stringify({...active,entries:[note]})
  const restored=readJournal(raw,active,src.quality.cases)
  assert.equal(restored.entries.length,1)
  for(const changed of [
    await reviewSource(report,'north',false,queue),
    await reviewSource({...report,firstSha256:'changed'},'north',true,queue),
    await reviewSource(report,'north',true,queue.slice(1))
  ]){
    assert.throws(()=>readJournal(raw,emptyJournal(changed,changed.digest),changed.quality.cases),e=>e instanceof JournalError&&e.code==='mismatch')
  }
  assert.throws(()=>readJournal(raw.replace('N13','N01'),active,src.quality.cases),JournalError)
  assert.throws(()=>readJournal(JSON.stringify(active),restored,src.quality.cases),JournalError)
  assert.equal(report.northChange.scores.all.decided,18)
})

test('operator briefs cite both timetable pages, competing records, findings and unchanged case membership',async()=>{
  for(const study of ['north','fresh','west']) for(const retest of [false,true]){
    const {report,queue}=data(study,retest)
    const src=await reviewSource(report,study,retest,queue)
    for (const lang of ['sv','en']){
      const text=reviewBrief(queue,emptyJournal(src,src.digest),study,retest,lang)
      assert.ok(text.includes(src.digest))
      assert.ok(!text.includes('undefined'))
      assert.equal(text.match(/#page=/g).length,queue.length*2)
      for (const {entry:c} of queue)assert.ok(text.includes(c.id+' · '))
      if(study==='fresh' && retest)assert.ok(text.includes('22587173010013')&&text.includes('17:37')&&text.includes('17:44'))
    }
  }
})
