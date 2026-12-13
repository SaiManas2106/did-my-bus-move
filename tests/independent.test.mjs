import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {studyTargets} from '../src/studyTargets.ts'
import {cause,reviewQueue,reviewSource,reviewBrief} from '../src/studyReview.ts'

const read=name=>JSON.parse(readFileSync(new URL('../validation/'+name+'.json',import.meta.url),'utf8'))
const dataset=read('independent/result')
const groups=Object.values(dataset).filter(g=>g.cases)
const counts=groups.map(g=>g.scores.all)
const issues=reviewQueue(groups,false)

test('results screen agrees with the locked sample, unanswered changes and independent scoring',()=>{
  const s=studyTargets(counts)
  const {targets,unique,replayed,journeys}=dataset.summary
  assert.deepEqual([s.total,unique,replayed,journeys],[274,274,274,141])
  assert.deepEqual([s.decided,s.correct,s.detected,s.changed,s.retained,s.falseWarnings,s.misses],[167,167,60,90,184,0,0])
  assert.deepEqual(targets,{sample:s.sample,coverage:s.coverage,accuracy:s.accuracy,falseWarnings:s.quiet,replay:true})
  assert.equal(issues.filter(i=>!i.entry.retained).length,30)
  assert.equal(issues.filter(i=>i.entry.retained).length,77)
  assert.deepEqual(Object.fromEntries(Object.entries(Object.groupBy(issues,i=>cause(i.entry))).map(([k,v])=>[k,v.length])),
    {stop:70,minute:1,distant:14,loop:22})
})

test('decision coverage and correctness use separate denominators before rounding',()=>{
  const judge=(labelled,decided,hit,falseWarning=0)=>studyTargets([{labelled,decided,hit,changed:labelled-1,
    correctQuiet:0,retained:1,falseWarning,miss:decided-hit-falseWarning}])
  assert.equal(judge(200,190,190).coverage,true)
  assert.equal(judge(100000,94999,94999).coverage,false)
  assert.equal(judge(100000,100000,98999).accuracy,false)
  assert.equal(judge(200,200,198,1).accuracy,true)
  assert.equal(judge(200,200,198,1).quiet,false)
  assert.equal(judge(199,199,199).sample,false)
  assert.equal(judge(0,0,0).coverage,false)
  assert.equal(judge(200,0,0).accuracy,false)
})

test('the private queue and bilingual brief preserve all 107 gaps, both dates and primary references',async()=>{
  const source=await reviewSource(dataset,'independent',false,issues)
  assert.equal(new Set(source.quality.cases.map(i=>i.id)).size,107)
  for(const lang of ['en','sv']){
    const text=reviewBrief(issues,{digest:source.digest,entries:[]},'independent',false,lang)
    for(const {entry:c,group:g} of issues){
      assert.ok(text.includes('\n'+c.id+' · '))
      for(const i of [0,1]){
        assert.ok(text.includes(g.dates[i]))
        assert.ok(text.includes(g.sources[c.route][i].url+'#page='+c.pages[i]))
      }
    }
    assert.ok(!text.includes('undefined'))
  }
})
