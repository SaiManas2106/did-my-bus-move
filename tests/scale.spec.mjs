import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const study='/?view=accuracy&lang=en&study=scale'
const first=JSON.parse(await readFile('validation/scale/result.json','utf8'))
const retest=JSON.parse(await readFile('validation/scale/retest.json','utf8'))
const replay=async(page,state='verified')=>{
  await page.locator('.scale-study .holiday-replay button').click()
  await expect(page.locator('.scale-study [data-replay]')).toHaveAttribute('data-replay',state,{timeout:16000})
}
test('larger sample keeps original warnings and reviewed holds separate, with download and navigation',async({page})=>{
  test.setTimeout(75000)
  await page.goto('/?view=accuracy&lang=en')
  await page.getByRole('link',{name:'12 timetables'}).click()
  const main=page.locator('.scale-study')
  await expect(main.locator('meter')).toHaveCount(2)
  await expect(main.locator('meter').first()).toHaveAttribute('value','978')
  await expect(main.locator('meter').last()).toHaveAttribute('value','2215')
  await expect(main.locator('dd')).toHaveText(['1672 / 1815','543 / 604','0','0'])
  await expect(main.locator('article')).toContainText('S0001')
  await replay(page)
  const [file]=await Promise.all([page.waitForEvent('download'),main.getByRole('button',{name:'Download both tests'}).click()])
  const content=JSON.parse(await readFile(await file.path(),'utf8'))
  expect(content).toEqual({first,retest})
  await page.getByLabel('Retest result').selectOption('veto')
  await expect(main.locator('.acc-tools small')).toHaveText('5 / 2424')
  await page.getByRole('button',{name:'Next departure'}).click()
  await expect(page).toHaveURL(study+'&case=S2244')
  await expect(main.locator('article')).toContainText('First answer · Warning')
  await expect(main.locator('article')).toContainText('no advice')
  await replay(page)
  await page.getByLabel('Retest result').selectOption('held')
  await expect(main.locator('.acc-tools small')).toHaveText('209 / 2424')
  await page.getByLabel('Line',{exact:true}).selectOption('240')
  await expect(main.locator('article')).toContainText('contain no line 240')
  await expect(main.locator('.holiday-replay')).toHaveCount(0)
  await main.getByRole('searchbox').fill('bad ID')
  await expect(main.locator('article')).toHaveCount(0)
  await page.getByRole('button',{name:'Show all departures'}).click()
  await expect(main.locator('.acc-tools small')).toHaveText('2424 / 2424')
})

test('a planner example cannot turn the four-day timetable gap into a scored answer',async({page})=>{
  await page.goto(study+'&case=S1576')
  const article=page.locator('.scale-study article')
  await expect(article).toContainText('Hästö')
  await expect(article).toContainText('17–20 December')
  await expect(article.locator('.acc-chip')).toHaveText('Held')
  await replay(page)
  await page.getByLabel('Line',{exact:true}).selectOption('8')
  await page.getByLabel('Retest result').selectOption('held')
  await expect(page.locator('.scale-study .acc-tools small')).toHaveText('93 / 2424')
})

test('verified retest rejects a different comparison and handles missing questions',async({page})=>{
  const id=retest.changes.find(r=>r.method==='proof').id
  await page.goto(study+'&case='+id)
  await replay(page)
  await page.route('**/comparisons/scale*.json',route=>route.fulfill({path:'public/comparisons/scale3.json',contentType:'application/json'}))
  await replay(page,'failed')
  await expect(page.locator('.scale-study article')).toContainText(id)
  await page.goto(study+'&case=S9999')
  await expect(page.locator('.scale-study article')).toHaveCount(0)
  await expect(page.locator('.scale-study')).toContainText('No matching journey')
})

test('holiday dispute is readable in both languages on narrow screens',async({page})=>{
  test.setTimeout(80000)
  for(const lang of ['en','sv']){
    await page.goto('/?view=accuracy&lang='+lang+'&case=S2304')
    const main=page.locator('.scale-study')
    await expect(main.locator('article')).toContainText('Karlskrona centrum')
    await expect(main.locator('article')).toContainText(lang==='en'?'Unclear':'Oklart')
    await replay(page)
    for(const width of [320,390,768,1280]){
      await page.setViewportSize({width,height:860})
      await page.evaluate(()=>document.fonts.ready)
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
    const audit=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
})
