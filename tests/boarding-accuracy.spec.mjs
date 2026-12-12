import { test, expect } from '@playwright/test'
import { readFile } from 'node:fs/promises'

const dashboard = '/?view=accuracy&lang=en'
const button = (page,name)=>page.getByRole('button',{name})
const totals = page=>page.locator('.acc-total')
const article = page=>page.getByRole('article')
const saved = new URL('../validation/boarding/result.json',import.meta.url)

test('the revised dashboard exposes both methods, all sample sizes and a complete export',async({page})=>{
  await page.goto(dashboard)
  await expect(totals(page)).toContainText('67 / 72')
  await expect(totals(page)).toContainText('Detected 59 of 64')
  await expect(totals(page)).toContainText('Trip pairing detected 41 of 64')
  await expect(page.locator('.acc-breakdown dd')).toHaveText(['59','0','5','0','8','0','0','0'])
  await button(page,'Inspect gaps').click()
  await expect(page.getByRole('status')).toHaveText('5 / 12')
  await expect(article(page)).toContainText('Nättraby Dalby · 07:53')
  await expect(article(page)).toContainText('22587005000010 / 22587005000017')
  await expect(article(page)).toContainText('do not confirm')
  await button(page,/Stability check/).click()
  await expect(totals(page)).toContainText('35 / 36')
  await button(page,/Retest/).click()
  await expect(totals(page)).toContainText('34 / 35')
  await expect(totals(page)).toContainText('Detected 11 of 12')
  await expect(page.locator('.acc-callout')).toContainText('first test found 2 of 12')
  await page.getByRole('searchbox').fill('H30')
  await expect(article(page)).toContainText('Sturkö Kvarnen')
  await expect(article(page)).toContainText('Unavailable')
  await expect(article(page)).toContainText('23:40')
  await button(page,/New lines/).click()
  await expect(totals(page)).toContainText('5 / 16')
  await expect(page.locator('.acc-breakdown dd')).toHaveText(['5','0','1','10'])
  await expect(page.locator('.acc-callout')).toContainText('cannot measure false warnings')
  await page.getByRole('searchbox').fill('V06')
  await expect(article(page)).toContainText('None listed')
  await expect(article(page)).toContainText('within two hours')
  await page.getByText('How to read the results').click()
  await expect(page.getByText('7 / 31',{exact:true})).toBeVisible()
  const pending=page.waitForEvent('download')
  await button(page,/Download all four/).click()
  const file=await pending
  expect(file.suggestedFilename()).toBe('karlskrona-boarding-check.json')
  expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(JSON.parse(await readFile(saved,'utf8')))
})

test('links reconstruct timed boardings from archive stop IDs, including a split and an alias',async({page})=>{
  for (const [id,from,to,time,decision] of [
    ['T19','Karlskrona centrum','Jämjö Parkvägen','07:00','warn'],
    ['T57','Karlskrona centrum','Nättraby hörnet','07:29','held'],
    ['H25','Sanda','Sturkö Kvarnen','07:50','quiet'],
    ['V06','Jämjö Parkvägen','Torhamn','23:05','held'],
  ]) {
    await page.goto(dashboard+'&case='+id)
    await article(page).getByRole('link',{name:'Recheck this departure'}).click()
    await expect(page.getByLabel('From stop',{exact:true})).toHaveValue(from)
    await expect(page.getByLabel('To stop',{exact:true})).toHaveValue(to)
    await expect(page.getByLabel('Old departure',{exact:true}).locator('option:checked')).toHaveText(time)
    await expect(page.locator('.boarding-result')).toHaveAttribute('data-decision',decision)
  }
  await page.goto('/?view=compare&lang=en&sample=city&ride=2-740023372-740010723-98:00')
  await expect(button(page,/Check a departure/)).toHaveAttribute('aria-expanded','false')
  await expect(page.locator('.boarding-result')).toHaveCount(0)
})

test('post-test name inspection stays separate from the regional result',async({page})=>{
  await page.setViewportSize({width:320,height:780})
  await page.goto(dashboard+'&case=V07')
  await expect(article(page)).toContainText('Unavailable')
  await expect(article(page)).toContainText('original score stays unchanged')
  await expect(article(page).getByRole('link',{name:/Open timetable/}).first()).toHaveAttribute('href',/regionbuss_154_.*#page=2$/)
  await button(page,/Svenska/).click()
  await article(page).getByRole('link',{name:'Prova de längre namnen'}).click()
  await expect(page.getByLabel('Från hållplats',{exact:true})).toHaveValue('Hasslö Horn kyrka')
  await expect(page.getByLabel('Till hållplats',{exact:true})).toHaveValue('Hasslö Näsvägen')
  await expect(page.getByLabel('Tidigare avgångstid',{exact:true}).locator('option:checked')).toHaveText('08:55')
  await expect(page.locator('.report-note')).toContainText('manuell kontroll')
  await page.goBack()
  await expect(article(page)).toContainText('Underlag saknas')
  await expect(totals(page)).toContainText('5 / 16')
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
})
