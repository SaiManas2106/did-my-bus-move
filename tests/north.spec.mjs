import {test, expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const url='/?view=accuracy&lang=en&study=north'
const card=page=>page.locator('.acc-evidence')
const total=page=>page.locator('.acc-total strong')
const link=(page,name)=>page.getByRole('link',{name,exact:true})

test('fresh predictions preserve missing names, changes and controls on reload and export',async({page})=>{
  await page.goto('/?view=accuracy&lang=en&case=N01')
  await expect(link(page,'120 & 172')).toHaveAttribute('aria-current','page')
  await expect(total(page)).toHaveText('6 / 23')
  await expect(card(page).locator('.north-review')).toContainText('Brömsebro E22')
  await expect(link(page,'Recheck this departure')).toHaveCount(0)
  await page.getByRole('button',{name:'Line 120',exact:true}).click()
  await expect(total(page)).toHaveText('0 / 2')
  await page.getByRole('button',{name:/Same timetable/}).click()
  await expect(page).toHaveURL(url+'&phase=control')
  await page.reload()
  await expect(total(page)).toHaveText('11 / 24')
  await page.getByRole('searchbox').fill('Z18')
  await expect(card(page).locator('.north-review b')).toHaveText(['17:03','17:10'])
  const pending=page.waitForEvent('download')
  await page.getByRole('button',{name:/Download both tests/}).click()
  const file=await pending
  expect(file.suggestedFilename()).toBe('north.json')
  const expected=JSON.parse(await readFile(new URL('../validation/north/result.json',import.meta.url),'utf8'))
  expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(expected)
  await page.goto(url+'&case=N12')
  await expect(card(page).locator('.acc-chip')).toHaveText('Detected')
  await link(page,'Recheck this departure').click()
  await expect(page.getByLabel('Choose a comparison')).toHaveValue('north')
  await expect(page.locator('.boarding-result')).toHaveAttribute('data-decision','warn')
  await expect(page.locator('.report-note a')).toHaveAttribute('href',/validation\/north$/)
})

test('Rödeby minute disagreement stays unavailable in both languages and on a phone',async({page})=>{
  test.setTimeout(80000)
  await page.goto(url)
  await link(page,'Compare 08:25 and 08:26 · N13').click()
  await expect(page).toHaveURL(url+'&case=N13')
  for(const [lang,width] of [['en',1280],['sv',390]]){
    if(lang==='sv') await page.getByRole('button',{name:/Svenska/}).click()
    await page.setViewportSize({width,height:900})
    await expect(card(page).locator('.acc-chip')).toHaveText(lang==='en'?'Unavailable':'Underlag saknas')
    await expect(card(page).locator('.north-review b')).toHaveText(['08:25','08:26'])
    await expect(card(page).locator('.north-review')).toContainText('22587172000004')
    const docs=card(page).locator('table a')
    await expect(docs.first()).toHaveAttribute('href',/172_260729_260801.pdf#page=4$/)
    await expect(docs.last()).toHaveAttribute('href',/172_260810_270613.pdf#page=3$/)
    await page.evaluate(()=>document.fonts.ready)
    await page.mouse.move(0,0)
    if(process.env.PILOT_PREVIEWS) await page.screenshot({path:'examples/North-'+lang+'.png',fullPage:true})
    const scan=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(scan.violations.map(v=>v.id)).toEqual([])
    for (const w of [320,360,390,675,676,820,821,960,1280]){
      await page.setViewportSize({width:w,height:820})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(w)
    }
  }
})
