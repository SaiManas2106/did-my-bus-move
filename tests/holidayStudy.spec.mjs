import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const base='/?view=accuracy&lang=en&study=holiday26'
const original=JSON.parse(await readFile('validation/holiday26/result.json','utf8'))
const main=page=>page.locator('.holiday-study')
const button=(page,name)=>page.getByRole('button',{name})
const replay=page=>button(page,/Replay this question/)
const navigate=(page,id)=>page.goto(base+'&case='+id)

test('the 281 city questions and the original 430 stay visible when filtering or downloading',async({page})=>{
  await page.goto('/?view=accuracy&lang=en')
  await page.getByRole('link',{name:'Christmas service',exact:true}).click()
  await expect(page).toHaveURL(base)
  const head=main(page).locator('.holiday-head')
  for(const s of ['211 / 281','75.09%','70 / 102','141 / 179','0 / 179','211 of 430','149 questions'])
    await expect(head).toContainText(s)
  await page.getByText('Why 196 stop lookups stayed open',{exact:true}).click()
  await expect(head).toContainText('seven conflicts on airport trips')
  const evidence=main(page).locator('.acc-tools small')
  await expect(evidence).toHaveText('430 / 430')
  await button(page,/Ronneby · 1/).click()
  await expect(evidence).toHaveText('140 / 140')
  await page.getByLabel('Result',{exact:true}).selectOption('hit')
  await expect(evidence).toHaveText('35 / 140')
  await button(page,'Next departure').click()
  await button(page,'Previous departure').click()
  await page.getByLabel('Find a departure').fill('X001')
  await expect(main(page).locator('.holiday-empty')).toBeVisible()
  await button(page,'Show all departures').click()
  await button(page,/Regional · 561/).click()
  await expect(main(page).locator('.holiday-stats')).toContainText('0 / 149')
  await expect(head).toContainText('211 / 281')
  const [file]=await Promise.all([page.waitForEvent('download'),button(page,/Download all 430/).click()])
  expect(file.suggestedFilename()).toEqual('christmas-2026.json')
  expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(original)
})

test('verified replays keep unknown names and split journeys separate from confirmed changes',async({page})=>{
  test.setTimeout(80000)
  const unexpected=[]
  page.on('request',req=>{if(!req.url().startsWith('http://127.0.0.1:4175/')||req.method()!=='GET')unexpected.push(req.url())})
  for(const [id,kind,detail] of [['X001','Unavailable','estimate'],['X025','Detected'],['X026','Correctly quiet'],
    ['X126','Unavailable','airport'],['X259','Held for review'],['X282','Unavailable','no_nearby'],
    ['X344','Unavailable','partial'],['X430','Unavailable','conditional']]){
    await navigate(page,id)
    const article=main(page).locator('article')
    await expect(article.locator('.acc-tagline a')).toHaveAttribute('href',base+'&case='+id)
    await expect(article.locator('.acc-chip')).toHaveText(kind)
    if(detail)await expect(article.locator('[data-diagnostic]')).toHaveAttribute('data-diagnostic',detail)
    if(id==='X259')await expect(article).toContainText('Stora vägen')
    if(id==='X282')await expect(article).toContainText('Skånetrafiken')
    if(detail==='no_nearby'||detail==='partial'){
      await expect(article.locator('[data-diagnostic]')).toContainText('driver')
      await expect(article.locator('[data-diagnostic]')).toContainText(detail==='partial'?'both stops':'two hours')
    }
    await replay(page).click()
    await expect(article.locator('[data-replay]')).toHaveAttribute('data-replay','verified',{timeout:15000})
  }
  expect(unexpected).toEqual([])
})

test('a different archive, reissued bytes or an offline result can never pass the replay check',async({page})=>{
  await page.goto('/?view=accuracy&lang=en&case=X025')
  for(const key of ['holidaykarlshamn','holidayronneby',null]){
    await page.route('**/comparisons/holidayronneby.json',async route=>{
      if(!key)return route.abort()
      const file=await readFile('public/comparisons/'+key+'.json')
      return route.fulfill({contentType:'application/json',body:key==='holidayronneby'?Buffer.concat([file,Buffer.from(' ')]):file})
    },{times:1})
    await replay(page).click()
    await expect(main(page).locator('[data-replay]')).toHaveAttribute('data-replay','failed')
    await expect(main(page).locator('article .acc-chip')).toHaveText('Detected')
  }
  await replay(page).click()
  await expect(main(page).locator('[data-replay]')).toHaveAttribute('data-replay','verified')
  await page.getByLabel('Find a departure').fill('X259')
  await expect(main(page).locator('[data-replay]')).toHaveAttribute('data-replay','ready')
  await expect(page).toHaveURL(base)
})

test('holiday questions in both languages fit a phone and expose accessible controls',async({page})=>{
  test.setTimeout(90000)
  for(const [lang,id] of [['en','X126'],['sv','X282']]){
    await page.goto(base.replace('lang=en','lang='+lang)+'&case='+id)
    await expect(main(page).locator('article')).toBeVisible()
    await page.evaluate(()=>document.fonts.ready)
    for(const width of [320,390,680,820,980,1280]){
      await page.setViewportSize({width,height:900})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      const stacked=await main(page).locator('.holiday-groups button').evaluateAll(nodes=>nodes.every(button=>
        button.querySelector('b').getBoundingClientRect().bottom<=button.querySelector('span').getBoundingClientRect().top))
      expect(stacked).toBe(true)
    }
    await page.setViewportSize({width:lang==='en'?1280:390,height:900})
    await main(page).locator('.holiday-replay button').focus()
    await page.keyboard.press('Enter')
    await expect(main(page).locator('[data-replay]')).toHaveAttribute('data-replay','verified')
    const result=await new AxeBuilder({page}).include('.holiday-study')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(result.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    if(process.env.PILOT_PREVIEWS)await page.screenshot({path:'examples/Holiday-study-'+lang+'.png',fullPage:true})
  }
})
