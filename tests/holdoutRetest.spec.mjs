import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const base='/?view=accuracy&lang=en&study=holdout26'
const retest=base+'&run=retest'
const result=JSON.parse(await readFile('validation/holdout26/retest.json','utf8'))
const link=(page,name)=>page.getByRole('link',{name,exact:true})
const button=(page,name)=>page.getByRole('button',{name,exact:true})

async function download(page,name,filename){
  const [file]=await Promise.all([page.waitForEvent('download'),button(page,name).click()])
  expect(file.suggestedFilename()).toBe(filename)
  return readFile(await file.path(),'utf8')
}

test('retest keeps four comparison dates, original results and export separate',async({page})=>{
  const stats=page.locator('.study-targets')
  for(const [phase,count] of [['weekday',62],['eve',37],['january',203],['control',51]]){
    const group=result['holdout'+phase[0].toUpperCase()+phase.slice(1)]
    await page.goto(base+'&phase='+phase)
    await link(page,'Stop pair retest').click()
    await expect(page).toHaveURL(retest+'&phase='+phase)
    await expect(page.locator('.acc-total strong')).toHaveText(count+' / '+group.cases.length)
    await expect(link(page,'First test')).toHaveAttribute('href',base+'&phase='+phase)
    await expect(stats.locator('dd.below')).toHaveText(['Target missed · ≥ 95%'])
    for(const text of ['90.98%','353 / 388','353 / 353','0 of 114 retained','388 / 388',
      '54 additional decisions','242 were detected and 32 were unresolved','111 were confirmed and 3 were unresolved'])
      await expect(stats).toContainText(text)
  }
  await button(page,'Line 433').click()
  await expect(page.locator('.acc-total strong')).toHaveText('12 / 12')
  expect(JSON.parse(await download(page,'Download stop pair retest · JSON','holdout26-retest.json'))).toEqual(result)
})

test('verified aliases, direction and Christmas Eve checks survive a live recheck',async({page})=>{
  test.setTimeout(80000)
  for(const [id,kind,decision,clocks] of [
    ['H001',null,'warn',['05:15','06:23']], ['H355',null,'quiet',[]],
    ['H066','distant','warn',['08:38','21:12']],['H091','distant','warn',['10:04','13:04']],
    ['H226','competing','warn',['07:32','07:41','07:44']],
    ['H306','continuation','held',['06:28','06:33','06:34','06:44']],
    ['H337','continuation','held',['23:00','23:04','23:14']],
  ]){
    const c=Object.values(result).flatMap(g=>g.cases||[]).find(c=>c.id===id)
    await page.goto(retest+'&case='+id)
    const evidence=page.locator('.acc-evidence')
    await expect(link(page,'See the first test')).toHaveAttribute('href',base+'&case='+id)
    if(c.mapping){
      await expect(evidence.locator('.acc-note')).toContainText(c.mapping)
      await expect(link(page,'How we checked the stops')).toHaveAttribute('href',/holdout26\/STOPS.md$/)
    }
    const proof=page.locator('[data-proof="'+kind+'"]')
    if(kind)await expect(proof).toBeVisible()
    if(c.distant){
      await expect(proof).toContainText('Christmas Eve')
      await expect(proof).toContainText('Saturday service without night buses')
      await expect(link(page,'Saturday timetable')).toHaveAttribute('href',c.distant.grid)
      await expect(proof).not.toContainText('Sunday')
    }
    if(id==='H337')await expect(proof).toContainText('same minute are listed in stop order')
    for(const time of clocks)await expect(evidence).toContainText(time)
    await link(page,'Recheck this departure').click()
    const live=page.locator('.boarding-result')
    await expect(live).toHaveAttribute('data-decision',decision)
    await expect(live).toHaveAttribute('data-reason',c.reason)
    if(kind)await expect(proof).toBeVisible()
    if(c.mapping)await expect(page.locator('.boarding-identity')).toContainText(c.from+' → '+c.to)
    if(kind==='distant')await expect(live.locator('.boarding-nearby')).toHaveCount(0)
    if(kind==='continuation')await expect(live).not.toContainText('Stay aboard according to the schedule')
  }
})

test('35 unresolved cases carry the exact evidence and do not inherit first-round notes',async({page})=>{
  await page.goto('/?view=quality&lang=en&sample=holdoutweekday')
  await link(page,'Review unresolved retest cases').click()
  await expect(page).toHaveURL(retest+'&review=1')
  const select=page.locator('.desk-tools select'),status=page.locator('.desk-tools [role=status]')
  await expect(status).toHaveText('35 / 35 open')
  await expect(select.locator('optgroup')).toHaveCount(2)
  await expect(select.locator('optgroup[label="Boarding minute · 3"] option')).toHaveCount(3)
  await expect(select.locator('optgroup[label="Trip evidence · 32"] option')).toHaveCount(32)
  for(const [id,clocks] of [['H031',['19:41']],['H032',['19:41']],['H045',['16:20','17:20','18:20','19:20']]]){
    await select.selectOption(id)
    const proof=page.locator('[data-proof=monday]')
    await expect(proof).toContainText('Monday departure absent from archives')
    for(const time of clocks)await expect(proof).toContainText(time)
    await expect(proof.locator('li')).toHaveCount(clocks.length*2)
    await expect(link(page,'Recheck this departure')).toHaveCount(0)
    await expect(link(page,'Explore these schedules')).toBeVisible()
  }
  await select.selectOption('H306')
  const note='The two records share a time but have no explicit in-seat confirmation.'
  await page.locator('.desk-form textarea').fill(note)
  await button(page,'Confirm discrepancy').click()
  await expect(status).toHaveText('34 / 35 open')
  const text=await download(page,'Download review brief','holdout26-retest-review-en.txt')
  expect(text.match(/^H\d{3}(?= · )/gm)).toHaveLength(35)
  for(const value of [note,'Mörrums kyrka','100032000002000002','100032000007000003','19:41','17:20','2027-01-06'])
    expect(text).toContain(value)
  expect(text).not.toContain('undefined')
  const journal=JSON.parse(await download(page,'Back up history','holdout26-retest-review.json'))
  expect(journal.entries).toMatchObject([{caseId:'H306',outcome:'confirmed',evidence:note}])
  await page.goto(base+'&review=1&case=H306')
  await expect(status).toHaveText('89 / 89 open')
  await expect(page.locator('[data-proof=continuation]')).toHaveCount(0)
  await link(page,'See the retest').click()
  await expect(page).toHaveURL(retest+'&case=H306')
  await expect(page.locator('[data-proof=continuation]')).toBeVisible()
})

test('evidence in English and Swedish fits phone widths and keyboard navigation',async({page})=>{
  test.setTimeout(100000)
  for(const [id,kind] of [['H306','continuation'],['H226','competing'],['H045','monday'],['H091','distant']]){
    for(const lang of ['en','sv']){
      const en=lang==='en'
      await page.goto(retest.replace('lang=en','lang='+lang)+'&case='+id)
      const proof=page.locator('[data-proof="'+kind+'"]')
      await expect(proof).toBeVisible()
      await expect(page.locator('.west-rounds a[aria-current]')).toHaveText(en?'Stop pair retest':'Omtest av hållplatspar')
      await page.evaluate(()=>document.fonts.ready)
      for(const width of [320,390,676,981,1280]){
        await page.setViewportSize({width,height:900})
        expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      }
      await page.setViewportSize({width:en?1280:390,height:900})
      if(id==='H306' && process.env.PILOT_PREVIEWS)
        await page.screenshot({path:'examples/Stop-pair-retest-'+lang+'.png',fullPage:true})
      const audit=await new AxeBuilder({page}).include(id==='H306'?'.acc-main':'.boarding-proof')
        .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
      expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
      const first=proof.getByRole('link').first()
      await first.focus()
      await expect(first).toBeFocused()
      await page.keyboard.press('Tab')
      await expect(first).not.toBeFocused()
    }
  }
})
