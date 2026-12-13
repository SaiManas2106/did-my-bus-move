import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const url='/?view=accuracy&lang=en&study=independent'
const load=async path=>JSON.parse(await readFile(new URL('../validation/'+path+'/result.json',import.meta.url),'utf8'))
const exact=(page,name)=>page.getByRole('link',{name,exact:true})
async function exported(page,name) {
  const wait=page.waitForEvent('download')
  await page.getByRole('button',{name,exact:true}).click()
  const file=await wait
  return [file.suggestedFilename(),JSON.parse(await readFile(await file.path(),'utf8'))]
}
async function inspect(page,lang,file) {
  await page.evaluate(()=>document.fonts.ready)
  for(const w of [320,360,390,675,676,820,821,900,980,981,1280]){
    await page.setViewportSize({width:w,height:880})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth),'width '+w).toBeLessThanOrEqual(w)
  }
  await page.setViewportSize({width:lang==='en'?1280:390,height:900})
  await page.mouse.move(0,0)
  if(process.env.PILOT_PREVIEWS)await page.screenshot({path:'examples/'+file+'-'+lang+'.png',fullPage:true})
  const audit=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
  expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
}

test('all eight minute investigations preserve unavailability, archive calls, source pages and exact evidence',async({page})=>{
  const data=await load('discrepancies')
  const panel=page.locator('.minute-study')
  for(const c of data.cases){
    await page.goto('/?view=accuracy&lang=en&run=retest&case='+c.id)
    await expect(page.locator('.acc-chip').last()).toHaveText('Unavailable')
    await expect(panel.locator('nav a[aria-current]')).toHaveText(c.id)
    await expect(panel.locator('nav a')).toHaveCount(8)
    await expect(panel.locator('dd')).toHaveText([c.cityMinute,c.printedBoundary,c.incomingArrival,c.regionalDeparture])
    await expect(panel).toContainText('No alert.')
    await panel.locator('summary').focus()
    await page.keyboard.press('Enter')
    await expect(panel.locator('li')).toHaveCount(c.editions.length)
    for(const [i,e] of c.editions.entries()){
      const row=panel.locator('li').nth(i)
      for(const token of [e.edition,e.date,e.incomingTrip,e.trip,e.archivedDestination,e.otherTrip].filter(Boolean))
        await expect(row).toContainText(token)
    }
    const links=await panel.locator('.minute-links a').evaluateAll(nodes=>nodes.map(a=>a.href))
    expect(links).toEqual([c.gridUrl,c.accessibleUrl,c.cityUrl])
    if(c.kind==='branch')await expect(panel).toContainText('Fur sjukhus')
    if(c.kind==='column')await expect(panel).toContainText('Bygatan Tving')
    await expect(exact(page,'Recheck this departure')).toHaveCount(0)
  }
  expect(await exported(page,'All eight cases · JSON')).toEqual(['boarding-minutes.json',data])
  await panel.locator('nav a').first().click()
  await expect(page).toHaveURL(/study=north&run=retest&case=N13$/)
  await exact(page,'See the first test').click()
  await expect(page.locator('.north-review b')).toHaveText(['08:25','08:26'])
  await expect(panel).toHaveCount(0)
})

test('the two simultaneous departures and their branches remain readable in both languages',async({page})=>{
  test.setTimeout(80000)
  for(const lang of ['en','sv']){
    await page.goto('/?view=accuracy&lang='+lang+'&run=retest&review=1&case=Z18')
    const panel=page.locator('.minute-study')
    await expect(panel).toContainText('Skogsvägen')
    await expect(panel).toContainText('Fur sjukhus')
    await panel.locator('summary').click()
    await inspect(page,lang,'Branches')
  }
})

test('seven-line targets stay in scope through filtering, phase URLs, language switches and source exports',async({page})=>{
  test.setTimeout(80000)
  const data=await load('independent')
  const stats=page.locator('.study-targets')
  await page.goto(url)
  await expect(stats.locator('dd.below')).toHaveText(['Target missed · ≥ 95%'])
  await expect(stats.locator('dd.met')).toHaveCount(4)
  await expect(stats).toContainText('Detected 60 of 90 changes')
  await expect(stats).toContainText('167 / 274')
  await expect(stats).toContainText('167 / 167')
  await expect(stats).toContainText('274 / 274')
  await expect(stats.locator('.study-plan a').last()).toHaveAttribute('href',/AMENDMENT.md$/)
  await expect(page.locator('.west-rounds a[aria-current]')).toHaveText('First test')
  await expect(page.locator('.acc-total strong')).toHaveText('19 / 59')
  await page.getByRole('button',{name:'Line 630',exact:true}).click()
  await expect(page.locator('.acc-total strong')).toHaveText('0 / 39')
  await expect(stats).toContainText('167 / 274')
  for(const [i,phase,group,title] of [
    [1,'weekend','independentWeekend','94 / 94'],[2,'holiday','independentHoliday','26 / 53'],
    [3,'control','independentControl','28 / 68'],[0,'','independentChange','19 / 59']]){
    const tab=page.locator('.acc-switch button').nth(i)
    await tab.focus()
    await page.keyboard.press('Enter')
    await expect(page).toHaveURL(url+(phase?'&phase='+phase:''))
    await page.reload()
    await expect(tab).toHaveAttribute('aria-pressed','true')
    await expect(page.locator('.acc-total strong')).toHaveText(title)
    const dates=await page.locator('.acc-evidence time').evaluateAll(times=>times.map(t=>t.dateTime))
    expect(dates).toEqual(data[group].dates)
    if(i!==3)await expect(exact(page,'Operator announcement')).toHaveAttribute('href',data.notices[phase||'weekday'].url)
  }
  expect(await exported(page,'Download four comparisons · JSON')).toEqual(['independent.json',data])
  await page.getByRole('button',{name:/Boxing Day/}).click()
  for(const lang of ['en','sv']){
    if(lang==='sv')await page.getByRole('button',{name:'Svenska'}).click()
    await expect(page.locator('.acc-evidence time').last()).toHaveAttribute('datetime','2026-12-26')
    await expect(page.locator('.acc-callout')).toContainText(lang==='en'?'Sunday service':'söndagstrafik')
    await inspect(page,lang,'Seven-lines')
  }
})

test('reason shortcuts reach a named unresolved case and its private review group',async({page})=>{
  const select=page.locator('.desk-tools select')
  for(const [label,n,id] of [['Stop identity',70,'L001'],['Repeated stop',22,'L207'],['No nearby option',14,'L154'],['Boarding minute',1,'L045']]){
    await page.goto(url)
    await exact(page,label+' · '+n).click()
    await expect(select).toHaveValue(id)
    await expect(select.locator('optgroup')).toHaveCount(4)
    await expect(select.locator('optgroup[label="'+label+' · '+n+'"] option')).toHaveCount(n)
    await expect(page.locator('.desk-form h3')).toHaveText(label)
    await expect(page.locator('.desk-tools [role=status]')).toHaveText('107 / 107 open')
    await expect(page.locator('.desk-heading a')).toHaveAttribute('href',url)
  }
  await page.goto('/?view=quality&lang=en&sample=independentcontrol')
  await exact(page,'Review all four comparisons').click()
  await expect(page).toHaveURL(url+'&review=1')
  await expect(select).toHaveValue('L001')
})

test('original questions open the correct archived comparison and use the latest rules',async({page})=>{
  for(const [id,sample,expected] of [['L043','independent','warn'],['L060','independentweekend','warn'],
    ['L154','independentholiday','warn'],['L264','independentcontrol','quiet']]){
    await page.goto('/?view=accuracy&lang=en&case='+id)
    await exact(page,'Recheck this departure').click()
    await expect(page.getByLabel('Choose a comparison')).toHaveValue(sample)
    await expect(page.locator('.boarding-result')).toHaveAttribute('data-decision',expected)
    await expect(page.locator('.report-note a')).toHaveAttribute('href',/validation\/independent$/)
  }
})
