import { test, expect } from '@playwright/test'
import { changes, notice, planner } from '../src/schedule.ts'

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date('2026-12-12T12:00:00Z'))
  // Keep the user's clipboard intact. Exercise the exact text the browser would receive.
  await page.addInitScript(() => Object.defineProperty(navigator, 'clipboard', {
    value: { writeText: async value => { window.lastCopied = value } }
  }))
})

test('all route links, sources and previews work on a phone', async ({page}) => {
  await page.setViewportSize({width:390,height:844})
  await page.goto('/?lang=en')
  const btn = name => page.getByRole('button', {name, exact:true})
  const modal = page.getByRole('dialog')
  for (const c of changes) {
    await btn('Bus ' + c.route).click()
    await expect(page.getByRole('article')).toHaveCount(1)
    await expect(page.getByRole('article')).toContainText(c.from)
    await expect(page.getByRole('link',{name:'Check trip'})).toHaveAttribute('href',planner)
    await btn('Preview alert · Bus ' + c.route).click()
    await expect(modal).toContainText('Demo only')
    await expect(modal).toContainText(c.time)
    await expect(modal.getByRole('textbox')).toHaveCount(0)
    await page.keyboard.press('Escape')
    await btn('Sources · Bus ' + c.route).click()
    await expect(modal.getByRole('link')).toHaveCount(4)
    expect(await modal.locator('a').evaluateAll(a=>a.map(l=>l.href))).toEqual([notice,planner,c.timetable,c.pdf])
    await btn('Close').click()
    await btn('Share · Bus ' + c.route).click()
    await btn('Copy summary').click()
    const summary = await page.evaluate(() => window.lastCopied)
    expect(summary).toContain(c.time)
    expect(summary).toContain(notice)
    expect(summary).not.toContain('127.0.0.1')
    await btn('Copy local link').click()
    const url = await page.evaluate(() => window.lastCopied)
    expect(url).toBe(page.url())
    await page.goto('/?lang=en')
    await page.goto(url)
    await expect(page.getByRole('article')).toHaveCount(1)
    await expect(page.getByRole('article')).toContainText(c.from)
    await btn('All routes').click()
    await expect(page.getByRole('article')).toHaveCount(3)
  }
})

test('a restored page reconciles its current deep link even without a hashchange event', async ({page}) => {
  await page.goto('/?lang=en')
  await expect(page.getByRole('article')).toHaveCount(3)
  await page.getByRole('button',{name:'Sources · Bus 600'}).click()
  await page.evaluate(() => {
    history.replaceState(null, '', '/?lang=en&date=2026-12-20#150-kallinge')
    window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}))
  })
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.getByRole('article')).toHaveCount(1)
  await expect(page.getByRole('article')).toContainText('Travel date · Sun 20 Dec 2026')
  await expect(page.getByRole('article')).toContainText('Kallinge torg')
})

test('an unknown link is never treated as proof the service is unchanged', async ({page}) => {
  await page.goto('/?lang=en#absent')
  await expect(page.getByText('No verified change in this pilot')).toBeVisible()
  await page.getByRole('button',{name:'Reset filters'}).click()
  await expect(page.getByRole('article')).toHaveCount(3)
})

test('the announcement and trip dates roll over independently in Stockholm', async ({page}) => {
  await page.clock.setFixedTime(new Date('2026-12-13T23:01:00Z'))
  await page.goto('/?lang=en')
  await expect(page.getByText(/timetable changed on/)).toBeVisible()
  await expect(page.getByText('Changed on Mon 14 Dec')).toBeVisible()
  await expect(page.getByText('From Sat 19 Dec')).toHaveCount(2)
  await page.clock.setFixedTime(new Date('2026-12-18T23:01:00Z'))
  await page.reload()
  await expect(page.getByText('Added on Sat 19 Dec')).toBeVisible()
  await expect(page.getByText('Changed on Sat 19 Dec')).toBeVisible()
})

test('both languages fit at phone, tablet and desktop widths', async ({page}) => {
  await page.goto('/?lang=en')
  for (const lang of ['English','Svenska']) {
    await page.getByRole('button',{name:lang}).click()
    await expect(page.locator('html')).toHaveAttribute('lang',lang === 'English' ? 'en' : 'sv')
    for (const width of [320,360,366,390,430,650,676,768,876,946,1024,1280,1440]) {
      await page.setViewportSize({width,height:844})
      await page.evaluate(() => document.fonts.ready)
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      const destination = page.getByText('Kungsplan Karlskrona centrum',{exact:false}).first()
      await expect(destination).toBeVisible()
      expect(await page.locator('.stops > div').evaluateAll(nodes =>
        nodes.every(el => el.scrollWidth <= el.clientWidth && el.offsetHeight <= 54)
      ), 'readable stop names at ' + width).toBe(true)
      const image = page.locator('.scene')
      expect(await image.evaluate(el=>el.naturalWidth)).toBeGreaterThan(0)
      if (process.env.PILOT_PREVIEWS && ((width === 390 && lang === 'Svenska') || (width === 1280 && lang === 'English'))) {
        await page.screenshot({path:'examples/' + lang + '.png',fullPage:true})
      }
      if (width <= 675) {
        const p = await page.locator('.intro p').boundingBox()
        expect(p.y + p.height).toBeLessThanOrEqual((await image.boundingBox()).y + 3)
      }
    }
  }
})
