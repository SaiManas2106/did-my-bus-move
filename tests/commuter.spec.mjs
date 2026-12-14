import {test, expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

test.beforeEach(async({page})=>{
  await page.clock.setFixedTime(new Date('2026-12-12T10:00:00Z'))
})

test('one route and one day identify a boarding in either order and in both languages', async({page})=>{
  for (const [lang,day,name,clock,first,date] of [
    ['en','Wed 16 Dec 2026','Bus 600','05:28','Mon 14 Dec','2026-12-16#600-ronneby'],
    ['sv','sön 20 dec 2026','Buss 150','06:00','lör 19 dec','2026-12-20#150-kallinge']
  ]) {
    await page.setViewportSize({width:390,height:844})
    await page.goto('/?lang='+lang)
    const choice=page.getByRole('radio',{name:day,exact:true})
    const bus=page.getByRole('button',{name,exact:true})
    if(lang==='en') await bus.click()
    await choice.check()
    if(lang==='sv') await bus.click()
    await expect(page).toHaveURL('/?lang='+lang+'&date='+date)
    await expect(choice).toBeChecked()
    const result=page.getByRole('article')
    await expect(result).toHaveCount(1)
    await expect(result.locator('.times strong')).toHaveText(clock)
    await expect(result).toContainText(first)
    await expect(result).toContainText(day)
    await expect(result.locator('.times strong')).toBeInViewport()
    await page.reload()
    await expect(choice).toBeChecked()
    await expect(bus).toHaveAttribute('aria-pressed','true')
    await page.evaluate(()=>document.fonts.ready)
    for(const width of [320,360,361,390,675,676,740,760,768,820,821,945,946,1190,1280]){
      await page.setViewportSize({width,height:844})
      await expect(page.locator('.monitor-link')).toHaveAccessibleName(width<=740||width>1190
        ? (lang==='en'?'Timetable monitor':'Tidtabellsbevakning') : (lang==='en'?'Monitor':'Bevakning'))
      expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'layout at '+width).toBe(true)
      expect(await page.locator('.pilot-header').evaluate(el=>el.offsetHeight<=74),'single header row at '+width).toBe(true)
      expect(await result.locator('.stops > div').evaluateAll(nodes=>nodes.every(el=>el.clientHeight<=54)),
        'readable stop names at '+width).toBe(true)
      expect(await page.locator('.travel-week label').evaluateAll(nodes=>nodes.length===8 && nodes.every(n=>
        n.clientWidth>=32 && n.clientHeight>=44 && n.scrollWidth<=n.clientWidth
      )),'visible dates at '+width).toBe(true)
      expect(await result.locator('.times').evaluate(el=>el.scrollWidth<=el.clientWidth),'time at '+width).toBe(true)
    }
  }
})

test('a mismatched day keeps the requested date until a rider chooses another verified date',async({page})=>{
  await page.goto('/?lang=en&date=2026-12-16#150-kallinge')
  await expect(page.getByRole('article')).toHaveCount(0)
  await expect(page.getByRole('status')).toContainText('No match in pilot')
  await expect(page.getByRole('radio',{name:'Wed 16 Dec 2026'})).toBeChecked()
  await expect(page.locator('.empty')).toContainText('Saturdays and Sundays')
  await page.getByRole('button',{name:'Show Sat 19 Dec'}).click()
  await expect(page).toHaveURL('/?lang=en&date=2026-12-19#150-kallinge')
  await expect(page.getByRole('article')).toContainText('8 min earlier')
  await page.goBack()
  await expect(page.getByRole('article')).toHaveCount(0)
  await page.goto('/?lang=sv&date=2026-12-20#600-ronneby')
  await page.getByRole('button',{name:'Visa fre 18 dec'}).click()
  await expect(page.getByRole('article')).toContainText('05:28')
  for(const query of ['date=bad#600-ronneby','date=2026-12-16#missing']){
    await page.goto('/?lang=en&'+query)
    await expect(page.locator('.empty')).toBeVisible()
    await expect(page.getByRole('button',{name:/^Show /})).toHaveCount(0)
    await expect(page.getByRole('article')).toHaveCount(0)
  }
})

test('the travel week supports arrow keys, whole-week reset and secondary tools',async({page})=>{
  await page.goto('/?lang=en#150-kallinge')
  const week=page.getByRole('radio',{name:/All days/})
  await week.focus()
  await page.keyboard.press('ArrowRight')
  const monday=page.getByRole('radio',{name:'Mon 14 Dec 2026'})
  await expect(monday).toBeChecked()
  await expect(monday).toBeFocused()
  await expect(page.getByRole('article')).toHaveCount(0)
  const scan=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
  expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  await monday.focus()
  await page.keyboard.press('ArrowLeft')
  await expect(week).toBeChecked()
  await expect(page).toHaveURL('/?lang=en#150-kallinge')
  await expect(page.getByRole('article')).toHaveCount(1)
  await page.getByRole('button',{name:'Svenska'}).click()
  const tools=page.getByRole('navigation',{name:'Tidtabellsverktyg och underlag'})
  await expect(tools.getByRole('link')).toHaveCount(4)
  for(const view of ['compare','quality','accuracy','demo']) await expect(tools.locator('[href="/?view='+view+'&lang=sv"]')).toBeVisible()
})
