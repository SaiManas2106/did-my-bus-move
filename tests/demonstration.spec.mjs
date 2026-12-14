import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'
import {weekFixture} from './transitionFixture.mjs'

const review=JSON.parse(await readFile('validation/holiday26/decisions.json','utf8'))
const url=(step,lang='en',id='')=>'/?view=demo&lang='+lang+'&step='+step+(id?'&case='+id:'')
const main=page=>page.locator('.showcase')

test('a date-specific journey leads to two verified outcomes and failed rechecks clear old answers',async({page})=>{
  test.setTimeout(80000)
  const outbound=[]
  page.on('request',req=>{if(!req.url().startsWith('http://127.0.0.1:4175/')||req.method()!=='GET')outbound.push(req.url())})
  await page.goto('/?lang=en')
  await page.getByRole('link',{name:'Guided demo'}).click()
  const stage=main(page)
  await expect(stage.locator('[data-date]')).toContainText('06:00')
  await stage.getByRole('button',{name:'Mon 14 Dec'}).click()
  await expect(stage.locator('[data-date]')).toContainText('No warning')
  await expect(stage.locator('[data-date]')).not.toContainText('06:00')
  await stage.getByRole('button',{name:'Sun 20 Dec'}).click()
  await expect(stage.locator('[data-date] a')).toHaveAttribute('href','/?lang=en&date=2026-12-20#150-kallinge')
  await stage.locator('.show-next').click()
  const result=stage.locator('[data-decision]')
  await expect(result).toHaveAttribute('data-decision','warn')
  await stage.getByRole('button',{name:'07:51'}).click()
  await expect(result).toHaveAttribute('data-decision','quiet')
  await expect(stage.locator('.show-more')).toHaveAttribute('href',/case=X026$/)
  await page.route('**/comparisons/holidayronneby.json',r=>r.abort(),{times:1})
  await stage.getByRole('button',{name:'06:51'}).click()
  await expect(result).toHaveAttribute('data-decision','failed')
  await expect(result).not.toContainText('No warning')
  await stage.getByRole('button',{name:'Try again'}).click()
  await expect(result).toHaveAttribute('data-decision','warn')
  await stage.locator('.show-next').click()
  await expect(stage.locator('[data-review]')).toHaveAttribute('data-review','X126')
  await stage.locator('.show-next').click()
  await expect(stage).toContainText('Start the local monitor')
  expect(outbound).toEqual([])
})

test('the 70 dated comparisons stay separate from the original test and export only public facts',async({page})=>{
  test.setTimeout(80000)
  for(const id of ['X126','X139','X259','X262','X281','X011','X024','X138']){
    await page.goto(url('review','en',id))
    const row=review.cases.find(c=>c.id===id)
    const evidence=page.locator('[data-review]')
    await expect(evidence).toHaveAttribute('data-review',id)
    await expect(evidence).toHaveAttribute('data-minute',row.same?'retained':'changed')
    await expect(evidence.locator('.dated-list b')).toHaveText([row.oldTime,row.oldArrival,row.time,row.arrival])
    await expect(evidence).toContainText('No passenger alert')
    if(id==='X262')await expect(evidence).toContainText('09:19 / 10:19')
    if(id==='X011')await expect(evidence).toContainText('no longer lists bay A')
    if(id==='X024')await expect(evidence).toContainText('outside the original')
    if(row.oldEnd!==row.end&&row.same)await expect(evidence).toContainText('Different arrival platform')
    await expect(evidence.locator('.dated-links a').last()).toHaveAttribute('href','/?view=accuracy&lang=en&study=holiday26&case='+id)
  }
  await page.getByRole('link',{name:'Split trips · 23'}).click()
  await page.getByLabel('Reviewed departure').selectOption('X262')
  await expect(page).toHaveURL(url('review','en','X262'))
  await page.getByRole('button',{name:/Svenska/}).click()
  await expect(page).toHaveURL(url('review','sv','X262'))
  await expect(page.locator('.dated-evidence')).toContainText('noll byten')
  await page.getByRole('link',{name:'Nästa fall'}).click()
  await expect(page).toHaveURL(url('review','sv','X263'))
  const [file]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Hämta alla 70'}).click()])
  const content=JSON.parse(await readFile(await file.path(),'utf8'))
  expect(content).toEqual(review)
  expect(content.cases).toHaveLength(70)
  for(const bad of ['X025','X126&case=X127','__proto__']){
    await page.goto(url('review','en',bad))
    await expect(main(page).getByRole('alert')).toBeVisible()
    await expect(page.locator('[data-review]')).toHaveCount(0)
  }
})

test('device clock errors and damaged local history cannot produce a travel-day claim',async({page})=>{
  test.setTimeout(90000)
  const data=weekFixture()
  await page.route('**/?view=demo*',async route=>{
    const response=await route.fetch()
    const html=(await response.text()).replace('</head>','<meta name="local-monitor" content="enabled"/></head>')
    await route.fulfill({response,body:html})
  })
  await page.route('**/monitor/current.json',r=>r.fulfill({json:data}))
  await page.clock.setFixedTime(new Date('2026-12-14T04:27:59Z'))
  await page.goto(url('pilot'))
  await expect(main(page).getByRole('alert')).toContainText('clock')
  await expect(page.locator('.verify-timely')).toHaveCount(0)
  await page.clock.setFixedTime(new Date('2026-12-14T04:28:01Z'))
  await page.reload()
  await expect(page.locator('.verify-timely')).toHaveText('1 / 9')
  await expect(page.locator('.verify-file')).toHaveText('9 / 9')
  await expect(page.locator('.show-history')).toContainText('Stored file edition · 2026-12-10')
  data.pilotVerification.rows[0].beforeCount=12
  await page.reload()
  await expect(page.locator('.verify-error')).toBeVisible()
  await expect(page.locator('[data-checks]')).toHaveCount(0)
  await expect(page.locator('.verify-timely')).toHaveCount(0)
})

test('bilingual demo steps fit phones, keep the year and pass accessibility checks',async({page})=>{
  test.setTimeout(150000)
  await page.clock.setFixedTime(new Date('2026-12-21T04:28:00Z'))
  for(const lang of ['en','sv']){
    for(const step of ['story','test','review','pilot']){
      await page.goto(url(step,lang))
      await expect(main(page)).toContainText(lang==='en'?'Archived demo':'Arkiverad demo')
      if(step==='test')await expect(page.locator('[data-decision]')).toHaveAttribute('data-decision','warn')
      await page.evaluate(()=>document.fonts.ready)
      for(const width of [320,390,676,820,855,990,1280]){
        await page.setViewportSize({width,height:900})
        expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      }
      await page.setViewportSize({width:lang==='en'?1280:390,height:900})
      const audit=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
      expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    }
  }
})
