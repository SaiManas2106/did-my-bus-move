import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'
import {lagFixture,pending,publication,resolved} from './lagFixture.mjs'

const local='/?view=monitor&mode=local&lang='
async function serve(page,current){
  await page.route('**/?view=monitor*',async route=>{
    const response=await route.fetch()
    const html=(await response.text()).replace('</head>','<meta name="local-monitor" content="enabled"/></head>')
    await route.fulfill({response,body:html})
  })
  await page.route('**/monitor/current.json',route=>route.fulfill({json:current()}))
}

for(const lang of ['en','sv']){
  test('local publication timing, keyboard, Stockholm dates and downloaded evidence · '+lang,async({page})=>{
    test.setTimeout(80000)
    const en=lang==='en'
    const data=lagFixture(pending,{historyPruned:true})
    await serve(page,()=>data)
    await page.setViewportSize({width:en?1280:390,height:900})
    await page.goto(local+lang)
    const panel=page.locator('#publication')
    const summary=page.locator('#publication > summary')
    await expect(summary).toContainText(en?'Publication timing':'Publicering och arkiv')
    await expect(summary).toContainText(en?'Awaiting a match':'Väntar på matchning')
    await expect(panel.locator('.lag-body')).toBeHidden()
    await summary.focus()
    await page.keyboard.press('Enter')
    await expect(panel.locator('.lag-grid dd')).toHaveText(['2','1','2','0'])
    await expect(panel.locator('.lag-stamps')).toContainText(en?'4 h 18 min 40 s':'4 tim 18 min 40 s')
    await expect(panel.locator('.lag-stamps time').first()).toContainText('17:30:00')
    await expect(panel).toContainText(en?'Earlier checks have expired':'Äldre kontroller har tagits bort')
    await expect(panel).toContainText(en?'exact publication and upload times are unknown':'Exakt tid för publicering och uppladdning är okänd')
    await page.keyboard.press('Tab')
    await expect(panel.getByRole('button')).toBeFocused()
    const download=page.waitForEvent('download')
    await page.keyboard.press('Enter')
    const file=await download
    expect(file.suggestedFilename()).toBe('publication-lag.json')
    expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(data.publicationLag)
    const toggle=panel.locator('.lag-history summary')
    await toggle.focus()
    await page.keyboard.press('Space')
    const rows=panel.locator('li')
    await expect(rows).toHaveCount(3)
    await expect(rows.last().locator('time')).toContainText('00:00:00')
    expect(await rows.locator('time').evaluateAll(nodes=>nodes.map(n=>n.dateTime))).toEqual(pending.map(e=>e.checked))
    await page.evaluate(()=>document.fonts.ready)
    for(const width of [320,360,390,675,676,820,900,901,1280]){
      await page.setViewportSize({width,height:840})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true)
    }
    await page.setViewportSize({width:en?1280:390,height:900})
    const scan=await new AxeBuilder({page}).include('#publication')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  })
}

test('drill into exact matches and skipped releases, preserve the publication link and exclude the demo',async({page})=>{
  const data=lagFixture(resolved)
  await serve(page,()=>data)
  await page.setViewportSize({width:320,height:820})
  await page.goto(local+'en#publication')
  const panel=page.locator('#publication')
  await expect(page.locator('#publication > summary')).toBeInViewport()
  await expect(panel.locator('.lag-edition')).toContainText('Newer file accepted')
  await expect(panel.locator('.lag-stamps')).not.toContainText('First signal to matching file')
  await panel.getByRole('combobox').selectOption(publication)
  await expect(panel.locator('.lag-edition')).toContainText('Matched')
  await expect(panel.locator('.lag-stamps')).toContainText('8 h 30 min')
  await expect(panel.locator('.lag-grid dd')).toHaveText(['2','3','4','1'])
  await page.getByRole('button',{name:'Svenska'}).click()
  await expect(panel.locator('.lag-edition')).toContainText('Matchad')
  expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true)
  await expect(page).toHaveURL(/#publication$/)
  await page.reload()
  await expect(panel.locator('.lag-body')).toBeVisible()
  await page.goto('/?view=monitor&mode=demo&lang=en#publication')
  await expect(page.locator('.mon-state')).toBeVisible()
  await expect(panel).toHaveCount(0)
})

test('inconsistent optional evidence disables its download while preserving local checks and holds',async({page})=>{
  const data=lagFixture(pending.slice(0,2))
  data.publicationLag.editions[0].outcome='accepted'
  await serve(page,()=>data)
  await page.goto(local+'en#publication')
  await expect(page.locator('#publication')).toContainText('does not match')
  await expect(page.locator('#publication button')).toHaveCount(0)
  await expect(page.locator('.mon-state')).toContainText('waiting for the archive')
  await expect(page.locator('.mon-timeline button')).toHaveCount(2)
  delete data.publicationLag
  await page.reload()
  await expect(page.locator('.mon-state')).toContainText('waiting for the archive')
  await expect(page.locator('#publication')).toHaveCount(0)
})
