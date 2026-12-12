import {test, expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
import AxeBuilder from '@axe-core/playwright'

const caseUrl='/?view=accuracy&study=latest&lang=en&case='
const panel=page=>page.locator('.ordinary-connections')

test('a later connection stays separate from a through ride and the original score',async({page})=>{
  await page.goto(caseUrl+'S07')
  const box=panel(page)
  const toggle=page.locator('.ordinary-connections>summary')
  await toggle.focus()
  await page.keyboard.press('Enter')
  await expect(box).toContainText('Stora vägen')
  await expect(box).toContainText('at least 5 min')
  await expect(box).toContainText('Regional times are approximate')
  const options=box.locator('.connection-plan')
  await expect(options).toHaveCount(3)
  await expect(options.nth(1).locator('b')).toHaveText(['07:23 → 07:50','30 min','08:20 → 08:24'])
  await options.nth(1).locator('summary').click()
  await expect(options.nth(1).locator('code')).toHaveText('100031000012000001 / 100031000015000001')
  await expect(options.nth(1)).toContainText('9022010003032001')
  await options.last().locator('summary').focus()
  await page.keyboard.press('Tab')
  await expect(box.getByRole('link',{name:'How we checked the transfers'})).toBeFocused()
  await page.keyboard.press('Shift+Tab')
  await expect(options.last().locator('summary')).toBeFocused()
  await expect(page.getByRole('article').locator('.acc-chip')).toHaveText('Held for review')
  await expect(page.locator('.acc-total')).toContainText('7 / 25')
  const pending=page.waitForEvent('download')
  await page.getByRole('button',{name:'Ordinary transfers · JSON'}).click()
  const file=await pending
  expect(file.suggestedFilename()).toBe('ordinary-connections.json')
  const saved=JSON.parse(await readFile(await file.path(),'utf8'))
  expect(saved).toEqual(JSON.parse(await readFile(new URL('../validation/continuity/connections.json',import.meta.url),'utf8')))
  expect(Object.values(saved.cases).flat()).toHaveLength(28)
  await page.goto(caseUrl+'S22')
  await toggle.click()
  await expect(options).toHaveCount(1)
  await expect(options.locator('b')).toHaveText(['14:56 → 15:29','13 min','15:42 → 15:47'])
  await page.goto(caseUrl+'S25')
  await expect(box).toHaveCount(0)
})

test('cross-line connection explains tight timing and remains accessible on a phone',async({page})=>{
  await page.goto(caseUrl+'S16')
  const box=panel(page)
  await page.locator('.ordinary-connections>summary').click()
  await box.locator('.connection-plan summary').click()
  for (const [lang,width] of [['en',1280],['sv',390]]) {
    if(lang==='sv') await page.getByRole('button',{name:/Svenska/}).click()
    await page.setViewportSize({width,height:900})
    await page.evaluate(()=>document.fonts.ready)
    await expect(box.locator('code')).toBeVisible()
    await expect(box.locator('b')).toHaveText(['15:04 → 15:27','5 min','15:32 → 15:42'])
    await expect(box).toContainText(lang==='en'?'no time beyond the minimum':'Ingen marginal')
    await expect(box).toContainText('9022010003007001')
    if(process.env.PILOT_PREVIEWS) {
      await page.mouse.move(0,0)
      await page.locator('.other-evidence').screenshot({path:'examples/Connections-'+lang+'.png'})
    }
    const axe=await new AxeBuilder({page}).include('.other-evidence')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(axe.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    for (const w of [320,390,676,1280]) {
      await page.setViewportSize({width:w,height:820})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(w)
    }
  }
})

test('a three-record journey shows each in-seat boundary, and holds when the last link is absent',async({page})=>{
  const date='2026-12-14'
  const scope={agency:'Blekingetrafiken',route:'5',oldDate:date,newDate:date}
  const names=['Start','First','Second','End']
  const rows=['a','b','c'].map((id,i)=>{
    const from=names[i],to=names[i+1],time=25200+i*720,arrival=time+600
    const trip={agency:scope.agency,id,from,to,time,arrival,direction:'0',headsign:to,
      stopIds:[from,to],calls:[[from,time,time,true,false,true],[to,arrival,arrival,false,true,true]]}
    return {...scope,kind:'unchanged',reason:'same_stops',before:trip,after:trip,alternatives:[]}
  })
  const data={format:'did-my-bus-move/1',source:'synthetic',board:null,pairs:[[date,date]],hashes:['a'.repeat(64),'b'.repeat(64)],
    quality:{versions:[null,null],coverage:[[null,null],[null,null]],cases:[]},rows,counts:{unchanged:3},
    through:['before','after'].flatMap(side=>[
      {...scope,side,stopId:'Second',incoming:'b',outgoing:'c'},
      {...scope,side,stopId:'First',incoming:'a',outgoing:'b'}])}
  const open=async()=>{
    await page.goto('/?view=compare&lang=en')
    await page.locator('input[type=file]').setInputFiles({name:'schedule.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(data))})
    await expect(page.getByRole('combobox',{name:'Choose a comparison'})).toHaveValue('file')
    await page.getByRole('button',{name:/Check a departure/}).click()
    await page.getByLabel('To stop',{exact:true}).selectOption('End')
  }
  await open()
  const result=page.locator('.boarding-result')
  await expect(result).toHaveAttribute('data-decision','quiet')
  await expect(result.locator('.boarding-split')).toHaveCount(4)
  await expect(result.locator('.boarding-split span')).toHaveText([
    'First · 07:10 → 07:12','Second · 07:22 → 07:24','First · 07:10 → 07:12','Second · 07:22 → 07:24'])
  data.through.splice(2,1)
  await open()
  await expect(result).toHaveAttribute('data-decision','held')
  await expect(result).not.toContainText('Stay aboard according to the schedule')
  await expect(page.locator('.saved-toggle')).toHaveCount(0)
})
