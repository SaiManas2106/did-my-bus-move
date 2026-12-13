import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const base='/?view=accuracy&lang=en&study=independent'
const url=base+'&run=retest'
const link=(page,name)=>page.getByRole('link',{name,exact:true})
const button=(page,name)=>page.getByRole('button',{name,exact:true})
async function download(page,name){
  const [file]=await Promise.all([page.waitForEvent('download'),button(page,name).click()])
  return [file.suggestedFilename(),await readFile(await file.path(),'utf8')]
}
async function inspect(page){
  await page.evaluate(()=>document.fonts.ready)
  for(const width of [320,375,676,821,981,1280]){
    await page.setViewportSize({width,height:900})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth),'width '+width).toBeLessThanOrEqual(width)
  }
  const audit=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
  expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
}

test('round links keep the travel period and the full retest export stays separate',async({page})=>{
  const stats=page.locator('.study-targets')
  for(const [phase,count] of [['weekend','94 / 94'],['control','68 / 68'],['holiday','52 / 53']]){
    await page.goto(base+'&phase='+phase)
    await link(page,'Seven-line retest').click()
    await expect(page).toHaveURL(url+'&phase='+phase)
    await expect(page.locator('.acc-total strong')).toHaveText(count)
    await expect(link(page,'First test')).toHaveAttribute('href',base+'&phase='+phase)
    await expect(stats).toContainText('266 / 274')
    await expect(stats).toContainText('99 additional decisions')
    await expect(stats.locator('dd.met')).toHaveCount(5)
    await expect(stats).toContainText('Detected 89 of 90 changes')
    await expect(stats).toContainText('8 questions had no decision')
  }
  await button(page,'Line 630').click()
  await expect(page.locator('.acc-total strong')).toHaveText('12 / 13')
  const [name,body]=await download(page,'Download seven-line retest · JSON')
  expect(name).toBe('independent-retest.json')
  expect(JSON.parse(body)).toEqual(JSON.parse(await readFile('validation/independent/retest.json','utf8')))
  await page.goto(url+'&case=L009')
  const note=page.locator('.acc-evidence .acc-note')
  await expect(note).toContainText('Jämshög Bygatan → Kylinge väg 121')
  await expect(note).toContainText('740000488 → 740010864')
  await expect(link(page,'How we checked the stops')).toHaveAttribute('href',/independent\/STOPS.md$/)
  await link(page,'See the first test').click()
  await expect(page).toHaveURL(base+'&case=L009')
  await expect(page.locator('.acc-evidence .acc-chip')).toHaveText('Unavailable')
  await link(page,'See the retest').click()
  await expect(page).toHaveURL(url+'&case=L009')
  await link(page,'Recheck this departure').click()
  await expect(page.locator('.boarding-identity')).toContainText('Jämshög → Kylinge')
})

test('the 8-case review keeps the 7 conflicts separate from the missing anchor and from the original history',async({page})=>{
  await page.goto('/?view=quality&lang=en&sample=independentholiday')
  await link(page,'Review unresolved retest cases').click()
  await expect(page).toHaveURL(url+'&review=1')
  const selector=page.locator('.desk-tools select')
  const status=page.locator('.desk-tools [role=status]')
  await expect(status).toHaveText('8 / 8 open')
  await expect(selector.locator('optgroup')).toHaveCount(2)
  await expect(selector.locator('optgroup[label="Timetable conflict · 7"] option')).toHaveCount(7)
  await selector.selectOption('L020')
  await expect(page.locator('.boarding-proof')).toContainText('2026-12-18')
  await page.locator('.desk-form textarea').fill('Weekday timetable on page 3 shows both times.')
  await button(page,'Confirm discrepancy').click()
  await expect(status).toHaveText('7 / 8 open')
  const [,brief]=await download(page,'Download review brief')
  expect(brief).toContain('Missing from archive · 2026-12-18')
  expect(brief).toContain('06:20 / 06:22')
  expect(brief).toContain('L045')
  expect(brief).not.toContain('L001')
  await page.goto(base+'&review=1&case=L020')
  await expect(status).toHaveText('107 / 107 open')
  await page.goto(url)
  await link(page,'Timetable conflict · 7').click()
  await expect(status).toHaveText('7 / 8 open')
  await expect(selector).toHaveValue('L019')
  await selector.selectOption('L201')
  await expect(page.locator('.acc-evidence .acc-chip')).toHaveText('Held for review')
  await expect(link(page,'Recheck this departure')).toHaveCount(0)
  await link(page,'Back to results').click()
  await link(page,'Boarding minute · 1').click()
  await expect(selector).toHaveValue('L045')
  await expect(page.locator('.acc-evidence .acc-chip')).toHaveText('Unavailable')
})

test('both visits to the loop terminal, timetable conflicts and holiday gaps show the same proof on recheck',async({page})=>{
  test.setTimeout(80000)
  for(const [id,kind,decision,words] of [
    ['L207','loop','quiet','Board at stop 1 → get off at 3 of 5 · Arrival 06:23'],
    ['L218','loop','quiet','Board at stop 3 → get off at 5 of 5 · Arrival 06:25'],
    ['L020','publication','held','06:20 / 06:22'],
    ['L154','distant','warn','No replacement is suggested.'],
    ['L194','distant','warn','Christmas Day'],
  ]){
    await page.goto(url+'&case='+id)
    const panel=page.locator('[data-proof="'+kind+'"]')
    await expect(panel).toContainText(words)
    const text=await panel.textContent()
    if(id==='L154'){
      await expect(panel.locator('li')).toHaveText(['14:47','16:47','20:47'])
      await expect(link(page,'Sunday timetable')).toHaveAttribute('href',/#page=4$/)
      await expect(link(page,'Christmas service notice')).toHaveAttribute('href',/jul-och-nyar2\/$/)
      await link(page,'See the first test').click()
      await expect(page.locator('.acc-evidence .acc-chip')).toHaveText('Held for review')
      await expect(page.locator('.acc-note')).toContainText('latest rules')
      await link(page,'See the retest').click()
    }
    await link(page,'Recheck this departure').click()
    await expect(page.locator('.boarding-result')).toHaveAttribute('data-decision',decision)
    await expect(panel).toHaveText(text)
    if(kind==='distant')await expect(page.locator('.boarding-result')).not.toContainText('Nearby direct')
  }
})

test('retest evidence and comparison fit narrow screens in English and Swedish',async({page})=>{
  test.setTimeout(100000)
  for(const [lang,id,word] of [['en','L154','Christmas Day'],['sv','L218','Samma slinga'],['sv','L020','vardagsavgångar']]){
    await page.goto(url.replace('lang=en','lang='+lang)+'&case='+id)
    await expect(page.locator('.boarding-proof')).toContainText(word)
    await inspect(page)
    await page.setViewportSize({width:lang==='en'?1280:390,height:900})
    await page.mouse.move(0,0)
    if(process.env.PILOT_PREVIEWS && id!=='L020')
      await page.screenshot({path:'examples/Seven-retest-'+lang+'.png',fullPage:true})
    if(id==='L020')await button(page,'EN · English').click()
    await page.locator('.acc-links a').first().click()
    await expect(page.locator('.boarding-proof')).toBeVisible()
    await inspect(page)
  }
})
