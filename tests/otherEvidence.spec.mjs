import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const crossings = [
  ['S13','07:04','07:27','07:37','100032000013000001','100031000506000001'],
  ['S14','09:04','09:27','09:37','100032000031000001','100031000514000001'],
  ['S15','12:04','12:27','12:37','100032000057000001','100031000526000001'],
  ['S16','15:04','15:27','15:37','100032000081000001','100031000538000001'],
  ['S17','17:03','17:26','17:37','100032000095000001','100031000092000002'],
  ['S18','20:04','20:26','20:37','100032000107000001','100031000114000001'],
]

for (const lang of ['en','sv']) {
  test('the seven additional holds show only their own evidence on a narrow phone in '+lang,async({page})=>{
    const open=id=>page.goto('/?view=accuracy&study=latest&lang='+lang+'&case='+id)
    const article=page.getByRole('article')
    const note=article.locator('.other-evidence')
    const search=page.getByRole('searchbox')
    await page.setViewportSize({width:320,height:820})
    await open('S13')
    for (const [id,...facts] of [...crossings,['S25','pickup_type=1','23:50','00:20','22583600000817']]) {
      if (id!=='S13') await search.fill(id)
      await expect(article).toContainText(id)
      await expect(article).toContainText(lang==='en'?'Held for review':'För granskning')
      await expect(note).toBeVisible()
      for (const fact of facts) await expect(note).toContainText(fact)
      if (id==='S25') {
        await expect(note).not.toContainText('City Gross')
      } else {
        await expect(note).toContainText('City Gross')
        await expect(note).toContainText(lang==='en'?/stay aboard/i:/sitta kvar/i)
        await expect(note).not.toContainText('22583600000817')
      }
      await page.evaluate(()=>document.fonts.ready)
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
      if (id==='S17' || id==='S25') {
        const scan=await new AxeBuilder({page}).include('.other-evidence')
          .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
        expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
      }
    }
    await expect(page.locator('.acc-total')).toContainText('7 / 25')
    await search.fill('City Gross')
    await expect(page.locator('.acc-tools small')).toHaveText('6 / 25')
    await expect(page.locator('.stop-time-note')).toHaveCount(0)
    await search.fill('S19')
    await expect(article).toContainText('S19')
    await expect(note).toHaveCount(0)
    await open('K13')
    await expect(article).toContainText('K13')
    await expect(note).toHaveCount(0)
  })
}
