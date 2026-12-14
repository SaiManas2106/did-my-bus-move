import {test,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
import AxeBuilder from '@axe-core/playwright'

const read=async p=>JSON.parse(await readFile('validation/'+p+'.json','utf8'))
const regional=await read('holiday26/regional')
const first=await read('forward/result')
const retest=await read('forward/retest')
const demo=(id,lang='en')=>'/?view=demo&lang='+lang+'&step=review&case='+id
const study=(id,rerun=false,lang='en')=>'/?view=accuracy&lang='+lang+'&study=forward'+
  (rerun?'&run=retest':'')+(id?'&case='+id:'')
async function download(page,name,expected){
  const [file]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name}).click()])
  expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(expected)
}
async function replay(page,expected='verified'){
  await page.locator('.holiday-replay button').click()
  await expect(page.locator('[data-replay]')).toHaveAttribute('data-replay',expected,{timeout:15000})
}
test('regional timetable separates signal stops, opposing buses, conflicting listings and arrival changes', async({page})=>{
  test.setTimeout(80000)
  for(const id of ['X282','X306','X344','X356','X372','X380','X397','X430']){
    await page.goto(demo(id))
    const row=regional.cases.find(r=>r.id===id)
    const panel=page.locator('.dated-evidence')
    await expect(panel).toHaveAttribute('data-minute',!row.oldListed?'disputed':row.same?'retained':'changed')
    await expect(panel.locator('.dated-list b')).toHaveText([row.oldTime,row.oldArrival,row.time,row.arrival])
    await expect(panel).toContainText('does not indicate advance booking')
    await expect(panel).toContainText('No passenger alert')
    if(!row.oldListed)await expect(panel).toContainText('cannot establish a cancellation')
    if(row.afterWindow)await expect(panel).toContainText('22:59')
    if(row.same&&row.arrival!==row.oldArrival)await expect(panel).toContainText('arrival changes')
    if(id==='X344')await expect(panel).toContainText('opposite direction')
    await replay(page)
    await expect(page.locator('[data-timetable]')).toHaveAttribute('data-timetable',!row.eligible?'disputed':row.same?'same':'changed')
  }
  await download(page,'Download all 149',regional)
  await page.getByRole('link',{name:'Original test'}).click()
  await expect(page.locator('.acc-tagline')).toContainText('X430')
  await expect(page.locator('.schedule-retest')).toContainText('421 of 430')
  await download(page,'Download retest',await read('holiday26/timetable'))
  await replay(page)
  await expect(page.locator('[data-timetable]')).toHaveAttribute('data-timetable','changed')
  await page.route('**/comparisons/holidayregional.json',r=>r.abort(),{times:1})
  await replay(page,'failed')
  await expect(page.locator('[data-timetable]')).toHaveCount(0)
})

test('the first score survives remapping, changing languages, filters, a corrupted replay and downloads',async({page})=>{
  test.setTimeout(80000)
  await page.goto('/?view=accuracy&lang=en')
  await page.getByRole('link',{name:'Four-line test'}).click()
  const main=page.locator('.forward-study')
  await expect(main.locator('.forward-switch a[aria-current]')).toContainText('285 / 467')
  await expect(main).toContainText('19 of 467')
  await expect(main).toContainText('444 questions')
  await download(page,'Download all 467',first)
  await page.getByRole('link',{name:'Check a stop name'}).click()
  await expect(page).toHaveURL(study('Y061',true))
  await expect(main.locator('.forward-switch a[aria-current]')).toContainText('458 / 467')
  await expect(main.locator('article')).toContainText('Karlskrona Amiralen')
  await download(page,'Download all 467',retest)
  await replay(page)
  await page.route('**/comparisons/forwardweekend.json',async r=>{
    const file=await readFile('public/comparisons/forwardholiday.json')
    await r.fulfill({contentType:'application/json',body:file})
  },{times:1})
  await replay(page,'failed')
  await page.getByRole('link',{name:'See first result'}).click()
  await expect(main.locator('.acc-evidence .acc-chip')).toHaveText('Unavailable')
  await replay(page)
  await page.getByLabel('Line',{exact:true}).selectOption('153')
  await expect(main.locator('.acc-tools small')).toHaveText('17 / 467')
  await page.getByLabel('Find a departure').fill('other stop')
  await expect(main.locator('article')).toHaveCount(0)
  await page.getByRole('button',{name:'Show all departures'}).click()
  await page.getByRole('link',{name:'Review a hold'}).click()
  await expect(main.locator('.acc-evidence')).toContainText('Two buses')
  await page.getByRole('button',{name:/Svenska/}).click()
  await expect(page).toHaveURL(study('Y209',true,'sv'))
  await expect(main.locator('.acc-evidence')).toContainText('Två bussar')
  await replay(page)
  await page.goto(study('Y445',true))
  await expect(main.locator('.acc-evidence')).toContainText('740032134')
  await replay(page)
  await page.goto(study('Y999'))
  await expect(main.locator('article')).toHaveCount(0)
})

test('line 561, fresh scores and unresolved cases fit small screens and accessible names',async({page})=>{
  test.setTimeout(90000)
  for(const [url,selector] of [[demo('X372','sv'),'.showcase'],[study('Y061',true),'.forward-study'],[study('Y209',true,'sv'),'.forward-study']]){
    await page.goto(url)
    await expect(page.locator(selector)).toBeVisible()
    await page.evaluate(()=>document.fonts.ready)
    for(const width of [320,390,680,980,1280]){
      await page.setViewportSize({width,height:900})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
    const result=await new AxeBuilder({page}).include(selector)
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(result.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
})
