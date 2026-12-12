import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

test('keyboard, screen reader controls and narrow screens work in both languages', async ({page}) => {
  test.setTimeout(100000)
  for (const [lang, width] of [['en',1360],['sv',390]]) {
    await page.setViewportSize({width,height:900})
    await page.goto('/?view=accuracy&lang='+lang)
    await expect(page.getByRole('article')).toBeVisible()
    await page.evaluate(()=>document.fonts.ready)
    if (process.env.PILOT_PREVIEWS) {
      await page.screenshot({path:'examples/Boarding-accuracy-'+lang+'.png',fullPage:true})
    }
    await page.locator('.skip').focus()
    await page.keyboard.press('Enter')
    await expect(page.getByRole('main')).toBeFocused()
    const method = page.locator('.acc-explain summary')
    await method.focus()
    await page.keyboard.press('Enter')
    await expect(page.locator('.acc-explain p').first()).toBeVisible()
    await page.getByRole('searchbox').fill('T31')
    await page.locator('.acc-record summary').focus()
    await page.keyboard.press('Enter')
    await expect(page.locator('.acc-record dl')).toBeVisible()
    const audit = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    for (const w of [320,360,390,675,676,740,768,820,855,990,1280]) {
      await page.setViewportSize({width:w,height:820})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(w)
    }
    await page.goto('/?lang='+lang)
    await page.evaluate(()=>document.fonts.ready)
    for (const w of [320,360,390,510,676,740,741,881,946,1191,1280]) {
      await page.setViewportSize({width:w,height:820})
      const positions=await page.locator('header .compare-link').evaluateAll(nodes=>nodes.map(n=>n.getBoundingClientRect().top))
      expect(Math.max(...positions)-Math.min(...positions),'navigation fits one row at '+w).toBeLessThan(4)
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(w)
    }
  }
})

test('a failed report download does not display a partial or empty score', async ({page}) => {
  await page.route(/\/assets\/result-[^/]+\.js$/,r=>r.abort())
  await page.goto('/?view=accuracy&lang=en')
  await expect(page.getByRole('alert')).toContainText('could not be loaded')
  await expect(page.locator('.acc-total')).toHaveCount(0)
  await page.getByRole('button',{name:'Svenska'}).click()
  await expect(page.getByRole('alert')).toContainText('kunde inte laddas')
})
