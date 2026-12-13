import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'
import {weekFixture} from './transitionFixture.mjs'

test('pilot week shows dated checks in both languages and keeps them separate from the archive replay',async({page})=>{
  test.setTimeout(90000)
  const data=weekFixture()
  await page.clock.setFixedTime(new Date('2026-12-14T04:28:01Z'))
  await page.route('**/?view=monitor*',async route=>{
    const response=await route.fetch()
    const html=(await response.text()).replace('</head>','<meta name="local-monitor" content="enabled"/></head>')
    await route.fulfill({response,body:html})
  })
  await page.route('**/monitor/current.json',route=>route.fulfill({json:data}))
  const local='/?view=monitor&mode=local&lang=en#transition'
  const panel=page.locator('#transition')
  const rows=panel.locator('.week-row')
  for(const lang of ['en','sv']){
    const en=lang==='en'
    await page.setViewportSize({width:en?1280:390,height:900})
    await page.goto(local.replace('lang=en','lang='+lang))
    await expect(panel.locator(':scope > summary')).toBeInViewport()
    await expect(panel.locator(':scope > summary')).toContainText('9 / 9')
    await expect(panel.locator('.week-head b').last()).toHaveText('1 / 9')
    await expect(panel.locator('.week-clock')).toContainText(en?'Next window in Stockholm':'Nästa kontrollperiod i svensk tid')
    await expect(panel.locator('.week-clock')).toContainText(en?'No next check reported':'Ingen nästa kontroll angiven')
    await expect(rows).toHaveCount(9)
    await expect(rows.first()).toContainText(en?'Before departure':'Före avgång')
    await expect(rows.last()).toContainText(en?'No check on this date yet':'Ingen kontroll på resdagen än')
    await rows.first().locator('summary').click()
    const readings=rows.first().locator('.day-reading')
    await expect(readings).toHaveCount(2)
    await expect(readings.first()).toContainText('00:00:00')
    await expect(readings.last()).toContainText('05:28:00')
    await expect(readings.last()).toContainText(en?'At or after departure':'Vid eller efter avgång')
    await expect(rows.first().locator('.day-evidence')).toContainText(en?'Checks around departure':'Kontroller kring avgång')
    const summary=rows.nth(6).locator('summary')
    await summary.focus()
    await page.keyboard.press('Enter')
    await expect(rows.nth(6).locator('li')).toHaveCount(3)
    await expect(rows.nth(6)).toContainText('06:43:00')
    await expect(rows.nth(6)).toContainText('Kallinge torg (740000104)')
    await page.evaluate(()=>document.fonts.ready)
    const scan=await new AxeBuilder({page}).include('#transition')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    for(const width of [320,360,390,530,531,675,676,820,821,1280]){
      await page.setViewportSize({width,height:900})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true)
    }
    const pending=page.waitForEvent('download')
    await panel.getByRole('button').click()
    const file=await pending
    expect(file.suggestedFilename()).toBe('pilot-week.json')
    expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(data.pilotWeek)
    const summaryDownload=page.waitForEvent('download')
    await panel.getByRole('link',{name:/Download summary|Hämta sammanfattning/}).click()
    const notes=await summaryDownload
    expect(notes.suggestedFilename()).toBe('pilot-assessment-'+lang+'.txt')
    const text=await readFile(await notes.path(),'utf8')
    expect(text).toContain(en?'Matched before departure 1':'Träff före avgång 1')
    expect(text).toContain('Kallinge torg 06:00 → Bergåsa station 06:43')
    expect(text).toContain(en?'First match':'Första träff')
    expect(text).toContain('05:28:00')
    expect(text).toContain(en?'Awaiting checks 8':'Inväntar kontroll 8')
    expect(text).toContain(en?'Editions agree':'Versionerna stämmer överens')
    expect(text).toContain(en?'Advertised 2026-12-10':'Aviserad 2026-12-10')
    expect(text).not.toContain('undefined')
    // Advance the clock without a new observation, as after a sleeping laptop.
    for (const [at,description] of [
      ['2026-12-14T23:00:00Z',en?'Window open':'Perioden pågår'],
      ['2026-12-15T04:28:00Z',en?'No check before departure':'Ingen kontroll före avgång'],
    ]){
      await page.clock.setFixedTime(new Date(at))
      await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')))
      await expect(rows.nth(1).locator('summary')).toContainText(description)
    }
    await page.clock.setFixedTime(new Date('2026-12-14T04:28:01Z'))
  }
  data.pilotAssessment.rows[0].verdict='late'
  await page.goto(local)
  await expect(panel.getByRole('status')).toContainText('does not match')
  await expect(panel.getByRole('link')).toHaveCount(0)
  await expect(panel.getByRole('button')).toBeVisible()
  data.pilotWeek.rows[0].onOrAfter.current++
  await page.reload()
  await expect(panel).toContainText('could not be verified')
  await expect(panel.getByRole('button')).toHaveCount(0)
  await expect(page.locator('#publication > summary')).toBeVisible()
  await page.goto('/?view=monitor&mode=demo&lang=en#transition')
  await expect(page.locator('.mon-state')).toBeVisible()
  await expect(panel).toHaveCount(0)
})
