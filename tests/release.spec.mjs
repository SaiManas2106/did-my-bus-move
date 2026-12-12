import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date('2026-12-12T10:00:00Z'))
})

test('filters show only observed travel days and preserve dates in share links', async ({page}) => {
  await page.addInitScript(() => Object.defineProperty(navigator, 'clipboard', {
    value: { writeText: async value => { window.copiedText = value } }
  }))
  await page.goto('/?lang=en')
  const date = page.getByRole('radiogroup',{name:'Travel date'})
  const chooseDay = d => date.locator('input[value="2026-12-'+d+'"]').check()
  for (let d=14; d<=20; d++) {
    await chooseDay(d)
    await expect(page.getByRole('article')).toHaveCount(d <= 18 ? 1 : 2)
    if (d <= 18) {
      await expect(page.getByRole('heading', {name:'Bus 600'})).toBeVisible()
    } else {
      await expect(page.getByRole('heading', {name:'Bus 150'})).toBeVisible()
      await expect(page.getByRole('heading', {name:'Bus 1',exact:true})).toBeVisible()
    }
  }
  await page.getByRole('button',{name:'Bus 600'}).click()
  await expect(page.getByRole('article')).toHaveCount(0)
  await expect(page.getByText('No verified change in this pilot')).toBeVisible()
  await chooseDay(14)
  await page.getByRole('button',{name:'Share · Bus 600'}).click()
  await page.getByRole('button',{name:'Copy local link'}).click()
  const link = await page.evaluate(() => window.copiedText)
  expect(link).toBe(page.url())
  await page.goto('/?lang=en')
  await page.goto(link)
  await expect(date.getByRole('radio',{checked:true})).toHaveValue('2026-12-14')
  await expect(page.getByRole('article')).toContainText('05:28')
})

test('Sunday travel keeps its own date and the Saturday change on the card, preview and clipboard', async ({page}) => {
  await page.setViewportSize({width:320,height:680})
  await page.addInitScript(() => Object.defineProperty(navigator, 'clipboard', {
    value: { writeText: async value => { window.copiedText = value } }
  }))
  for (const [lang, first, selected, preview, share, copy] of [
    ['en', /From Sat 19 Dec 2026/, /Travel date · Sun 20 Dec 2026/, 'Preview alert', 'Share', 'Copy summary'],
    ['sv', /Från lör 19 dec 2026/, /Resdatum · sön 20 dec 2026/, 'Förhandsvisa notis', 'Dela', 'Kopiera text'],
  ]) {
    await page.goto('/?lang=' + lang + '&date=2026-12-20#150-kallinge')
    const card = page.getByRole('article')
    await expect(card).toContainText(first)
    await expect(card).toContainText(selected)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
    for (const action of [preview, share]) {
      await card.getByRole('button', {name:action}).click()
      const dialog = page.getByRole('dialog')
      await expect(dialog).toContainText(first)
      await expect(dialog).toContainText(selected)
      if (action === share) {
        await dialog.getByRole('button', {name:copy}).click()
        const text = await page.evaluate(() => window.copiedText)
        expect(text).toMatch(first)
        expect(text).toMatch(selected)
      }
      await page.keyboard.press('Escape')
    }
  }
})

test('out-of-range and conflicting dates never fall back to ordinary weekdays', async ({page}) => {
  for (const date of ['2026-12-24','2026-12-14&date=2026-12-16','bad']) {
    await page.goto('/?lang=en&date=' + date + '#600-ronneby')
    await expect(page.getByText('No verified change in this pilot')).toBeVisible()
    await expect(page.getByRole('article')).toHaveCount(0)
    await expect(page.getByRole('link',{name:'Open trip planner'})).toBeVisible()
    await page.getByRole('button',{name:'Reset filters'}).click()
    await expect(page.getByRole('article')).toHaveCount(3)
  }
})

test('Back and Forward restore date, route and language and dismiss stale dialogs',async ({page})=>{
  await page.goto('/?lang=en')
  await page.getByRole('button',{name:'Bus 150',exact:true}).click()
  await page.getByRole('radio',{name:'Sat 19 Dec 2026'}).check()
  await page.getByRole('button',{name:'Svenska'}).click()
  await page.getByRole('button',{name:'Källor · Buss 150'}).click()
  await page.goBack()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.locator('html')).toHaveAttribute('lang','en')
  await expect(page.getByRole('radiogroup',{name:'Travel date'}).getByRole('radio',{checked:true})).toHaveValue('')
  await expect(page.getByRole('article')).toHaveCount(1)
  await page.goForward()
  await expect(page.locator('html')).toHaveAttribute('lang','sv')
  await expect(page.getByRole('radiogroup',{name:'Resdatum'}).getByRole('radio',{checked:true})).toHaveValue('2026-12-19')
  await expect(page.getByRole('article')).toContainText('Kallinge torg')
})

test('past release is labelled in the page and in manual clipboard fallback', async ({page})=>{
  await page.clock.setFixedTime(new Date('2026-12-20T23:00:00Z'))
  await page.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:undefined}))
  await page.goto('/?lang=en#150-kallinge')
  await expect(page.getByRole('note')).toContainText('Archived timetable')
  await page.getByRole('button',{name:'Share · Bus 150'}).click()
  await page.getByRole('button',{name:'Copy summary'}).click()
  await expect(page.getByRole('textbox')).toHaveValue(/Archived timetable.*2026/s)
  await page.getByRole('button',{name:'Copy local link'}).click()
  await expect(page.getByRole('textbox')).toHaveValue(page.url())
})

test('keyboard navigation reaches departures and returns focus after dialogs', async ({page})=>{
  await page.goto('/?lang=en')
  // React replaces the initial no-script fallback after the page load event.
  // Wait for that first render without changing focus before the real Tab key.
  const skip = page.getByRole('button',{name:'Skip to departures'})
  await expect(skip).toBeAttached()
  await page.keyboard.press('Tab')
  await expect(skip).toBeFocused()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button',{name:'All routes'})).toBeFocused()
  for (const name of ['Sources · Bus 150', 'Preview alert · Bus 1', 'Share · Bus 600', 'About the pilot']) {
    const opener = page.getByRole('button',{name,exact:true})
    await opener.focus()
    await page.keyboard.press('Enter')
    await expect(page.getByRole('button',{name:'Close'})).toBeFocused()
    await page.keyboard.press(name.includes('Share') ? 'Escape' : 'Enter')
    await expect(opener).toBeFocused()
  }
})

test('production preview serves local assets under the configured policy',async ({page})=>{
  const external = []
  const failures = []
  page.on('request',req=>{ if (new URL(req.url()).hostname !== '127.0.0.1') external.push(req.url()) })
  page.on('pageerror',error => failures.push(error.message))
  page.on('requestfailed',req=>failures.push(req.url()))
  const response = await page.goto('/?lang=en')
  expect(response.headers()['content-security-policy']).toContain("frame-ancestors 'none'")
  expect(response.headers()['referrer-policy']).toBe('no-referrer')
  await expect(page.getByRole('article')).toHaveCount(3)
  await page.evaluate(()=>document.fonts.ready)
  await page.getByRole('button',{name:'Sources · Bus 150'}).click()
  for (const link of await page.locator('a[target="_blank"]').all()) {
    await expect(link).toHaveAttribute('rel','noopener noreferrer')
    await expect(link).toHaveAttribute('href',/^https:\/\//)
  }
  expect(external).toEqual([])
  expect(failures).toEqual([])
})

test('direct operator link remains usable when JavaScript is unavailable',async ({browser,baseURL})=>{
  const context = await browser.newContext({javaScriptEnabled:false,baseURL})
  try {
    const page = await context.newPage()
    await page.goto('/')
    await expect(page.getByRole('link',{name:/Blekingetrafiken/})).toHaveAttribute('href','https://www.blekingetrafiken.se/reseinformation/sok-resa/')
  } finally { await context.close() }
})

for (const lang of ['en','sv']) {
  test('automated accessibility scan of cards and all dialog types in ' + lang, async ({page})=>{
    test.setTimeout(90_000)
    await page.setViewportSize({width:lang === 'sv' ? 390 : 1280, height:844})
    await page.goto('/?lang='+lang)
    await expect(page.getByRole('article')).toHaveCount(3)
    const buttons = lang === 'sv'
      ? ['Om piloten','Källor · Buss 600','Dela · Buss 150','Förhandsvisa notis · Buss 1']
      : ['About the pilot','Sources · Bus 600','Share · Bus 150','Preview alert · Bus 1']
    for (const name of ['', ...buttons]) {
      if (name) await page.getByRole('button',{name,exact:true}).click()
      const result = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
      expect(result.violations.map(v=>[v.id,v.nodes.map(n=>n.target)]),name || 'overview').toEqual([])
      if (name) await page.keyboard.press('Escape')
    }
  })
}
