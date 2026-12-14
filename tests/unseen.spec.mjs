import {test,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
import AxeBuilder from '@axe-core/playwright'

const read=async s=>JSON.parse(await readFile('validation/'+s+'.json','utf8'))
const results=await read('unseen/result')
const study=(id,lang='en')=>'/?view=accuracy&lang='+lang+'&study=unseen'+(id?'&case='+id:'')
async function verify(page,state='verified'){
  await page.locator('.holiday-replay button').click()
  await expect(page.locator('[data-replay]')).toHaveAttribute('data-replay',state,{timeout:15000})
}
test('first scores, empty planned control line, archive verification and separate stop check',async({page})=>{
  test.setTimeout(80000)
  await page.goto('/?view=accuracy&lang=en')
  await page.getByRole('link',{name:'Lines 3 and 6'}).click()
  const main=page.locator('.unseen-study')
  await expect(main.locator('dd')).toHaveText(['280 / 280','214','66','0'])
  await expect(main).toContainText('Line 682 had no qualifying Saturday journey')
  await verify(page)
  const [file]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Download first results'}).click()])
  expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(results)
  await page.getByLabel('Line',{exact:true}).selectOption('6')
  await expect(main.locator('.acc-tools small')).toHaveText('106 / 294')
  await verify(page)
  await page.getByLabel('Find a departure').fill('U281')
  await expect(main.locator('article')).toHaveCount(0)
  await page.getByRole('button',{name:'Show all departures'}).click()
  await page.getByRole('link',{name:'Check Kylinge'}).click()
  await expect(page).toHaveURL(study('U281'))
  await expect(main.locator('.acc-evidence .acc-chip')).toHaveText('Unanswered')
  await verify(page)
  await expect(main.locator('[data-control]')).toHaveAttribute('data-control','U281')
  await page.route('**/comparisons/unseen630.json',async r=>r.fulfill({contentType:'application/json',
    body:await readFile('public/comparisons/forwardholiday.json')}),{times:1})
  await verify(page,'failed')
  await expect(main.locator('[data-control]')).toHaveCount(0)
  await page.getByRole('button',{name:/Svenska/}).click()
  await expect(page).toHaveURL(study('U281','sv'))
  await page.getByRole('button',{name:'Nästa avgång'}).click()
  await expect(page).toHaveURL(study('U282','sv'))
  await verify(page)
  await page.goto(study('U999'))
  await expect(page.locator('.holiday-empty')).toBeVisible()
})

test('all 18 reviews are isolated from the original decisions and fail closed',async({page})=>{
  test.setTimeout(120000)
  const airport=await read('remaining/airport'),short=await read('remaining/short'),direction=await read('forward/spandel')
  for(const [i,id] of [...Object.keys(direction.cases),...Object.keys(airport.cases),...short.holds].entries()){
    const lang=i%2?'sv':'en'
    const city=id.startsWith('Y')
    const attr=city?'data-direction':'data-source-review'
    await page.goto('/?view='+(city?'accuracy&study=forward&run=retest':'demo&step=review')+'&lang='+lang+'&case='+id)
    const detail=page.locator('['+attr+']')
    await expect(detail).toHaveCount(0)
    await verify(page)
    await expect(detail).toHaveAttribute(attr,id)
    if(city){
      await expect(page.locator('.holiday-replay')).toContainText(direction.cases[id].opposite.from)
      await expect(page.locator('.holiday-replay')).toContainText(direction.cases[id].direct.finish)
      await expect(page.locator('.acc-evidence .acc-chip')).toHaveClass(/held/)
    }else{
      await expect(page.locator('[data-timetable]')).toHaveAttribute('data-timetable','disputed')
      await expect(detail).toContainText(airport.cases[id]?'Fanjunkarevägen C':'14:58')
    }
    if(['Y209','X126','X372'].includes(id)){
      await page.route('**/comparisons/*.json',r=>r.abort(),{times:1})
      await verify(page,'failed')
      await expect(detail).toHaveCount(0)
    }
  }
})

test('new pairs and source follow-ups fit mobile and pass automated accessibility checks',async({page})=>{
  test.setTimeout(100000)
  for(const [url,selector] of [[study('U001'),'.unseen-study'],[study('U294','sv'),'.unseen-study'],
      ['/?view=accuracy&lang=sv&study=forward&run=retest&case=Y209','.forward-study'],
      ['/?view=demo&lang=en&step=review&case=X126','.showcase']]){
    await page.goto(url)
    await verify(page)
    await page.evaluate(()=>document.fonts.ready)
    if(selector==='.showcase'){
      const button=page.locator('.holiday-replay button')
      await button.hover()
      await expect(button).toHaveCSS('transition-property','border-color')
      await expect(button).toHaveCSS('color','rgb(255, 255, 255)')
      await expect(button).toHaveCSS('background-color','rgb(11, 98, 94)')
      await page.mouse.move(0,0)
      await expect(button).toHaveCSS('transition-property','border-color')
    }
    for (const width of [320,390,720,980,1280]){
      await page.setViewportSize({width,height:880})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
    const result=await new AxeBuilder({page}).include(selector)
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(result.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
})
