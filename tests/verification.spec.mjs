import {test,expect} from '@playwright/test'
import {execFileSync} from 'node:child_process'
import {readFile} from 'node:fs/promises'
import {weekFixture} from './transitionFixture.mjs'

async function localMonitor(page,snapshot){
  await page.route('**/?view=monitor*',async route=>{
    const response=await route.fetch()
    const html=(await response.text()).replace('</head>','<meta name="local-monitor" content="enabled"/></head>')
    await route.fulfill({response,body:html})
  })
  await page.route('**/monitor/current.json',route=>route.fulfill({json:snapshot()}))
}

test('stored-file agreement, timely evidence and a rejected cross-check stay distinct',async({page})=>{
  test.setTimeout(80000)
  const data=weekFixture()
  await page.clock.setFixedTime(new Date('2026-12-14T04:28:01Z'))
  await localMonitor(page,()=>data)
  const local='/?view=monitor&mode=local&lang=en#transition'
  const panel=page.locator('#transition')
  const rows=panel.locator('.week-row')
  for(const lang of ['en','sv']){
    const en=lang==='en'
    await page.setViewportSize({width:en?1280:320,height:900})
    await page.goto(local.replace('lang=en','lang='+lang))
    await expect(panel.locator('.week-verify')).toContainText(en?'Second timetable check':'Andra kontrollen',{timeout:15000})
    await expect(panel.locator('.verify-file')).toHaveText('9 / 9')
    await expect(panel.locator('.verify-timely')).toHaveText('1 / 9')
    await rows.first().locator('summary').focus()
    await page.keyboard.press('Enter')
    const proof=rows.first().locator('.verify-day')
    await expect(proof).toBeVisible()
    await expect(proof).toHaveAttribute('data-verification','verified')
    await expect(proof).toContainText(en?'Before departure 1':'Före avgång 1')
    await expect(proof).toContainText(en?'At or after departure 1':'Vid eller efter avgång 1')
    await expect(rows.nth(1).locator('.verify-day')).toHaveAttribute('data-verification','pending')
    await rows.nth(6).locator('summary').click()
    await expect(rows.nth(6).locator('.verify-day')).toContainText(en?'Exact records 3':'Exakta poster 3')
    await page.evaluate(()=>document.fonts.ready)
    expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true)
    const file=page.waitForEvent('download')
    await panel.locator('a[download]').click()
    const summary=await readFile(await (await file).path(),'utf8')
    expect(summary).toContain(en?'Cross-checks in retained history':'Dubbelkontroller i sparad historik')
    expect(summary).toContain(data.pilotVerification.baseline.sha256)
    expect(summary).not.toContain('undefined')
    await page.clock.setFixedTime(new Date('2026-12-15T04:28:00Z'))
    await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')))
    await expect(rows.nth(1).locator('.verify-day')).toHaveAttribute('data-verification','missed')
    await page.clock.setFixedTime(new Date('2026-12-14T04:28:01Z'))
  }
  data.events[1].pilotVerification.captureSha256='f'.repeat(64)
  await page.goto(local)
  await expect(panel.locator('.verify-error')).toContainText('could not be verified')
  await expect(panel.locator('.week-verify,.verify-day')).toHaveCount(0)
  await expect(panel.locator('.week-head b').last()).toHaveText('1 / 9')
  await expect(page.locator('#publication > summary')).toBeVisible()
  const file=page.waitForEvent('download')
  await panel.locator('a[download]').click()
  expect(await readFile(await (await file).path(),'utf8')).not.toContain('Cross-checks in retained history')
  delete data.pilotVerification
  await page.reload()
  await expect(rows).toHaveCount(9)
  await expect(panel.locator('.week-verify,.verify-day,.verify-error')).toHaveCount(0)
})

test('failed checks close only elapsed departures in the live view and retained text export',async({page})=>{
  test.setTimeout(80000)
  const script=`
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from monitor.demo import archived
from monitor.lag import publication_lag
from monitor.run import check
from monitor.source import SourceError
from monitor.store import Store
with TemporaryDirectory() as folder:
    store=Store(Path(folder))
    check(store,fetch=archived("20261210"),advertised=lambda:"2026-12-12",
          now=datetime.fromisoformat("2026-12-13T20:00:00Z"),capture_week=True)
    samples=[]
    for stamp in ("2026-12-14T10:50:00Z","2026-12-19T04:30:00Z"):
        with patch("monitor.source.fetch_latest",side_effect=SourceError()):
            check(store,advertised=lambda:None,now=datetime.fromisoformat(stamp),capture_week=True)
        data=store.status(include_week=True)
        samples.append({**data,"publicationLag":publication_lag(data)})
    print(json.dumps(samples))
`
  const snapshots=JSON.parse(execFileSync('python',['-X','utf8','-c',script],{encoding:'utf8'}))
  let data
  await localMonitor(page,()=>data)
  const panel=page.locator('#transition')
  const proof=panel.locator('.week-row .verify-day')
  for(const [sample,index] of [[snapshots[0],0],[snapshots[1],7]]){
    data=sample
    await page.clock.setFixedTime(new Date(data.events[0].checked))
    for(const lang of ['en','sv']){
      const missed=lang==='en'?'No check before departure':'Ingen kontroll före avgång'
      const unavailable=lang==='en'?'No usable file for this date':'Ingen användbar fil för datumet'
      await page.goto('/?view=monitor&mode=local&lang='+lang+'#transition')
      await expect(panel.locator('.verify-file')).toHaveText('9 / 9')
      await expect(panel.locator('.verify-timely')).toHaveText('0 / 9')
      await expect(proof.nth(index)).toHaveAttribute('data-verification','missed')
      await expect(proof.nth(index)).toContainText(missed)
      await expect(proof.nth(index)).toContainText(unavailable)
      const file=page.waitForEvent('download')
      await panel.locator('a[download]').click()
      const summary=await readFile(await (await file).path(),'utf8')
      expect(summary).toContain('2026-12-14 · 600 · 05:28 → 05:59 · '+missed)
      if(index===0){
        await expect(panel.locator('[data-verification=pending]')).toHaveCount(8)
      }else{
        // Saturday at 05:30 in Stockholm. Line 150 can still be checked.
        await expect(proof.nth(5)).toHaveAttribute('data-verification','unavailable')
        await expect(panel.locator('[data-verification=pending]')).toHaveCount(2)
        expect(summary).toContain('2026-12-19 · 1 · 05:16 → 05:48 · '+missed)
        expect(summary).toContain('2026-12-19 · 150 · 06:00 → 06:43 · '+unavailable)
        const retry=lang==='en'?'Retry due':'Planerat nytt försök'
        const rows=panel.locator('.week-row')
        await expect(rows.nth(5).locator('.retry-note').first()).toContainText(retry)
        await expect(rows.nth(5).locator('.retry-note').first()).toContainText('06:00:00')
        await expect(rows.nth(7).locator('.retry-note')).toHaveCount(0)
        expect(summary).toContain(retry)
      }
    }
  }
})
