import {test, expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const demo = '/?view=monitor&lang=en&mode=demo'
const local = '/?view=monitor&lang=en&mode=local'
const storage = 'did-my-bus-move/saved-journeys/v1'
const button = (parent,name)=>parent.getByRole('button',{name,exact:true})
const link = (parent,name)=>parent.getByRole('link',{name,exact:true})
const list = page=>page.locator('#saved-journeys')
const cards = page=>list(page).locator('.saved-journey')
const demoData = page=>page.request.get('/monitor/demo.json').then(response=>response.json())

async function choose(panel,route,from,to,at) {
  const field = name=>panel.getByRole('combobox',{name,exact:true})
  await field('Operator and line').selectOption({label:route+' · Blekingetrafiken'})
  if (route==='150') await field('Service dates').selectOption('2026-12-14/2026-12-14')
  await field('From stop').selectOption({label:from})
  await field('To stop').selectOption({label:to})
  await field('Old departure').selectOption({label:at})
}

async function openCheck(page) {
  const panel = page.locator('.boarding-check')
  await panel.getByRole('button',{name:/^Check a departure/}).click({timeout:20000})
  return panel
}

// Two stops on the same archived trip. Only the intermediate minute changed.
async function saveKungsplan(page) {
  const data = await demoData(page)
  const report = data.events.find(event=>event.report)
  await page.goto('/?view=compare&lang=en&monitor='+report.id+'&mode=demo')
  const panel = await openCheck(page)
  await choose(panel,'150','Karlskrona Kungsplan','Karlskrona centrum','06:42')
  await expect(panel.locator('.boarding-result')).toHaveAttribute('data-decision','warn')
  expect(await page.evaluate(key=>localStorage.getItem(key),storage)).toBeNull()
  await button(panel,'Save journey').press('Enter')
  await expect(button(panel,'Remove saved journey')).toBeVisible()
  return panel
}

test('saved boarding checks survive reload and language changes, with keyboard removal and confirmed clear',async({page})=>{
  test.setTimeout(100000)
  await page.setViewportSize({width:1280,height:940})
  const panel = await saveKungsplan(page)
  await choose(panel,'150','Kallinge torg','Karlskrona centrum','05:45')
  await expect(panel.locator('.boarding-result')).toHaveAttribute('data-decision','quiet')
  await button(panel,'Save journey').press('Space')
  await expect(button(panel,'Remove saved journey')).toBeVisible()
  await link(panel,'View saved journeys').click()
  expect(page.url()).not.toMatch(/Kallinge|Kungsplan|740020510|740023372|06:42/i)
  await expect(cards(page)).toHaveCount(2)
  await page.reload()
  const saved = list(page)
  const moved = cards(page).filter({hasText:'Karlskrona Kungsplan'})
  const same = cards(page).filter({hasText:'Kallinge torg'})
  await expect(moved).toHaveAttribute('data-decision','warn',{timeout:20000})
  await expect(same).toHaveAttribute('data-decision','quiet')
  await expect(saved).toContainText('Archive replay only')
  await expect(moved).toContainText('Monday · 06:42')
  await expect(moved).toContainText('06:41 · 07:42')
  await expect(moved.locator('time')).toHaveAttribute('datetime','2026-12-14')
  for (const [lang,width,title] of [['en',1280,'Saved journeys'],['sv',390,'Sparade resor']]) {
    if (lang==='sv') {
      await button(page,'SV · Svenska').click()
      await page.setViewportSize({width,height:940})
      await expect(moved).toContainText('Tiden finns inte kvar')
      await expect(same).toContainText('Samma tid finns kvar')
    }
    await expect(saved.getByRole('heading',{name:title,level:2})).toBeVisible()
    await page.evaluate(()=>document.fonts.ready)
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    if (process.env.PILOT_PREVIEWS) {
      await page.mouse.move(0,0)
      await saved.screenshot({path:'examples/Saved-'+lang+'.png',animations:'disabled'})
    }
    const audit = await new AxeBuilder({page}).include('#saved-journeys')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
  await button(moved,'Ta bort').press('Enter')
  await expect(cards(page)).toHaveCount(1)
  await expect(saved.getByRole('heading',{level:2})).toBeFocused()
  await button(saved,'Rensa sparade resor').press('Space')
  await button(saved,'Avbryt').press('Enter')
  await expect(same).toBeVisible()
  await button(saved,'Rensa sparade resor').press('Enter')
  await button(saved,'Bekräfta rensning').press('Enter')
  await expect(cards(page)).toHaveCount(0)
  expect(await page.evaluate(key=>localStorage.getItem(key),storage)).toBeNull()
})

test('a late local check withholds the result while the dated demo stays separate',async({page})=>{
  test.setTimeout(80000)
  await page.clock.setFixedTime(new Date('2026-12-11T10:00:00Z'))
  await saveKungsplan(page)
  const data = await demoData(page)
  data.mode='local'
  data.events[0].published=data.events[0].version
  data.intervalMinutes=360
  data.nextCheck='2026-12-11T15:00:00Z'
  await page.route('**/?view=monitor*',async route=>{
    const response = await route.fetch()
    const body = (await response.text()).replace('</head>','<meta name="local-monitor" content="enabled"/></head>')
    await route.fulfill({response,body})
  })
  await page.route('**/monitor/current.json',route=>route.fulfill({json:data}))
  await page.goto(local)
  await expect(list(page)).toContainText('Local monitor')
  await expect(cards(page)).toHaveAttribute('data-decision','warn',{timeout:20000})
  data.retrying=true
  await page.reload()
  await expect(page.locator('.mon-state')).toContainText('Check interrupted')
  await expect(cards(page)).toHaveAttribute('data-decision','held')
  await expect(cards(page)).not.toContainText('06:41')
  delete data.retrying
  data.events[0].published=null
  data.latestPublication='2026-12-11'
  await page.reload()
  await expect(cards(page)).toContainText('waiting for the archive',{timeout:20000})
  await expect(page.locator('.mon-state time')).toHaveCount(0)
  await expect(page.locator('.mon-state')).toContainText('Publication date unavailable')
  delete data.latestPublication
  data.events[1].published='2026-12-11'
  await page.reload()
  await expect(cards(page)).toContainText('waiting for the archive',{timeout:20000})
  await expect(cards(page)).toHaveAttribute('data-decision','held')
  await expect(page.locator('.mon-state')).toContainText('Publication date unavailable')
  await expect(page.locator('.mon-state time')).toHaveAttribute('datetime',data.events[1].checked)
  await expect(cards(page)).not.toContainText('06:41')
  data.events[0].published=data.events[0].version
  data.nextCheck='2026-12-11T09:30:00Z'
  await page.reload()
  await expect(cards(page)).toContainText('out of date',{timeout:20000})
  await expect(cards(page)).toHaveAttribute('data-decision','held')
  await expect(cards(page)).not.toContainText('06:41')
  data.events=data.events.filter(event=>!event.report)
  data.nextCheck='2026-12-11T15:00:00Z'
  await page.reload()
  await expect(cards(page)).toContainText('needs two timetable editions')
  await expect(cards(page)).toHaveAttribute('data-decision','held')
  await page.goto(demo)
  await expect(list(page)).toContainText('Archive replay only')
  await expect(cards(page)).toHaveAttribute('data-decision','warn',{timeout:20000})
})

test('unsupported journeys are held and saving and removing sync across tabs at 320px',async({page,context})=>{
  test.setTimeout(60000)
  await page.setViewportSize({width:320,height:780})
  await page.goto('/?view=compare&sample=city&lang=en')
  const panel = await openCheck(page)
  await choose(panel,'3','Karlskrona centrum','Bastasjö','07:20')
  await expect(panel).toContainText('lines 1, 150 and 600 only')
  const monitor = await context.newPage()
  await monitor.setViewportSize({width:320,height:780})
  await monitor.goto(demo)
  await expect(list(monitor)).toContainText('Choose a departure')
  await button(panel,'Save journey').click()
  await expect(cards(monitor)).toContainText('outside the monitor',{timeout:20000})
  await expect(cards(monitor)).toHaveAttribute('data-decision','held')
  for (const tab of [page,monitor]) {
    expect(await tab.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  }
  await button(panel,'Remove saved journey').click()
  await expect(cards(monitor)).toHaveCount(0)
  await expect(button(panel,'Save journey')).toBeVisible()
  await monitor.close()
})
