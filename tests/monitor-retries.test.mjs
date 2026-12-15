import test from 'node:test'
import assert from 'node:assert/strict'
import {retryNotes} from '../src/TransitionClock.ts'

const failure=checked=>({checked,status:'failed',issue:'source'})
const before=failure('2026-12-19T22:59:59Z')
const first=failure('2026-12-19T23:00:00Z')
const last=failure('2026-12-20T03:46:00Z')
const at={checked:'2026-12-20T04:16:00Z',status:'updated',issue:null}
const notes=(events,departure='05:16',lang='en')=>retryNotes(events,{date:'2026-12-20',departure},lang,t=>t)
test('a later record is a completion only, never evidence of a timely retry',()=>{
  const text=notes([at,last,first,before])
  assert.equal(text.length,3)
  assert.match(text[0],/Retry due 2026-12-19T23:30:00.000Z \(before departure\)/)
  assert.match(text[0],/Next recorded completion 2026-12-20T03:46:00Z/)
  assert.match(text[1],/04:16:00.000Z \(at or after departure\)/)
  assert.match(text[1],/completion 2026-12-20T04:16:00Z/)
  assert.match(text[2],/no evidence/)
})
test('same failure has a different deadline for the second trip and no invented completion',()=>{
  assert.match(notes([last],'06:00','sv')[0],/före avgång.*ingen registrerad/)
  assert.match(notes([last])[0],/none recorded/)
  assert.deepEqual(notes([failure(at.checked),before]),[])
  assert.deepEqual(notes([{...first,status:'held',issue:'coverage'}]),[])
})
