import {test,expect} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import {readFile} from 'node:fs/promises'

const source=new URL('../validation/endurance/result.json',import.meta.url)
const demo='/?view=monitor&mode=demo&lang='
const method='https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/endurance'
const states=['baseline','unchanged','updated','reissued','held','failed']

for (const lang of ['en','sv']) {
  test('keyboard access to the offline recovery evidence, source and exact JSON · '+lang,async({page})=>{
    test.setTimeout(80000)
    const result=JSON.parse(await readFile(source,'utf8'))
    const en=lang==='en'
    const outbound=[]
    page.on('request',req=>{
      const url=new URL(req.url())
      if(req.method()!=='GET'||url.hostname!=='127.0.0.1'||url.pathname==='/monitor/current.json')
        outbound.push(req.url())
    })
    await page.setViewportSize({width:en?1280:390,height:900})
    await page.goto(demo+lang)
    const panel=page.locator('.release-review + #recovery')
    const summary=panel.locator('summary')
    const body=panel.locator('.recovery-body')
    await expect(summary).toContainText(en?'114 simulated days':'114 simulerade dagar')
    await expect(summary.locator('b')).toHaveText(result.checks+(en?' recorded checks':' registrerade kontroller'))
    const dates=summary.locator('time')
    await expect(dates).toHaveCount(2)
    await expect(dates.first()).toHaveAttribute('datetime','2026-10-20')
    await expect(dates.last()).toHaveAttribute('datetime','2027-02-10')
    await expect(body).toBeHidden()
    await summary.focus()
    await page.keyboard.press('Enter')
    await expect(body).toBeVisible()
    await expect(body).toContainText(en?'simulated clock':'simulerad klocka')
    await expect(body).toContainText(en?'live uptime':'faktisk drifttid')
    await expect(body.locator('dd')).toHaveText(states.map(k=>String(result.statuses[k])))
    expect(states.reduce((n,k)=>n+result.statuses[k],0)).toEqual(result.checks)
    const outcomes=body.locator('li')
    await expect(outcomes).toHaveCount(3)
    await expect(outcomes.nth(0)).toContainText(String(result.recovery.restarts))
    await expect(outcomes.nth(0)).toContainText(String(result.recovery.duplicatePollsSuppressed))
    await expect(outcomes.nth(1)).toContainText(String(result.recovery.sleepRecoveries))
    await expect(outcomes.nth(2)).toContainText(en?'separate crash test':'separat kraschtest')
    await expect(body.locator('p strong')).toContainText(String(result.app.blocked))
    for(const n of [result.retained,result.pruned]) await expect(body.locator('p').nth(1)).toContainText(String(n))
    const link=body.getByRole('link',{name:en?'Read the test method':'Läs om testmetoden'})
    await page.keyboard.press('Tab')
    await expect(link).toBeFocused()
    await expect(link).toHaveAttribute('href',method)
    await expect(link).toHaveAttribute('rel','noopener noreferrer')
    await page.keyboard.press('Tab')
    const button=body.getByRole('button',{name:en?/Download test results/:/Hämta testresultat/})
    await expect(button).toBeFocused()
    await page.keyboard.press('Shift+Tab')
    await expect(link).toBeFocused()
    await page.keyboard.press('Tab')
    await expect(button).toBeFocused()
    const pending=page.waitForEvent('download')
    await page.keyboard.press('Enter')
    const file=await pending
    expect(file.suggestedFilename()).toBe('monitor-endurance.json')
    expect(JSON.parse(await readFile(await file.path(),'utf8'))).toEqual(result)
    await page.locator('.mon-timeline button').last().click()
    await expect(body.locator('dd')).toHaveText(states.map(k=>String(result.statuses[k])))
    await page.evaluate(()=>document.fonts.ready)
    await page.mouse.move(0,0)
    await button.blur()
    if(process.env.PILOT_PREVIEWS) await panel.screenshot({path:'examples/Recovery-'+lang+'.png'})
    for(const width of [320,390,675,676,820,821,1280]) {
      await page.setViewportSize({width,height:820})
      expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth && el.getBoundingClientRect().right<=innerWidth)).toBe(true)
      expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
    const scan=await new AxeBuilder({page}).include('#recovery')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    await summary.press('Space')
    await expect(body).toBeHidden()
    expect(outbound).toEqual([])
    await page.goto('/?view=monitor&mode=local&lang='+lang+'#recovery')
    await expect(page.locator('.mon-setup')).toBeVisible()
    await expect(page.locator('#recovery')).toHaveCount(0)
  })
}

test('the recovery link opens below a late archive report, with the same evidence after reload',async({page})=>{
  test.setTimeout(60000)
  await page.setViewportSize({width:320,height:780})
  let release
  const pause=new Promise(resolve=>{release=resolve})
  await page.route('**/monitor/reports/*.json',async route=>{
    await pause
    await route.continue()
  },{times:1})
  const url=demo+'en#recovery'
  await page.goto(url)
  const summary=page.locator('#recovery summary')
  const body=page.locator('#recovery .recovery-body')
  try {
    await expect(body).toBeVisible()
    await expect(summary).toBeInViewport()
  } finally { release() }
  await expect(page.locator('.mon-stats')).toBeVisible({timeout:20000})
  await expect(summary).toBeInViewport()
  await page.reload()
  await expect(body).toBeVisible()
  await expect(page.locator('.mon-stats')).toBeVisible({timeout:20000})
  await expect(summary).toBeInViewport()
  await page.getByRole('button',{name:/Svenska/}).click()
  await expect(page).toHaveURL(demo+'sv#recovery')
  await expect(body).toContainText('simulerad klocka')
})
