import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const replay='/?view=monitor&lang=en&mode=demo'
const local='/?view=monitor&lang=en&mode=local'
const link=(page,name)=>page.getByRole('link',{name,exact:true})
const example=page=>page.request.get('/monitor/demo.json').then(res=>res.json())
const readable=page=>page.locator('.mon-samples .mon-shift').first()

test('archive replay separates release checks from service dates and opens the exact source report',async({page})=>{
  test.setTimeout(65000)
  await page.goto('/?lang=en')
  await link(page,'Timetable monitor').click()
  await expect(page.locator('.mon-overview')).toContainText('Same file')
  await expect(page.locator('.mon-timeline button')).toHaveCount(3)
  await expect(page.locator('.mon-stats strong')).toHaveText(['105','1161','0','12'],{timeout:15000})
  const entry = readable(page)
  for(const field of ['Karlskrona Kungsplan','06:42','06:41']) await expect(entry).toContainText(field)
  await page.getByLabel('Filter details by route').selectOption('150')
  await expect(entry).toContainText('150')
  await page.getByRole('button',{name:/Show more/}).click()
  await expect(page.locator('.mon-samples .mon-shift')).toHaveCount(14)
  await page.locator('.stop-changes summary').click()
  await expect(page.locator('.stop-totals')).toContainText('51 earlier · 54 later')
  await page.getByLabel('Choose a stop').selectOption('740031887')
  await expect(page.locator('.stop-totals')).toContainText('0 earlier · 36 later')
  await page.getByLabel('Choose a day').selectOption({index:1})
  await expect(page.locator('.stop-totals')).not.toContainText('36 later')
  await page.getByRole('button',{name:/Baseline saved/}).click()
  await expect(page.locator('.mon-stats')).toHaveCount(0)
  await page.getByRole('button',{name:/Same file/}).click()
  await expect(page.locator('.mon-detail')).toContainText('No new comparison')
  await page.getByRole('button',{name:/New version/}).click()
  await link(page,'Quality review').click()
  const check=(await example(page)).events.find(e=>e.report)
  expect(page.url()).toContain('monitor='+check.id)
  await expect(page.locator('.qa-count')).toContainText('0 / 2',{timeout:15000})
  await page.getByRole('button',{name:'Compare schedules'}).click()
  await expect(page.getByRole('status')).toContainText('105 records')
  await page.reload()
  await expect(page.getByRole('status')).toContainText('105 records',{timeout:15000})
  await page.getByRole('button',{name:'Svenska'}).click()
  await expect(page.getByLabel('Välj jämförelse')).toContainText('Arkivexempel')
  expect(page.url()).toContain('monitor='+check.id)
  await page.getByLabel('Välj jämförelse').selectOption('revision')
  await expect(page.locator('details').first()).toBeVisible()
  expect(page.url()).not.toContain('monitor=')
})

test('no running monitor means no claims of active checks and no requests to external feeds',async({page})=>{
  const external=[]
  page.on('request',req=>{if(!req.url().startsWith('http://127.0.0.1:4175/')) external.push(req.url())})
  await page.goto(local)
  await expect(page.getByText('No local monitor connection')).toBeVisible()
  await expect(page.locator('.mon-setup code')).toContainText('npm run monitor')
  await expect(page.locator('.mon-overview')).toHaveCount(0)
  expect(external).toEqual([])
})

test('polling reports publication lag and outages without downloading an unchanged report twice', async({page})=>{
  test.setTimeout(65000)
  const data=await example(page)
  data.mode='local'
  data.intervalMinutes=360
  data.nextCheck='2026-12-11T15:00:00Z'
  data.events[0].published='2026-12-11'
  await page.clock.install({time:new Date('2026-12-11T10:00:00Z')})
  await page.route('**/?view=monitor*',async route=>{
    const response=await route.fetch()
    const html=(await response.text()).replace('</head>','<meta name="local-monitor" content="enabled"/></head>')
    await route.fulfill({response,body:html})
  })
  let checks=0, reports=0
  await page.route('**/monitor/current.json',route=>{
    checks++
    return checks>=3 ? route.fulfill({status:503,body:'Unavailable'}) : route.fulfill({json:data})
  })
  page.on('request',r=>{if(r.url().includes('/monitor/reports/')) reports++})
  await page.goto(local)
  await expect(page.locator('.mon-state')).toContainText('waiting for the archive')
  await expect(page.locator('.mon-state time')).toHaveAttribute('datetime',data.events[0].checked)
  await expect(page.locator('.mon-state')).toContainText('Automatic checks on')
  await expect(readable(page)).toBeVisible({timeout:15000})
  await page.clock.fastForward(31000)
  await expect.poll(()=>checks).toBe(2)
  await expect(readable(page)).toBeVisible()
  await page.clock.fastForward(31000)
  await expect(page.getByRole('alert')).toContainText('No local monitor connection')
  await expect(page.locator('.mon-stats')).toHaveCount(0)
  expect(reports).toBe(1)
})

test('invalid event IDs and mismatched input hashes fail closed in both views',async({page})=>{
  test.setTimeout(45000)
  const data=await example(page)
  const entry=data.events.find(e=>e.report)
  entry.inputs[0]='c'.repeat(64)
  await page.route('**/monitor/demo.json',r=>r.fulfill({json:data}))
  await page.goto(replay)
  await expect(page.getByRole('alert')).toContainText('Could not validate',{timeout:15000})
  await expect(page.locator('.mon-stats')).toHaveCount(0)
  for(const id of [entry.id,'..%2Finvalid']) {
    await page.goto('/?view=quality&lang=en&monitor='+id+'&mode=demo')
    await expect(page.getByRole('alert')).toContainText('could not be opened',{timeout:15000})
    await expect(page.locator('.qa-detail')).toHaveCount(0)
  }
})

test('desktop and mobile monitor support keyboard browsing in both languages', async({page})=>{
  test.setTimeout(120000)
  for(const [lang,width] of [['en',1360],['sv',390]]) {
    await page.setViewportSize({width,height:900})
    await page.goto('/?view=monitor&mode=demo&lang='+lang)
    await expect(readable(page)).toBeVisible({timeout:15000})
    await page.evaluate(()=>document.fonts.ready)
    if(process.env.PILOT_PREVIEWS) await page.screenshot({path:'examples/Monitor-'+lang+'.png',fullPage:true})
    const first = page.locator('.mon-expand summary').first()
    await first.focus()
    await page.keyboard.press('Enter')
    await expect(page.locator('.mon-line')).toHaveCount(3)
    await page.locator('.stop-changes summary').click()
    const result = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(result.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    for(const w of [320,390,768,1024,1360]) {
      await page.setViewportSize({width:w,height:820})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(w)
    }
  }
})
