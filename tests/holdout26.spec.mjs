import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const data=JSON.parse(await readFile(new URL('../validation/holdout26/result.json',import.meta.url),'utf8'))
const url='/?view=accuracy&lang=en&study=holdout26'
const phases=[
  ['weekday',data.holdoutWeekday,'31 / 65'],
  ['eve',data.holdoutEve,'21 / 37'],
  ['january',data.holdoutJanuary,'202 / 235'],
  ['control',data.holdoutControl,'45 / 51'],
]
const link=(page,name)=>page.getByRole('link',{name,exact:true})
const button=(page,name)=>page.getByRole('button',{name,exact:true})
const pages=(group,c)=>group.sources[c.route].map((s,i)=>s.url+'#page='+c.pages[i])
async function download(page,name,filename){
  const [file]=await Promise.all([page.waitForEvent('download'),button(page,name).click()])
  expect(file.suggestedFilename()).toBe(filename)
  return readFile(await file.path(),'utf8')
}
async function checkEvidence(page,group,c){
  const article=page.locator('.acc-evidence')
  await expect(article.locator('.acc-tagline a')).toContainText(c.id)
  await expect(article.locator('h3')).toHaveText(c.from+' → '+c.to)
  await expect(article.locator('.acc-clocks strong').first()).toHaveText(c.before)
  expect(await article.locator('time').evaluateAll(nodes=>nodes.map(t=>t.dateTime))).toEqual(group.dates)
  expect(await article.locator('tbody td a').evaluateAll(nodes=>nodes.map(a=>a.getAttribute('href')))).toEqual(pages(group,c))
}

test('new pairs keep coverage, accuracy and the original evidence separate from filtered results',async({page})=>{
  test.setTimeout(80000)
  await page.goto(url)
  const stats=page.locator('.study-targets')
  await expect(stats.locator('h2')).toHaveText('First test across eight corridors')
  await expect(stats.locator('dd.below')).toHaveText(['Target missed · ≥ 95%'])
  await expect(stats.locator('dd.met')).toHaveCount(4)
  for(const detail of ['77.06%','299 / 388','299 / 299','0 of 114 retained','388 / 388','89 questions had no decision',
    '205 dated timetable columns','224 were detected and 50 were unresolved','75 were confirmed and 39 were unresolved'])
    await expect(stats).toContainText(detail)
  await expect(page.locator('.west-rounds nav a')).toHaveCount(2)
  await expect(page.locator('.acc-links a[href*="run=retest"]')).toHaveAttribute('href',url+'&run=retest&case=H001')
  const refs=await stats.locator('.study-plan a').evaluateAll(nodes=>nodes.map(a=>a.href))
  expect(refs).toEqual([
    'b1c688adbb99c1034878d44a852df525eb47ec6f/validation/holdout26/PLAN.md',
    'b30e2deeea8a71a65eec900bd07d1abb92fcc9a4/validation/holdout26/READINGS.md',
    'a85cf2d803f60c40ded9f4a74cd5f1dd6138d9a6/validation/holdout26/first.json',
  ].map(path=>'https://github.com/SaiManas2106/did-my-bus-move/blob/'+path))
  const total=page.locator('.acc-total strong')
  await expect(total).toHaveText(phases[0][2])
  for(const i of [1,2,3,0]){
    const [phase,group,expected]=phases[i]
    const tab=page.locator('.acc-switch button').nth(i)
    await tab.focus()
    await page.keyboard.press('Enter')
    await expect(page).toHaveURL(url+'&phase='+phase)
    await page.reload()
    await expect(tab).toHaveAttribute('aria-pressed','true')
    await expect(total).toHaveText(expected)
    await checkEvidence(page,group,group.cases[0])
    const notice=link(page,'Operator announcement')
    if(phase==='control')await expect(notice).toHaveCount(0)
    else await expect(notice).toHaveAttribute('href',data.notices[phase].url)
    for(const [route,score] of Object.entries(group.scores)){
      if(route==='all')continue
      await button(page.locator('.acc-routes'),'Line '+route).click()
      await expect(total).toHaveText(score.decided+' / '+score.labelled)
      await expect(stats).toContainText('299 / 388')
    }
    if(phase==='control')expect(JSON.parse(await download(page,'Download four comparisons · JSON','holdout26.json'))).toEqual(data)
  }
})

test('direct case links select the dated source pages and only offer rides with archive anchors',async({page})=>{
  test.setTimeout(80000)
  for(const id of ['H001','H016','H031','H066','H103','H226','H337','H355','H388']){
    const [,group]=phases.find(([,g])=>g.cases.some(c=>c.id===id))
    const c=group.cases.find(entry=>entry.id===id)
    await page.goto('/?view=accuracy&lang=en&case='+id)
    await checkEvidence(page,group,c)
    const recheck=link(page,'Recheck this departure')
    if(c.anchors>0){
      const ride=[c.route,c.originId,c.destinationId,c.before].join('-')
      await expect(recheck).toHaveAttribute('href','/?view=compare&lang=en&sample='+c.sample+'&ride='+encodeURIComponent(ride))
      await recheck.click()
      await expect(page.locator('.boarding-result')).toHaveAttribute('data-decision', ['H066','H226'].includes(id)?'warn':c.decision)
    }else{
      await expect(recheck).toHaveCount(0)
      await link(page,'Explore these schedules').click()
      expect(new URL(page.url()).searchParams.has('ride')).toBe(false)
    }
    await expect(page.getByLabel('Choose a comparison')).toHaveValue(c.sample)
  }
})

test('the review covers every unresolved case and local notes leave the first score intact',async({page})=>{
  const select=page.locator('.desk-tools select')
  const status=page.locator('.desk-tools [role=status]')
  for(const [label,n,id] of [['Stop identity',47,'H001'],['Boarding minute',3,'H031'],
    ['No nearby option',6,'H066'],['Trip evidence',33,'H226']]){
    await page.goto(url)
    await link(page,label+' · '+n).click()
    await expect(page).toHaveURL(url+'&review=1&case='+id)
    await expect(select).toHaveValue(id)
    await expect(select.locator('optgroup')).toHaveCount(4)
    await expect(select.locator('optgroup[label="'+label+' · '+n+'"] option')).toHaveCount(n)
    await expect(page.locator('.desk-form h3')).toHaveText(label)
    await expect(status).toHaveText('89 / 89 open')
  }
  const note='Compare the stop order on pages 5 and 8 of the line 2 timetable.'
  await page.locator('.desk-form textarea').fill(note)
  await button(page,'Confirm discrepancy').click()
  await expect(status).toHaveText('88 / 89 open')
  await page.reload()
  await expect(status).toHaveText('88 / 89 open')
  const brief=await download(page,'Download review brief','holdout26-first-review-en.txt')
  const journal=JSON.parse(await download(page,'Back up history','holdout26-first-review.json'))
  expect(journal.entries).toMatchObject([{caseId:'H226',outcome:'confirmed',evidence:note}])
  expect(brief).toContain(note)
  expect(brief).not.toContain('undefined')
  const open=[]
  for(const [,group] of phases){
    for(const c of group.cases.filter(c=>['held','missing'].includes(c.decision))){
      open.push(c.id)
      for(const token of [...group.dates,...pages(group,c)])expect(brief).toContain(token)
    }
  }
  expect(brief.match(/^H\d{3}(?= · )/gm)?.sort()).toEqual(open.sort())
  await page.locator('.desk-heading a').click()
  await expect(page).toHaveURL(url)
  await expect(page.locator('.study-targets')).toContainText('299 / 388')
})

test('Epiphany keeps both calendar years and the selected comparison in English and Swedish',async({page})=>{
  test.setTimeout(80000)
  await page.goto(url+'&phase=january')
  for(const lang of ['en','sv']){
    const en=lang==='en'
    if(!en)await page.getByRole('button',{name:'Svenska'}).click()
    await expect(page.locator('.acc-method a[aria-current]')).toHaveText(en?'New stop pairs':'Nya hållplatspar')
    await expect(page.locator('.study-targets h2')).toHaveText(en?'First test across eight corridors':'Första testet på åtta sträckor')
    const active=page.locator('.acc-switch button[aria-pressed=true]')
    await expect(active).toContainText(en?'Epiphany':'Trettondagen')
    await expect(active).toContainText(/2026.*2027/)
    await expect(page.locator('.acc-callout')).toContainText(en?'Sunday service':'söndagstrafik')
    await checkEvidence(page,data.holdoutJanuary,data.holdoutJanuary.cases[0])
    await expect(page.locator('.acc-evidence time')).toHaveText([/2026/,/2027/])
    await page.evaluate(()=>document.fonts.ready)
    for(const width of [320,375,676,821,981,1280]){
      await page.setViewportSize({width,height:900})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth),lang+' '+width).toBeLessThanOrEqual(width)
    }
    await page.setViewportSize({width:en?1280:390,height:900})
    await page.mouse.move(0,0)
    if(process.env.PILOT_PREVIEWS)await page.screenshot({path:'examples/New-stop-pairs-'+lang+'.png',fullPage:true})
    const audit=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
})
