import {test, expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const study='/?view=accuracy&lang=en&study=west'
const recheck=study+'&run=retest'
const link=(page,name)=>page.getByRole('link',{name,exact:true})
const button=(page,name)=>page.getByRole('button',{name})
const total=page=>page.locator('.acc-total strong')
const article=page=>page.getByRole('article')

test('a fresh route starts with its frozen failure and keeps the same departure on retest',async({page})=>{
  await page.goto('/?view=accuracy&lang=en')
  await link(page,'350 & 370').click()
  await expect(page).toHaveURL(study)
  await expect(link(page,'First test')).toHaveAttribute('aria-current','page')
  await expect(total(page)).toHaveText('9 / 35')
  await expect(page.locator('.acc-breakdown dd')).toHaveText(['6','0','2','20','3','0','0','4'])
  await page.getByRole('searchbox').fill('W31')
  await expect(article(page).locator('.acc-chip')).toHaveText('Unavailable')
  await link(page,'See the retest').click()
  await expect(page).toHaveURL(recheck+'&case=W31')
  await expect(link(page,'Station retest')).toHaveAttribute('aria-current','page')
  await expect(total(page)).toHaveText('27 / 35')
  await expect(page.locator('.acc-breakdown dd')).toHaveText(['20','0','5','3','7','0','0','0'])
  await expect(article(page).locator('.acc-chip')).toHaveText('Detected')
  await expect(article(page).locator('.acc-clocks strong')).toHaveText(['07:05','07:02','Minute changed'])
  await expect(article(page)).toContainText('Tingsryd busstation')
  await expect(link(page,'See the first test')).toHaveAttribute('href',study+'&case=W31')
  await expect(article(page).locator('.acc-tagline a')).toHaveAttribute('href',recheck+'&case=W31')
  await link(page,'Recheck this departure').click()
  await expect(page.getByLabel('Choose a comparison')).toHaveValue('west')
  await expect(page.locator('.boarding-result')).toHaveAttribute('data-decision','warn')
  await expect(page.getByLabel('Service dates',{exact:true})).toHaveValue('2026-07-17/2026-11-13')
  await expect(page.getByLabel('Old departure',{exact:true})).toHaveValue('25500')
})

test('the control, filters, source editions and both results survive navigation and download',async({page})=>{
  await page.goto('/?view=accuracy&lang=en&case=Y29')
  await expect(link(page,'350 & 370')).toHaveAttribute('aria-current','page')
  await expect(total(page)).toHaveText('11 / 30')
  await link(page,'See the retest').click()
  await expect(total(page)).toHaveText('30 / 30')
  await expect(article(page).locator('.acc-chip')).toHaveText('Correctly quiet')
  const sources=article(page).getByRole('link',{name:/Open timetable/})
  for (const pdf of [sources.first(),sources.last()]) await expect(pdf).toHaveAttribute('href',/Regionbuss_370_260810_270613.pdf#page=2$/)
  await button(page,'Line 370').click()
  await expect(total(page)).toHaveText('4 / 4')
  await expect(page).toHaveURL(recheck+'&phase=control')
  await page.reload()
  await expect(total(page)).toHaveText('30 / 30')
  const pending=page.waitForEvent('download')
  await button(page,/Download both route samples/).click()
  const file=await pending
  expect(file.suggestedFilename()).toBe('west.json')
  const prior=JSON.parse(await readFile(new URL('../validation/west/result.json',import.meta.url),'utf8'))
  expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(prior)
  await button(page,/Festival to regular/).click()
  await expect(page).toHaveURL(recheck)
  await button(page,'Line 350').click()
  await expect(total(page)).toHaveText('23 / 30')
  await page.getByRole('combobox',{name:'Filter by outcome'}).selectOption('missing')
  await expect(page.locator('.acc-tools small')).toHaveText('3 / 30')
})

test('the first departure after 07:00 excludes the 06:59 archived bus in Pukavik',async({page})=>{
  for(const [id,lang] of [['W02','en'],['W14','sv']]){
    await page.goto(recheck.replace('lang=en','lang='+lang)+'&case='+id)
    const caption=article(page).locator('caption .split-caption')
    await expect(caption).toHaveText(/06:59.*07:00.*08:51/)
    await expect(caption).toContainText(lang==='en'?'first qualifying departure':'första avgången')
    await expect(article(page).locator('td.acc-diff').first()).toHaveText('08:51')
  }
  await page.goto(recheck+'&case=W25')
  await expect(article(page).locator('h3')).toContainText('Karlshamn')
  await expect(article(page).locator('caption .split-caption')).toHaveCount(0)
})

test('four conflicting times are linked to both publications and readable in each language',async({page})=>{
  test.setTimeout(80000)
  await page.goto(recheck)
  await link(page,'Compare the 06:42 · W25').click()
  await expect(page).toHaveURL(recheck+'&case=W25')
  const evidence=article(page).locator('.west-conflict')
  await expect(evidence.locator('td')).toHaveText(['06:42','06:32','07:09','06:59','07:22','07:12','07:32','07:22'])
  await expect(evidence).toContainText('22583350000003')
  await expect(article(page).getByRole('link',{name:/Open timetable/}).first()).toHaveAttribute('href',/regionbuss_350_260714_260719.pdf#page=1$/)
  await expect(link(page,'Recheck this departure')).toHaveCount(0)
  for(const [lang,width] of [['en',1280],['sv',390]]) {
    if(lang==='sv') await button(page,/Svenska/).click()
    await page.setViewportSize({width,height:900})
    await page.evaluate(()=>document.fonts.ready)
    await expect(evidence.locator('h4')).toContainText(lang==='en'?'three archive checks':'tre arkivkontroller')
    await expect(total(page)).toHaveText('27 / 35')
    await page.mouse.move(0,0)
    if(process.env.PILOT_PREVIEWS) await page.screenshot({path:'examples/West-'+lang+'.png',fullPage:true})
    for(const w of [320,360,390,675,676,820,821,960,1280]) {
      await page.setViewportSize({width:w,height:820})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(w)
      expect(await evidence.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true)
      const badge=page.locator('.acc-list > button b').first()
      await expect(badge).toHaveText('350')
      expect(await badge.evaluate(el=>el.scrollWidth<=el.clientWidth &&
        el.clientHeight<=Math.ceil(parseFloat(getComputedStyle(el).lineHeight))),lang+' route at '+w).toBe(true)
    }
    await page.setViewportSize({width,height:900})
    const scan=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
})
