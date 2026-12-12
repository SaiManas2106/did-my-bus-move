import {test, expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const city = '/?view=compare&sample=city&lang=en'
const field = (panel,name) => panel.getByRole('combobox',{name,exact:true})
const toggle = panel => panel.getByRole('button',{name:/^Check a departure/})

async function selectJourney(panel, line, destination, clock) {
  await field(panel,'Operator and line').selectOption({label:line+' · Blekingetrafiken'})
  await field(panel,'From stop').selectOption({label:'Karlskrona centrum'})
  await field(panel,'To stop').selectOption({label:destination})
  await field(panel,'Old departure').selectOption({label:clock})
}

test('a retained minute survives filtering, keyboard collapse and a language switch', async ({page})=>{
  await page.goto(city)
  const panel = page.locator('.boarding-check')
  const button = toggle(panel)
  await expect(button).toHaveAttribute('aria-expanded','false')
  await button.focus()
  await page.keyboard.press('Enter')
  await expect(button).toHaveAttribute('aria-expanded','true')
  for (const name of ['Operator and line','Service dates','From stop','To stop','Old departure']) {
    await page.keyboard.press('Tab')
    await expect(field(panel,name)).toBeFocused()
  }
  await selectJourney(panel,'3','Bastasjö','07:20')
  const result = panel.locator('.boarding-result')
  await expect(result).toHaveAttribute('aria-live','polite')
  await expect(result).toHaveAttribute('data-decision','quiet')
  await expect(result).toContainText('Same departure time listed')

  await page.getByLabel('All routes').selectOption('2')
  await page.getByRole('searchbox').fill('no-such-stop')
  await expect(page.getByText('No matching records in this view.')).toBeVisible()
  await expect(result).toHaveAttribute('data-decision','quiet')
  await button.press('Space')
  await expect(button).toHaveAttribute('aria-expanded','false')
  await expect(result).toBeHidden()
  await button.press('Enter')
  await expect(field(panel,'Old departure').locator('option:checked')).toHaveText('07:20')
  await expect(result).toHaveAttribute('data-decision','quiet')
  await expect(page.getByRole('searchbox')).toHaveValue('no-such-stop')

  await page.getByRole('button',{name:'Svenska'}).click()
  await expect(panel.getByRole('button',{name:'Kontrollera en avgång'})).toHaveAttribute('aria-expanded','true')
  await expect(field(panel,'Operatör och linje').locator('option:checked')).toHaveText('3 · Blekingetrafiken')
  await expect(field(panel,'Från hållplats')).toHaveValue('Karlskrona centrum')
  await expect(field(panel,'Till hållplats')).toHaveValue('Bastasjö')
  await expect(field(panel,'Tidigare avgångstid').locator('option:checked')).toHaveText('07:20')
  await expect(result).toContainText('Samma avgångstid finns kvar')
})

test('switching reports clears the previous result and a split at Dalby needs review', async ({page})=>{
  await page.setViewportSize({width:320,height:740})
  await page.goto(city)
  const panel = page.locator('.boarding-check')
  await toggle(panel).click()
  await selectJourney(panel,'2','Jämjö Parkvägen','07:00')
  const result = panel.locator('.boarding-result')
  await expect(result).toHaveAttribute('data-decision','warn')
  await page.getByLabel('Choose a comparison').selectOption('summer')
  await expect(toggle(panel)).toHaveAttribute('aria-expanded','false')
  await expect(result).toBeHidden()
  await toggle(panel).click()
  await expect(field(panel,'Operator and line').getByRole('option',{name:'2 · Blekingetrafiken'})).toHaveCount(0)
  await selectJourney(panel,'5','Nättraby hörnet','07:29')
  await expect(result).toHaveAttribute('data-decision','held')
  await expect(result).toHaveAttribute('data-reason','split')
  await expect(result).toContainText('Needs review')
  const split = result.locator('.boarding-split')
  await expect(split).toContainText('Separate trip records')
  await expect(split).toContainText('Nättraby Dalby')
  await expect(split.locator('code')).toHaveText(/Trip IDs · \S+ \/ \S+/)
  await expect(result.locator('.boarding-nearby')).toHaveCount(0)
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  await page.getByRole('button',{name:'Svenska'}).click()
  await expect(split).toContainText('Separata turer i tidtabellen')
})

test('equivalent stop names share one selector entry and all old departures', async ({page})=>{
  const pair = ['2026-07-31','2026-08-14']
  function trip(id, minute, variant) {
    const time = 7 * 3600 + minute * 60
    const from = variant ? 'STORA TORGET' : ' Stora   torget '
    const to = variant ? 'ÅSEN' : 'A\u030Asen'
    return {
      id, agency:'Blekingetrafiken', direction:'', headsign:to, from, to, time,
      arrival:time+600, stopIds:['a','b','c'], calls:[
        [from,time,time,true,false,true],
        ['Skolan',time+300,time+300,true,true,true],
        [to,time+600,time+600,false,true,true],
      ],
    }
  }
  const base = {oldDate:pair[0],newDate:pair[1],route:'3',reason:'same_stops',alternatives:[]}
  await page.route('**/comparisons/city.json', route=>route.fulfill({json:{
    format:'did-my-bus-move/1',source:'synthetic',hashes:['1'.repeat(64),'2'.repeat(64)],
    board:null,pairs:[pair],counts:{unchanged:1,later:1},
    quality:{versions:[null,null],coverage:[[null,null],[null,null]],cases:[]},
    rows:[
      {...base,kind:'unchanged',before:trip('old1',20,false),after:trip('new1',20,true)},
      {...base,kind:'later',before:trip('old2',30,true),after:trip('new2',31,false)},
    ],
  }}))
  await page.goto(city)
  const panel = page.locator('.boarding-check')
  await toggle(panel).click()
  const from = field(panel,'From stop'), to = field(panel,'To stop'), at = field(panel,'Old departure')
  const result = panel.locator('.boarding-result')
  await expect(from.locator('option')).toHaveText(['Skolan','Stora torget'])
  await expect(from).toHaveValue('Stora torget')
  await expect(to.locator('option')).toHaveText(['Skolan','Åsen'])
  await expect(to).toHaveValue('Åsen')
  await expect(at.locator('option')).toHaveText(['07:20','07:30'])
  await expect(at.locator('option:checked')).toHaveText('07:30')
  await expect(result).toHaveAttribute('data-decision','warn')
  await at.selectOption({label:'07:20'})
  await expect(result).toHaveAttribute('data-decision','quiet')
  await from.selectOption({label:'Skolan'})
  await to.selectOption({label:'Åsen'})
  await expect(at.locator('option')).toHaveText(['07:25','07:35'])
})

test('the expanded departure check explains nearby alternatives on desktop and phone', async ({page})=>{
  test.setTimeout(90000)
  await page.setViewportSize({width:1280,height:890})
  await page.goto(city)
  const panel = page.locator('.boarding-check')
  await toggle(panel).click()
  await selectJourney(panel,'2','Jämjö Parkvägen','07:00')
  const result = panel.locator('.boarding-result')
  for (const [lang,width,title,earlier,later] of [
    ['en',1280,'Possible timetable change','Earlier','Later'],
    ['sv',390,'Möjlig tidtabellsändring','Tidigare','Senare'],
  ]) {
    if (lang==='sv') {
      await page.getByRole('button',{name:'Svenska'}).click()
      await page.setViewportSize({width,height:890})
    }
    await expect(result).toHaveAttribute('data-decision','warn')
    await expect(result).toContainText(title)
    await expect(result.locator('.boarding-nearby span')).toHaveText([earlier+' 06:53',later+' 07:13'])
    await page.evaluate(()=>document.fonts.ready)
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    if (process.env.PILOT_PREVIEWS) {
      await page.mouse.move(0,0)
      await panel.screenshot({path:'examples/Boarding-'+lang+'.png',animations:'disabled'})
    }
    const audit = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
})
