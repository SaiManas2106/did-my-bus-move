import test from 'node:test'
import assert from 'node:assert/strict'
import { cardUrl, changes, pilotDays, publicOrigin, readSelection, verifiedOn } from '../src/schedule.ts'
import { shareText } from '../src/messages.ts'

test('language and date links survive a round trip, without secrets or arbitrary paths', () => {
  for (const lang of ['sv', 'en']) {
    for (const c of changes) {
      for (const day of pilotDays.filter(day => verifiedOn(c,day))) {
        const input = 'https://name:password@demo.example/private?invite=abc#other'
        const link = cardUrl(input,lang,c.id,day)
        assert.equal(link, 'https://demo.example/?lang=' + lang + '&date=' + day + '#' + c.id)
        assert.deepEqual(readSelection(link, 'de'), {lang, day, id:c.id})
      }
    }
  }
})

test('unknowns and duplicated dates are kept out of the verified set', () => {
  for (const param of ['2026-12-24','2026-12-18&date=2026-12-14','invalid','']) {
    const { day, lang } = readSelection('https://demo.example/?date=' + param, 'sv-SE')
    assert.equal(lang,'sv')
    assert.equal(day,'unknown')
    assert.equal(changes.some(c => verifiedOn(c,day)),false)
  }
  assert.equal(cardUrl('https://example.com', 'en', 'bad-id', 'not-a-date'), 'https://example.com/?lang=en&date=unknown#unknown')
})

test('public sharing requires an explicit bare HTTPS origin', () => {
  for (const candidate of [undefined, 'http://example.org','https://localhost','https://127.0.0.1','https://x.example/code','https://x.example/?x=42','https://user@x.example','invalid']) {
    assert.equal(publicOrigin(candidate),'')
  }
  assert.equal(publicOrigin('https://pilot.example/'),'https://pilot.example')
})

test('the copied summary explains where and when each trip was checked, including after expiry', () => {
  for (const c of changes) {
    for (const lang of ['en','sv']) {
      const current = shareText(c,lang,'2026-12-12')
      const archived = shareText(c,lang,'2026-12-21')
      assert.ok(current.includes(c.alightingStop?.plannerName ?? c.to))
      assert.ok(current.includes('14–20') && current.includes('2026'))
      assert.match(archived,/Archived timetable|Arkiverad tidtabell/)
      assert.match(archived,/past week|tidigare vecka/)
      assert.match(archived,/Unofficial pilot|Inofficiell pilot/)
      assert.doesNotMatch(archived,/localhost|127\.0\.0\.1/)
    }
  }
})
