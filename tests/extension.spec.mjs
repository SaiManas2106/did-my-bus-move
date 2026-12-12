import {test,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
import AxeBuilder from '@axe-core/playwright'

const study='/?view=accuracy&lang=en&study=latest'
const button=(page,name)=>page.getByRole('button',{name})
const link=(page,name)=>page.getByRole('link',{name,exact:true})
const article=page=>page.getByRole('article')

test('a frozen regional failure links to its retest without changing the original result',async({page})=>{
  await page.goto('/?view=accuracy&lang=en&case=V07')
  await expect(page.locator('.acc-total')).toContainText('5 / 16')
  await link(page,'See the retest').click()
  await expect(page.locator('.acc-total')).toContainText('15 / 16')
  await expect(article(page)).toContainText('R07')
  await expect(article(page)).toContainText('Hasslö Horn kyrka → Hasslö Näsvägen')
  await link(page,'See the first test').click()
  await expect(article(page)).toContainText('Unavailable')
  await expect(article(page)).toContainText('V07')
})

test('verified names survive a date-specific rename and preserve PDF sources per town',async({page})=>{
  await page.goto('/?view=accuracy&lang=en')
  await link(page,'New tests').click()
  await expect(page).toHaveURL(study)
  await expect(page.locator('.acc-total')).toContainText('0 / 25')
  await expect(page.locator('.acc-breakdown dd')).toHaveText(['0','0','0','12','0','0','0','13'])
  await expect(article(page).getByRole('link',{name:/Open timetable/}).first()).toHaveAttribute('href',/03karlshamn_1_.*#page=3$/)
  await link(page,'See the retest').click()
  await expect(page.locator('.acc-total')).toContainText('7 / 25')
  await expect(article(page)).toContainText('S01')
  await expect(article(page)).toContainText('Karlshamn station / Karlshamn Resecentrum')
  await link(page,'Recheck this departure').click()
  const check=page.locator('.boarding-check')
  await expect(check.locator('.boarding-result')).toHaveAttribute('data-decision','warn')
  await expect(check.getByLabel('From stop',{exact:true})).toHaveValue('Svängsta centrum')
  await check.locator('.boarding-identity summary').click()
  await expect(check.locator('.boarding-identity')).toContainText('740000197 → 740000073')
  await expect(check.locator('.boarding-identity')).toContainText('Karlshamns resecentrum')
})

test('new tests export separate groups and show unresolved cases in both languages', async({page})=>{
  test.setTimeout(80000)
  await page.goto(study)
  await button(page,/Karlshamn · Retest/).click()
  await page.getByRole('searchbox').fill('S07')
  await expect(article(page)).toContainText('Stora vägen')
  const download=page.waitForEvent('download')
  await button(page,/Download the new tests/).click()
  const file=await download
  const report=JSON.parse(await readFile(await file.path(),'utf8'))
  const recorded=async name=>JSON.parse(await readFile(new URL('../validation/extension/'+name+'.json',import.meta.url),'utf8'))
  const frozen=await recorded('result')
  expect(report).toEqual({format:'boarding-followup/2',firstTown:frozen.karlshamn,regional:frozen.regional,stations:await recorded('reconciled')})
  for (const [lang,width] of [['en',1280],['sv',390]]) {
    if(lang==='sv') await button(page,/Svenska/).click()
    await page.setViewportSize({width,height:900})
    await page.evaluate(()=>document.fonts.ready)
    if(process.env.PILOT_PREVIEWS) {
      await page.mouse.move(0,0)
      await page.screenshot({path:'examples/Stations-'+lang+'.png',fullPage:true})
    }
    await expect(article(page)).toContainText(lang==='en'?'Held for review':'För granskning')
    const result=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(result.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    for (const w of [320,360,390,676,820,960,1280]) {
      await page.setViewportSize({width:w,height:820})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(w)
    }
  }
})

test('an explicit in-seat link is visible for both editions, an unsupported link rejects the file',async({page})=>{
  const date='2026-12-14'
  const scope={agency:'Blekingetrafiken',route:'5',oldDate:date,newDate:date}
  function row(id,a,b,t,labels) {
    const [from,to]=labels
    const trip={agency:scope.agency,id,from,to,time:t,arrival:t+600,direction:'0',headsign:to,
      stopIds:[a,b],calls:[[from,t,t,true,false,true],[to,t+600,t+600,false,true,true]]}
    return {...scope,kind:'unchanged',reason:'same_stops',before:trip,after:trip,alternatives:[]}
  }
  const data={format:'did-my-bus-move/1',source:'synthetic',board:null,pairs:[[date,date]],hashes:['a'.repeat(64),'b'.repeat(64)],
    quality:{versions:[null,null],coverage:[[null,null],[null,null]],cases:[]},
    through:['before','after'].map(side=>({...scope,side,stopId:'x',incoming:'a',outgoing:'b'})),
    rows:[row('a','s','x',25200,['Start','Junction']),row('b','x','t',25920,['Junction','End'])],counts:{unchanged:2}}
  // Make a delayed archive response race against an immediate local upload.
  let release
  const gate=new Promise(resolve=>{release=resolve})
  const archive=page.waitForRequest('**/comparisons/revision.json')
  await page.route('**/comparisons/revision.json',async route=>{
    await gate
    await route.continue()
  })
  await page.goto('/?view=compare&lang=en')
  await archive
  const upload=()=>page.locator('input[type=file]').setInputFiles({name:'schedule.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(data))})
  const input=page.getByRole('combobox',{name:'Choose a comparison'})
  const delayed=page.waitForResponse('**/comparisons/revision.json')
  try {
    await upload()
    await expect(input).toHaveValue('file')
  } finally { release() }
  await (await delayed).finished()
  await button(page,/Check a departure/).click()
  await page.getByLabel('To stop',{exact:true}).selectOption('End')
  const result=page.locator('.boarding-result')
  await expect(result).toHaveAttribute('data-decision','quiet')
  await expect(result.locator('.boarding-split')).toHaveCount(2)
  await expect(result).toContainText('Junction · 07:10 → 07:12')
  await expect(result).toContainText('Stay aboard according to the schedule')
  await expect(input).toHaveValue('file')
  data.through[0].stopId='wrong'
  await upload()
  await expect(page.getByRole('alert')).toContainText('could not be opened')
  await expect(result).toHaveCount(0)
})
