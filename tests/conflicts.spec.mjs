import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const source=JSON.parse(await readFile(new URL('../validation/conflicts/result.json',import.meta.url),'utf8'))
const openCase=(id,lang='en')=>'/?view=accuracy&lang='+lang+'&study=independent&run=retest&case='+id
const panel=page=>page.locator('.conflict-trace')

test('all eight open questions show both travel dates and all applicable sources',async({page})=>{
  test.setTimeout(80000)
  const trace=panel(page)
  for(const c of source.cases){
    await page.goto(openCase(c.id))
    await expect(trace).toHaveAttribute('data-case',c.id)
    await expect(trace).toContainText('Still unresolved. No alert.')
    await expect(trace.locator('dl dt')).toHaveText(c.dates.map(d=>d.date))
    await expect(trace.locator('dd b')).toHaveText(c.dates.map(d=>d.departures.join(' · ')))
    await expect(trace.locator('dd span')).toHaveText(c.dates.map(d=>c.printed+
      (d.conflict?' only in print':d.exact?' in both sources':' absent from both')))
    await expect(trace.locator('.differs')).toHaveCount(c.dates.filter(d=>d.conflict).length)
    await trace.locator('summary').focus()
    await page.keyboard.press('Enter')
    const {last,before,first,after}=c.transition
    await expect(trace.locator('.conflict-switch')).toHaveText(last+' · '+before+' → '+first+' · '+after)
    const ids=Object.entries(source.journeys).filter(([,j])=>j.pattern.route===c.route)
    await expect(trace.locator('li')).toHaveCount(2)
    const short=new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',timeZone:'UTC'})
    for(const [id,j] of ids){
      const item=trace.locator('li').filter({hasText:id})
      await expect(item.locator('span')).toHaveText(j.active.map(d=>short.format(new Date(d))).join(', '))
    }
    const links=await trace.getByRole('link').evaluateAll(nodes=>nodes.map(a=>a.href))
    expect(links).toEqual(expect.arrayContaining([
      c.grid,c.accessible,c.kind==='school'?source.school.url:source.changeUrl,
      ...source.editions.map(e=>e.url),source.regional.url,
    ]))
    if(c.kind==='school'){
      await expect(trace).toContainText('27 November')
      await expect(trace).toContainText('11 January')
    }else if(c.kind==='holiday'){
      expect(links).toEqual(expect.arrayContaining([c.dates[1].grid,source.holidayUrl]))
      await expect(trace).toContainText('different trip IDs')
    }else{
      await expect(trace).toContainText('opposite direction')
    }
    await expect(trace).toContainText('regional times are estimates')
  }
})

test('the review queue changes evidence with the case and keeps the first test separate',async({page})=>{
  await page.goto(openCase('L020')+'&review=1')
  const trace=panel(page), select=page.locator('.desk-tools select')
  await expect(trace).toHaveAttribute('data-case','L020')
  await trace.locator('summary').click()
  await select.selectOption('L045')
  await expect(trace).toHaveAttribute('data-case','L045')
  await expect(trace.locator('details')).not.toHaveAttribute('open','')
  await expect(trace).toContainText('Kyrkhult')
  await select.selectOption('L201')
  await expect(trace).toHaveAttribute('data-case','L201')
  await expect(trace).toContainText('Christmas Day')
  for(const url of [openCase('L009'),openCase('L045').replace('&run=retest',''),openCase('L154')]){
    await page.goto(url)
    await expect(page.locator('.acc-evidence .acc-chip')).toBeVisible()
    await expect(trace).toHaveCount(0)
  }
})

test('source review, keyboard controls and exact JSON export in both languages',async({page})=>{
  test.setTimeout(80000)
  for(const [lang,id] of [['en','L201'],['sv','L045']]){
    const en=lang==='en'
    await page.goto(openCase(id,lang))
    const trace=panel(page)
    await expect(trace.locator('h4')).toHaveText(en?'Morning departures in seven archives':'Morgonavgångar i sju arkivfiler')
    const summary=trace.locator('summary')
    await expect(summary).toHaveText(en?'Service dates and sources':'Trafikdagar och källor')
    await summary.focus()
    await page.keyboard.press('Enter')
    await expect(trace).toContainText(en?'Neither records actual bus movements':'Tiderna i regionfilen är ungefärliga')
    await page.evaluate(()=>document.fonts.ready)
    for(const width of [320,375,676,821,981,1280]){
      await page.setViewportSize({width,height:900})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
    const audit=await new AxeBuilder({page}).include('.conflict-trace')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    const download=trace.getByRole('button',{name:(en?'Download eight source reviews':'Hämta åtta källgranskningar')+' · JSON'})
    const [file]=await Promise.all([page.waitForEvent('download'),download.click()])
    expect(file.suggestedFilename()).toBe('timetable-conflicts.json')
    expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(source)
  }
})
