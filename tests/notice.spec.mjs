import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {exampleJourney} from '../src/notice.ts'
import {storageKey} from '../src/savedJourneys.ts'

const demo='/?view=monitor&lang=en&mode=demo'
const local='/?view=monitor&lang=en&mode=local'
const panel=page=>page.locator('.notice-preview')
const control=(page,name)=>panel(page).getByRole('button',{name,exact:true})

test('the archive alert simulation starts from a real stop and never sends or saves anything',async({page})=>{
  test.setTimeout(80000)
  const outbound=[]
  page.on('request',req=>{
    if(req.method()!=='GET'||!req.url().startsWith('http://127.0.0.1:4175/')) outbound.push(req.url())
  })
  await page.addInitScript(()=>{
    window.noticeAttempts=0
    Object.defineProperty(window,'Notification',{value:class {
      constructor(){window.noticeAttempts++}
      static requestPermission(){window.noticeAttempts++}
    }})
  })
  await page.goto(demo)
  const box=panel(page)
  const copy=box.locator('.notice-copy')
  await expect(box.locator('summary')).toContainText('Delivery off',{timeout:20000})
  await expect(copy).toBeHidden()
  await box.locator('summary').press('Enter')
  await expect(copy).toContainText('06:42')
  await expect(copy).toContainText('Karlskrona Kungsplan → Karlskrona centrum')
  await expect(copy.locator('.notice-options strong')).toHaveText(['06:41','07:42'])
  await expect(copy.locator('small')).toContainText('14 Dec 2026 · 06:41')
  for(const [name,state] of [['Repeat check','duplicate'],['Repeat check','duplicate'],
    ['Restore old time','cancelled'],['Hold the file','blocked'],['Jump to expiry','expired'],['Simulate removal','removed']]){
    await control(page,name).click()
    await expect(box).toHaveAttribute('data-state',state)
    await expect(copy).toHaveCount(state==='duplicate'?1:0)
    await expect(box.getByRole('status')).not.toBeEmpty()
  }
  await control(page,'Reset example').click()
  await expect(copy).toBeVisible()
  await expect(box).toHaveAttribute('data-state','new')
  for (const [lang,width] of [['en',1280],['sv',390]]) {
    if(lang==='sv') await page.getByRole('button',{name:'SV · Svenska'}).click()
    await page.setViewportSize({width,height:900})
    await page.evaluate(()=>document.fonts.ready)
    await expect(box.locator('summary')).toContainText(lang==='en'?'Try an alert':'Prova en avisering')
    await expect(copy).toBeVisible()
    await page.mouse.move(0,0)
    if(process.env.PILOT_PREVIEWS) await box.screenshot({path:'examples/Notice-'+lang+'.png',animations:'disabled'})
    const scan=await new AxeBuilder({page}).include('.notice-preview')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    await page.setViewportSize({width:320,height:820})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  }
  await control(page,'Återställ tiden').click()
  await expect(box.getByRole('status')).toContainText('tidigare tiden')
  await page.locator('.mon-timeline button').last().click()
  await expect(box).toHaveCount(0)
  expect(await page.evaluate(()=>[window.noticeAttempts,localStorage.length,sessionStorage.length])).toEqual([0,0,0])
  expect(outbound).toEqual([])
  await page.goto(demo+'#preview')
  await page.reload()
  await expect(copy).toBeVisible({timeout:20000})
})

async function localMonitor(page) {
  const data=await page.request.get('/monitor/demo.json').then(r=>r.json())
  data.mode='local'
  data.intervalMinutes=360
  data.nextCheck='2026-12-14T08:30:00Z'
  data.events[0].checked='2026-12-14T05:30:00Z'
  data.events[0].published=data.events[0].version
  await page.addInitScript(({key,journey})=>localStorage.setItem(key,JSON.stringify([journey])),
    {key:storageKey,journey:exampleJourney})
  await page.route('**/?view=monitor*',async route=>{
    const response=await route.fetch()
    const body=(await response.text()).replace('</head>','<meta name="local-monitor" content="enabled"/></head>')
    await route.fulfill({response,body})
  })
  await page.route('**/monitor/current.json',route=>route.fulfill({json:data}))
  return data
}

test('the local preview expires at the earliest listed departure even before a new poll',async({page})=>{
  await page.clock.install({time:new Date('2026-12-14T05:40:45Z')})
  await page.clock.pauseAt(new Date('2026-12-14T05:40:55Z'))
  await localMonitor(page)
  await page.goto(local)
  const box=panel(page)
  await box.locator('summary').click({timeout:20000})
  await expect(box).toContainText('Local preview')
  await expect(box.locator('button')).toHaveCount(0)
  await expect(box).toContainText('06:41')
  await page.clock.fastForward(5100)
  await expect(box).toHaveCount(0)
  await expect(page.locator('.saved-journey')).toContainText('preview has expired')
  await expect(page.locator('.saved-journey')).not.toContainText('06:41')
  await page.reload()
  await expect(page.locator('.saved-journey')).toContainText('preview has expired')
})

test('a later unverified file removes the local draft and unsaving leaves no example in local mode',async({page})=>{
  await page.clock.setFixedTime(new Date('2026-12-14T05:35:00Z'))
  const data=await localMonitor(page)
  await page.goto(local)
  await expect(panel(page)).toHaveCount(1,{timeout:20000})
  data.events[0].published='2026-12-11'
  await page.reload()
  await expect(page.locator('.saved-journey')).toContainText('waiting for the archive',{timeout:20000})
  await expect(panel(page)).toHaveCount(0)
  data.events[0].published='2026-12-10'
  await page.reload()
  await expect(panel(page)).toHaveCount(1,{timeout:20000})
  await page.getByRole('button',{name:'Remove',exact:true}).click()
  await expect(panel(page)).toHaveCount(0)
  expect(await page.evaluate(key=>localStorage.getItem(key),storageKey)).toBeNull()
})

test('a late poll cannot extend the preview even when its expiry is later',async({page})=>{
  await page.clock.install({time:new Date('2026-12-14T05:33:40Z')})
  await page.clock.pauseAt(new Date('2026-12-14T05:33:55Z'))
  const data=await localMonitor(page)
  data.nextCheck='2026-12-14T05:33:00Z'
  await page.goto(local)
  await expect(panel(page)).toHaveCount(1,{timeout:20000})
  await page.clock.fastForward(5100)
  await expect(panel(page)).toHaveCount(0)
  await expect(page.locator('.saved-journey')).toContainText('out of date')
})

test('a late poll during the first render withdraws the preview without another clock tick',async({page})=>{
  await page.clock.install({time:new Date('2026-12-14T05:33:40Z')})
  await page.clock.pauseAt(new Date('2026-12-14T05:33:55Z'))
  const data=await localMonitor(page)
  data.nextCheck='2026-12-14T05:33:00Z'
  // Make the first clock read after DOM insertion cross the cutoff.
  // Leave the browser timers frozen so a delayed callback cannot mask it.
  await page.addInitScript(()=>{
    const read=Date.now.bind(Date)
    let crossed=false
    Date.now=()=>{
      if (!crossed && document.querySelector('.notice-preview')) crossed=true
      return read()+(crossed?5100:0)
    }
  })
  await page.goto(local)
  const card=page.locator('.saved-journey')
  await expect(card).toContainText('out of date')
  await expect(card).toHaveAttribute('data-decision','held')
  await expect(panel(page)).toHaveCount(0)
  await expect(card).not.toContainText('06:41')
})

test('an early timer still closes a late poll at the first invalid millisecond',async({page})=>{
  await page.clock.install({time:new Date('2026-12-14T05:33:40Z')})
  await page.clock.pauseAt(new Date('2026-12-14T05:33:55Z'))
  const data=await localMonitor(page)
  data.nextCheck='2026-12-14T05:33:00Z'
  await page.addInitScript(()=>{
    const schedule=window.setTimeout.bind(window)
    window.setTimeout=(fn,ms,...args)=>schedule(fn,ms===5001?5000:ms,...args)
  })
  await page.goto(local)
  await expect(panel(page)).toHaveCount(1,{timeout:20000})
  await page.clock.runFor(5000)
  await expect(panel(page)).toHaveCount(1)
  await page.clock.runFor(1)
  await expect(panel(page)).toHaveCount(0)
  await expect(page.locator('.saved-journey')).toContainText('out of date')
})

test('repeated local checks preserve one preview while a hold withdraws it without reloading',async({page})=>{
  await page.clock.install({time:new Date('2026-12-14T05:33:40Z')})
  await page.clock.pauseAt(new Date('2026-12-14T05:33:55Z'))
  const data=await localMonitor(page)
  await page.goto(local)
  await panel(page).locator('summary').click({timeout:20000})
  const card=page.locator('.saved-journey')
  await page.clock.fastForward(31000)
  await expect(card).toHaveAttribute('data-preview','duplicate')
  await expect(panel(page)).toHaveCount(1)
  await expect(panel(page).locator('.notice-copy')).toBeVisible()
  data.retrying=true
  await page.clock.fastForward(31000)
  await expect(card).toHaveAttribute('data-preview','blocked')
  await expect(panel(page)).toHaveCount(0)
})
