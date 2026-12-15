import {test,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'

const archive='/?view=accuracy&study=departures&lang='
test('a positive planner link, a duplicate and a changed minute replay from the actual full archives',async({page})=>{
  test.setTimeout(80000)
  for(const [id,line,time,method,decision] of [
    ['D0337','1','17:37','direct','warn'],
    ['D1555','4','16:44','direct','quiet'],
    ['D1676','5','06:09','planner','warn'],
  ]){
    await page.goto(archive+'en&case='+id)
    const link=page.getByRole('link',{name:/Check this departure/})
    await expect(link).toContainText(time)
    await link.click()
    await expect(page.getByRole('combobox',{name:'Choose a comparison'})).toHaveValue('newyear'+line)
    const panel=page.locator('.boarding-check')
    const result=panel.locator('.boarding-result')
    await expect(result).toHaveAttribute('data-method',method)
    await expect(result).toHaveAttribute('data-decision',decision)
    await expect(result).toContainText(time)
    await expect(result).toContainText(decision==='warn'?'No direct departure listed':'Direct departure still listed')
    await expect(result).toContainText(line==='1'?'31 Dec 2026':'1 Jan 2027')
    await expect(panel.getByRole('button',{name:'Save journey',exact:true})).toHaveCount(0)
    await page.reload()
    await expect(result).toHaveAttribute('data-method',method)
  }
})

test('replay of a disputed minute opens the archive clock in both languages and keeps the warning blocked',async({page})=>{
  for(const lang of ['en','sv']){
    await page.setViewportSize({width:320,height:900})
    await page.goto(archive+lang+'&case=D0962')
    const note=page.locator('.departure-more')
    await expect(note).toContainText(/15:22.*15:21/)
    await expect(note.locator('a').last()).toHaveAttribute('href',/RESOLUTION\.md$/)
    await page.locator('.departure-replay').click()
    await expect(page.locator('.boarding-result')).toHaveAttribute('data-decision','held')
    await expect(page.locator('.boarding-result [data-dispute=D0962]')).toBeVisible()
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
  }
})

test('a disputed printed alias reopens at its physical boarding stop and remains held',async({page})=>{
  await page.goto(archive+'en&case=D1629')
  await page.locator('.departure-replay').click()
  await expect(page.getByRole('combobox',{name:'From stop'})).toHaveValue('Nättraby Dalby')
  await expect(page.getByRole('combobox',{name:'Old departure'})).toHaveValue('82080')
  await expect(page.locator('.boarding-result')).toHaveAttribute('data-decision','held')
  await expect(page.locator('.boarding-result [data-dispute=D1921]')).toBeVisible()
  await expect(page.locator('.boarding-check .saved-action')).toHaveCount(0)
})

test('a late boarding explains the verified hours without offering advice',async({page})=>{
  for(const lang of ['en','sv']){
    await page.goto('/?view=compare&lang='+lang+'&sample=newyear5&ride=5-740023372-740011165-23:25')
    const result=page.locator('.boarding-result')
    await expect(result).toHaveAttribute('data-decision','held')
    await expect(result).toHaveAttribute('data-reason','scope')
    await expect(result).toContainText('05:00')
    await expect(result).toContainText('22:59')
    await expect(result).toContainText(lang==='en'?'archive check':'Arkivkontrollen')
    await expect(page.locator('.boarding-check .saved-action')).toHaveCount(0)
  }
})

test('importing a recognised or altered archive makes no requests, including for verifier scripts',async({page})=>{
  const buffer=await readFile('public/comparisons/newyear4.json')
  await page.goto('/?view=compare&lang=en')
  await expect(page.locator('details').first()).toBeVisible()
  await page.evaluate(()=>document.fonts.ready)
  const requests=[]
  page.on('request',req=>requests.push(req.url()))
  const load=data=>page.locator('input[type=file]').setInputFiles({
    name:'private-journey.json',mimeType:'application/json',buffer:data,
  })
  await page.context().setOffline(true)
  try{
    await load(buffer)
    await expect(page.locator('.report-note')).toContainText('Complete line verified')
    const changed=JSON.parse(buffer.toString())
    changed.rows.find(r=>r.after).after.stopIds[1]='740999999'
    await load(Buffer.from(JSON.stringify(changed)))
    await expect(page.locator('.comparison [role=alert]')).toBeVisible()
    await expect(page.locator('.report-note')).toHaveCount(0)
    expect(page.url()).not.toContain('private')
    expect(requests).toEqual([])
  }finally{await page.context().setOffline(false)}
})

test('a modified archive loses its automated result, including after a genuine report was loaded',async({page})=>{
  const report=JSON.parse(await readFile('public/comparisons/newyear4.json','utf8'))
  await page.goto(archive+'en&case=D1555')
  await page.locator('.departure-replay').click()
  await expect(page.locator('.boarding-result')).toHaveAttribute('data-method','direct')
  const file=page.locator('input[type=file]')
  report.rows.find(r=>r.after).after.stopIds[1]='740999999'
  await file.setInputFiles({name:'altered.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(report))})
  await expect(page.locator('.comparison [role=alert]')).toBeVisible()
  await expect(page.locator('.boarding-result')).toHaveCount(0)
  await page.getByRole('combobox',{name:'Choose a comparison'}).selectOption('newyear4')
  await expect(page.locator('.boarding-result')).toHaveAttribute('data-method','direct')
})
