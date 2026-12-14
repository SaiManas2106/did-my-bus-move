import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const evidence=async file=>JSON.parse(await readFile('validation/resolve35/'+file+'.json','utf8'))
const church=await evidence('church'), monday=await evidence('monday')
const address=lang=>'/?view=accuracy&lang='+lang+'&study=holdout26&run=retest'
const reviewed=Object.keys({...monday.cases,...church.cases})

async function brief(page,lang){
  const [file]=await Promise.all([page.waitForEvent('download'),page.locator('.operator-download').click()])
  expect(file.suggestedFilename()).toBe('line-2-operator-questions-'+lang+'.txt')
  return readFile(await file.path(),'utf8')
}

test('the two public questions cover all 35 cases in both languages and exclude local review notes',async({page})=>{
  test.setTimeout(50000)
  const outbound=[]
  page.on('request',req=>{
    if(req.method()!=='GET'||(!req.url().startsWith('http://127.0.0.1:4175/')&&!req.url().startsWith('blob:')))
      outbound.push(req.url())
  })
  for(const lang of ['en','sv']){
    const url=address(lang)
    // An unrelated filter must not narrow the public evidence export.
    await page.goto(url+'&phase=control')
    const summary=page.locator('.operator-summary')
    await expect(summary).toContainText('35')
    const links=summary.locator('a')
    await expect(links).toHaveCount(2)
    for(const [i,id] of ['H306','H031'].entries())
      await expect(links.nth(i)).toHaveAttribute('href',url+'&review=1&case='+id)
    const text=await brief(page,lang)
    expect(text.match(/^H\d{3}(?= · )/gm)?.sort()).toEqual([...reviewed].sort())
    expect(text).toContain(lang==='en'?'Can passengers stay aboard':'Kan resenärer sitta kvar')
    expect(text).toContain(lang==='en'?'Which dates':'Vilka datum')
    expect(text).toContain(lang==='en'?'direct 21:07':'direktresa 21:07')
    expect(text).toContain(lang==='en'?'06:17 the next day':'06:17 nästa dag')
    expect(text).not.toMatch(/undefined|\bnull\b|\[object Object\]/)
    for(const {old,later} of Object.values(church.cases)){
      for(const row of [old,later].filter(Boolean)){
        expect(text).toContain([row.start,row.origin,row.boundary,row.destination].join(' → '))
        expect(text).toContain(row.incoming+' / '+row.outgoing)
        expect(text).toContain(church.source+'#page='+row.page)
      }
    }
    for(const t of Object.values(monday.cases)){
      for(const x of [t.tripId,t.leaves,t.boards,t.arrives,t.ends,t.originId,t.destinationId]) expect(text).toContain(x)
    }
    for(const x of ['19:03','19:04',monday.serviceId,...monday.dates]) expect(text).toContain(x)
    await links.first().click()
    await expect(page.locator('.desk-tools select')).toHaveValue('H306')
    await expect(links.first()).toHaveAttribute('target','_blank')
    const draft=page.locator('.desk-form textarea')
    await draft.fill('Private reviewer information must stay in this browser')
    expect(await brief(page,lang)).toEqual(text)
    await expect(draft).toHaveValue('Private reviewer information must stay in this browser')
    await draft.fill('')
  }
  expect(outbound).toEqual([])
})

test('each held journey keeps its dates and primary sources without changing its decision',async({page})=>{
  test.setTimeout(70000)
  await page.goto(address('en')+'&review=1')
  const select=page.locator('.desk-tools select')
  const article=page.locator('.operator-review')
  await expect(select.locator('option')).toHaveCount(35)
  for(const id of reviewed){
    await select.selectOption(id)
    await expect(article).toHaveAttribute('data-case',id)
    const mondayCase=monday.cases[id], journey=church.cases[id]
    const copy=await article.textContent()
    const finding=article.locator('[data-planner-case]')
    await expect(finding).toHaveAttribute('data-planner-case',id)
    await expect(finding).toContainText(id==='H031'?'direct 21:07':mondayCase?'did not return':
      id==='H337'?'06:17 the next day':'zero transfers for both')
    const sources=await article.locator('.operator-row a').evaluateAll(nodes=>nodes.map(a=>a.href))
    if(mondayCase){
      const p=({H031:6,H032:7,H045:17})[id]
      expect(sources).toHaveLength(1)
      expect(sources[0]).toContain('_04Solvesborg_2_260810_270613_Tillganglig.pdf#page='+p)
      for(const text of ['3 and 7 September 2026','Neither December Monday is confirmed',
        mondayCase.tripId,mondayCase.boards,mondayCase.arrives]) expect(copy).toContain(text)
      await expect(page.locator('.acc-tagline .acc-chip')).toHaveText('Unavailable')
    } else {
      const rows=[journey.old,journey.later].filter(Boolean)
      expect(sources).toEqual(rows.map(t=>church.source+'#page='+t.page))
      expect(copy).toContain('does not confirm that passengers may stay aboard')
      for(const t of rows)
        for(const v of [t.date,t.incoming,t.outgoing,t.start,t.origin,t.boundary,t.destination]) expect(copy).toContain(v)
      if(id==='H331'){
        expect(copy).toContain('19:03')
        expect(copy).toContain('19:04')
        expect(copy).toContain('18:50')
      } else expect(copy).not.toContain('first transcription')
      if(id==='H337')expect(copy).toContain('No qualifying boarding')
      await expect(page.locator('.acc-tagline .acc-chip')).toHaveText('Held for review')
    }
  }
  await expect(page.locator('.desk-tools [role=status]')).toHaveText('35 / 35 open')
  await page.goto(address('en')+'&case=H226')
  await expect(page.locator('.acc-tagline')).toContainText('H226')
  await expect(article).toHaveCount(0)
  await page.goto('/?view=accuracy&lang=en&study=holdout26&case=H331')
  await expect(page.locator('.acc-tagline')).toContainText('H331')
  await expect(page.locator('.operator-summary,.operator-review')).toHaveCount(0)
})

test('operator evidence is readable at phone widths with keyboard access to the records',async({page})=>{
  test.setTimeout(50000)
  await page.setViewportSize({width:320,height:900})
  for(const [lang,id] of [['sv','H331'],['en','H045']]){
    await page.goto(address(lang)+'&case='+id)
    const proof=page.locator('.operator-review')
    await expect(proof).toHaveAttribute('data-case',id)
    await page.evaluate(()=>document.fonts.ready)
    await proof.locator('summary').press('Enter')
    await expect(proof.locator('details')).toHaveAttribute('open','')
    for(const width of [320,390,690,845,1280]){
      await page.setViewportSize({width,height:900})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
    const scan=await new AxeBuilder({page}).include('.operator-summary').include('.operator-review')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
})
