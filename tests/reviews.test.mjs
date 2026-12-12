import test from 'node:test'
import assert from 'node:assert/strict'
import { cleanEvidence, clock, emptyJournal, freshness, journalKey, maxJournalBytes, persist,
  readJournal, reportDigest, restore, serialize, status } from '../src/reviews.ts'
import { reviewText } from '../src/reviewText.ts'

const trip = {id:'t1',from:'C',to:'D',time:86100,arrival:86403,calls:[['C',86100,86100,true,true,true]]}
const dates = ['2026-12-11','2026-12-18']
const report = {
  hashes:['1'.repeat(64),'2'.repeat(64)], pairs:[dates], rows:[{before:null,after:trip}],
  quality:{versions:['2026-12-01','2026-12-10'],coverage:[[null,null],['2026-12-10','2026-12-31']],
    cases:[{id:'c1',kind:'coverage',rows:[0],agency:'A',route:'B',counts:[0,1,1,1],oldDate:dates[0],newDate:dates[1]}]},
}
const blank = emptyJournal(report,'0'.repeat(64))
const confirm = {caseId:'c1',outcome:'confirmed',evidence:'A differs from B.',at:'2026-12-12T10:00:00.000Z'}
const reopen = {...confirm,outcome:'reopened',at:'2026-12-12T10:05:00.000Z'}
const done = {...blank,entries:[confirm]}
const parse = (data,active=blank)=>readJournal(JSON.stringify(data),active,report.quality.cases)

test('fingerprint binds decisions to input bytes, comparison dates and stop-level details',async()=>{
  const digest = await reportDigest(report)
  assert.match(digest,/^[0-9a-f]{64}$/)
  assert.equal(await reportDigest(structuredClone(report)),digest)
  for(const mutate of [r=>r.hashes.reverse(),r=>r.pairs[0].reverse(),r=>r.rows[0].after.calls[0][1]++,
    r=>r.quality.cases[0].counts[0]++,r=>r.board='example']){
    const changed = structuredClone(report)
    mutate(changed)
    assert.notEqual(await reportDigest(changed),digest)
  }
})

test('backups stay append only, bind to the report and cannot silently close or erase a case',()=>{
  const extended = {...blank,entries:[confirm,reopen,{...confirm,outcome:'dismissed'}]}
  assert.deepEqual(parse(extended,done),extended)
  assert.equal(status(reopen),'open')
  assert.equal(status(confirm),'confirmed')
  for (const data of [{...done,digest:'x'},{...done,hashes:[...report.hashes].reverse()}])
    assert.throws(()=>parse(data),{code:'mismatch'})
  for (const data of [blank,{...done,entries:[{...confirm,evidence:'Altered evidence'}]}])
    assert.throws(()=>parse(data,done),{code:'conflict'})
  for(const entries of [[reopen],[confirm,confirm],[confirm,reopen,reopen],...[{caseId:'missing'},
    {outcome:'approved'},{at:'broken'},{evidence:'tiny'}, {evidence:'a'.repeat(1201)}].map(v=>[{...confirm,...v}])])
    assert.throws(()=>parse({...blank,entries}),{code:'invalid'})
  assert.throws(()=>readJournal('{',blank,report.quality.cases),{code:'invalid'})
})

test('evidence length and journal size are bounded in characters and UTF-8 bytes respectively',()=>{
  assert.equal(cleanEvidence('  test data  '),'test data')
  assert.throws(()=>cleanEvidence('stop\u0000name'),{code:'invalid'})
  const oversize = 'ö'.repeat(maxJournalBytes/2+1)
  assert.throws(()=>serialize({...blank,entries:[oversize]}),{code:'limit'})
  assert.throws(()=>readJournal(oversize,blank,[]),{code:'limit'})
})

test('file age handles unknown, old, reversed, expired, historical and future versions',()=>{
  const age = (versions,today='2026-12-12')=>freshness({...report,quality:{...report.quality,versions}},today)
  assert.equal(age(['2026-12-01','2026-12-05']),'dated')
  assert.equal(age(['2026-12-01','2026-12-04']),'old')
  assert.equal(age(['2026-12-11','2026-12-05']),'chronology')
  assert.equal(age(['2026-12-11','2026-12-13']),'chronology')
  for (const value of ['2026-11-31','vendor.alpha',null]) assert.equal(age([value,'2026-12-10']),'unknown')
  assert.equal(age([null,null],'2026-12-19'),'past')
  assert.equal(age([null,null],'2027-01-01'),'expired')
})

test('text handoff includes source hashes, service days, previous notes and extended-hour times',()=>{
  assert.equal(clock(undefined),'—')
  assert.equal(clock(86403),'24:00:03')
  const history = {...done,entries:[{...confirm,evidence:'First line\nFake case'},reopen]}
  const text = reviewText(report,history,'en','2026-12-12')
  for(const term of [...report.hashes,...dates,'First line Fake case',reopen.at,'24:00:03','Review only','0 / 1','t1'])
    assert.ok(text.includes(term),term)
  assert.ok(reviewText(report,history,'sv','2026-12-12').includes('Kvalitetsgranskning'))
})

test('stale tabs, damaged storage, quota failure and scoped erasure protect other work',t=>{
  const data = new Map([['unrelated','untouched']])
  const store = {getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)}
  const original = Object.getOwnPropertyDescriptor(globalThis,'localStorage')
  Object.defineProperty(globalThis,'localStorage',{configurable:true,value:store})
  t.after(()=>{if(original) Object.defineProperty(globalThis,'localStorage',original)
    else delete globalThis.localStorage})
  const get = ()=>restore(report,blank.digest)
  const first = get()
  persist(first,done)
  assert.deepEqual(get().journal,done)
  assert.throws(()=>persist(first,blank,true),{code:'conflict'})
  data.set(journalKey(blank.digest),'{')
  assert.equal(get().storage,'corrupt')
  assert.throws(()=>persist(get(),done),{code:'invalid'})
  persist(get(),blank,true)
  assert.deepEqual([...data.keys()],['unrelated'])
  store.setItem=()=>{throw new Error('Quota')}
  const pending = persist(get(),done)
  assert.equal(pending.storage,'memory')
  assert.deepEqual(pending.journal,done)
  assert.deepEqual(get().journal,blank)
})
