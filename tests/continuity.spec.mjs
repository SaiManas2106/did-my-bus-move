import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { readFile } from 'node:fs/promises'

const historical=id=>'/?view=accuracy&study=latest&lang=en&case='+id
const open=(page,id)=>page.goto(historical(id))
const button=(page,name)=>page.getByRole('button',{name,exact:true})
const note=page=>page.locator('.stop-time-note')

test('a same-minute arrival at Karlshamn cannot clear a hold or enable saving',async({page})=>{
  await open(page,'S19')
  await expect(note(page)).toContainText('no regular departure here at 07:05')
  await expect(note(page)).toContainText('ends its trip')
  await page.getByRole('link',{name:'Recheck this departure'}).click()
  const result=page.locator('.boarding-result')
  await expect(result).toHaveAttribute('data-decision','held')
  await expect(result).toHaveAttribute('data-reason','split')
  await expect(note(page)).toContainText('no regular departure here at 07:05')
  await expect(button(page,'Save journey')).toHaveCount(0)
  await button(page,'SV · Svenska').click()
  await expect(note(page)).toContainText('Det är ingen avgång')
  await page.getByRole('combobox',{name:'Tidigare avgångstid'}).selectOption({label:'09:05'})
  await expect(note(page)).toContainText('09:05')
  await expect(note(page)).not.toContainText('Det är ingen avgång')
})

test('the 11 cases, three clock differences and two exports stay separate from the original scores',async({page})=>{
  await open(page,'S07')
  await expect(note(page)).toContainText('still lists a departure at 07:23')
  await expect(page.locator('.acc-total')).toContainText('7 / 25')
  await button(page,'Review split journeys').click()
  const count=page.locator('.acc-tools small')
  await expect(count).toHaveText('11 / 25')
  const outcome=page.getByRole('combobox',{name:'Filter by outcome'})
  await outcome.selectOption('clocks')
  await expect(count).toHaveText('3 / 25')
  await expect(page.locator('.split-mismatch').first()).toContainText('20:31 in print, 20:32 in the archive')
  await page.getByRole('searchbox').fill('S21')
  await expect(count).toHaveText('1 / 25')
  await expect(page.locator('.split-mismatch').first()).toContainText('12:30 in print, 12:31 in the archive')
  const download=page.waitForEvent('download')
  await button(page,'All 11 reviews · JSON').click()
  const file=await download
  expect(file.suggestedFilename()).toBe('blekinge-split-journeys.json')
  const contents=JSON.parse(await readFile(await file.path(),'utf8'))
  const recorded=JSON.parse(await readFile(new URL('../validation/continuity/review.json',import.meta.url),'utf8'))
  expect(contents).toEqual(recorded)
  await button(page,'Line 2').click()
  await expect(outcome).toHaveValue('')
  await expect(count).toHaveText('12 / 12')
  await outcome.selectOption('clocks')
  await expect(count).toHaveText('2 / 12')
  await button(page,'Line 600').click()
  await expect(page.locator('.split-filter')).toHaveCount(0)
  await expect(note(page)).toHaveCount(0)
})

test('PDF pages, loop, dwell, approximate times and single records are accessible in both languages',async({page})=>{
  test.setTimeout(80000)
  await open(page,'S22')
  const toggle=page.locator('.split-options>summary')
  await toggle.focus()
  await page.keyboard.press('Enter')
  const rows=page.locator('.split-record')
  await expect(rows).toHaveCount(3)
  await expect(rows.nth(1).locator('a')).toHaveAttribute('href',/Karlshamn_2_.*#page=32$/)
  await expect(rows.nth(2)).toContainText('One record')
  await rows.nth(1).locator('summary').click()
  await expect(rows.nth(1)).toContainText('3 min')
  await expect(rows.nth(1)).toContainText('9022010003064002')
  await expect(rows.nth(1)).toContainText('after the destination')
  await expect(rows.nth(1)).toContainText('approximate')
  for (const [lang,width] of [['en',1280],['sv',390]]) {
    if(lang==='sv') {
      await button(page,'SV · Svenska').click()
      await expect(rows.nth(1)).toContainText('efter resmålet')
      await expect(rows.nth(1)).toContainText('ungefärlig')
      await expect(note(page)).toContainText('Endast påstigningshållplatsen')
    }
    await page.setViewportSize({width,height:900})
    await page.evaluate(()=>document.fonts.ready)
    if(process.env.PILOT_PREVIEWS) {
      await page.mouse.move(0,0)
      await page.getByRole('article').screenshot({path:'examples/Split-'+lang+'.png'})
    }
    const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(axe.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    for (const w of [320,360,390,676,820,960,1280]) {
      await page.setViewportSize({width:w,height:820})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(w)
    }
  }
  await open(page,'S07')
  await toggle.click()
  await rows.nth(2).locator('summary').click()
  await expect(rows.nth(2)).toContainText('5 min')
  await expect(page.locator('.split-mismatch')).toHaveCount(0)
})
