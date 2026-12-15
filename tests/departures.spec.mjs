import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'
import {execFileSync} from 'node:child_process'

const url='/?view=accuracy&lang=en&study=departures'
test('the first mistake and follow-up are independently inspectable and downloadable',async({page})=>{
  await page.goto('/?view=accuracy&lang=en')
  await page.getByRole('link',{name:'New Year test'}).click()
  const main=page.locator('.departure-study')
  await expect(main.locator('article')).toContainText('D1921')
  const outcomes=main.locator('.departure-outcomes .acc-chip')
  await expect(outcomes).toHaveText(['Same minute','False warning','False warning','Held','Held'])
  await expect(main.locator('.departure-metrics>div').nth(1)).toContainText('False warnings · 0')
  await main.locator('.departure-scope summary').click()
  await expect(main.locator('.departure-lines>div')).toHaveCount(9)
  const [file]=await Promise.all([page.waitForEvent('download'),main.getByRole('button',{name:'Download results'}).click()])
  const contents=JSON.parse(await readFile(await file.path(),'utf8'))
  for(const [key,name] of [['first','result'],['retest','retest']]){
    expect(contents[key]).toEqual(JSON.parse(await readFile('validation/departures/'+name+'.json','utf8')))
  }
  const filter=main.getByLabel('Result',{exact:true})
  await filter.selectOption('error')
  await expect(main.locator('.acc-tools small')).toHaveText('1 / 2011')
  await expect(main.getByRole('button',{name:'Next departure'})).toBeDisabled()
  await filter.selectOption('added')
  await expect(main.locator('.acc-tools small')).toHaveText((contents.retest.review.answered-contents.retest.guarded.answered)+' / 2011')
  await main.getByRole('button',{name:'Next departure'}).click()
  await expect(page).toHaveURL(/&case=D\d{4}$/)
  const id=new URL(page.url()).searchParams.get('case')
  await page.reload()
  await expect(main.locator('article')).toContainText(id)
  await main.getByLabel('Line',{exact:true}).selectOption('562')
  await expect(main.locator('.acc-tools small')).toHaveText('69 / 2011')
  await expect(main.locator('article')).toContainText('absent from both operator extracts')
  await main.getByRole('searchbox').fill('missing question')
  await expect(main.locator('article')).toHaveCount(0)
  await main.getByRole('button',{name:'Reset filters'}).click()
  await expect(main.locator('article')).toContainText('D1921')
})

test('bilingual evidence view works at narrow widths without relying on colour',async({page})=>{
  test.setTimeout(80000)
  for(const lang of ['en','sv']){
    await page.goto('/?view=accuracy&case=D1921&lang='+lang)
    const main=page.locator('.departure-study')
    await expect(main.locator('article')).toContainText(lang==='en'?'False warning':'Falsk varning')
    await main.locator('summary').click()
    for(const width of [320,390,740,768,1280]){
      await page.setViewportSize({width,height:800})
      await page.evaluate(()=>document.fonts.ready)
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
    const audit=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
  }
})

test('a real imported line 5 comparison links to the blocked warning without a save option',async({page})=>{
  const buffer=execFileSync('python',['-X','utf8','-c',`
from validation.departures.predict import *
paths=[HERE/'fixtures'/f'blekinge-{s}.zip' for s in FILES]
print(compact(archive(paths,'5',DATES[1])[0]))
`],{maxBuffer:24*1024*1024})
  await page.goto('/?view=compare&lang=en')
  await expect(page.locator('.boarding-check')).toBeVisible()
  await page.locator('input[type=file]').setInputFiles({name:'line-five.json',mimeType:'application/json',buffer})
  await expect(page.getByRole('combobox',{name:'Choose a comparison'})).toHaveValue('file')
  const panel=page.locator('.boarding-check')
  await panel.getByRole('button',{name:/^Check a departure/}).click()
  const choose=(name,label)=>panel.getByRole('combobox',{name,exact:true}).selectOption({label})
  await choose('From stop','Karlskrona centrum')
  await choose('To stop','NKT Arena Karlskrona')
  await choose('Old departure','22:25')
  const result=panel.locator('.boarding-result')
  await expect(result).toHaveAttribute('data-decision','held')
  await expect(result).toHaveAttribute('data-reason','plannerConflict')
  await expect(panel.getByRole('button',{name:'Save journey',exact:true})).toHaveCount(0)
  await result.locator('[data-dispute=D1921] a').click()
  await expect(page).toHaveURL(url+'&case=D1921')
  await expect(page.locator('.departure-study article')).toContainText('NKT Arena Karlskrona')
})
