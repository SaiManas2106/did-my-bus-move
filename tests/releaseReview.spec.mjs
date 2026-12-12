import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const expected = [
  ['03','03','06:42','03'],
  ['04','04','06:41','04'],
  ['06','06','06:41','06'],
  ['07','06',null,'06'],
  ['08','07',null,'06'],
  ['09','09','06:41','09'],
  ['10','10','06:41','10'],
]

for (const lang of ['en','sv']) {
  test('the archive replay keeps one travel date separate from the monitor history · '+lang,async({page})=>{
    const en=lang==='en'
    await page.setViewportSize({width:320,height:820})
    await page.goto('/?view=monitor&mode=demo&lang='+lang)
    const review=page.locator('.release-review')
    const summary=review.locator('summary')
    const timeline=page.locator('.mon-timeline button')
    await expect(timeline).toHaveCount(3)
    await expect(summary).toContainText(en?'Archive checks':'Arkivkontroller')
    await expect(summary.locator('time')).toHaveAttribute('datetime','2026-12-14')
    await expect(summary.locator('b')).toHaveText(en?'06:42 to 06:41':'06:42 till 06:41')
    await expect(review.locator('table')).toBeHidden()
    await summary.press('Enter')
    await expect(review.getByRole('table')).toBeVisible()
    for (const text of ['Karlskrona Kungsplan','05:45 Kallinge torg','06:44 Karlskrona centrum',
      en?'no file for 5 December':'ingen fil för den 5 december',
      en?'when the timetable was published':'när tidtabellen publicerades',
      en?'whether the bus ran':'om bussen körde']) await expect(review).toContainText(text)
    await expect(review.locator('h2 time')).toHaveAttribute('datetime','2026-12-14')
    await expect(review).toContainText(en?'was dated 4 Dec':'var daterad 4 dec')
    await expect(review.getByRole('link',{name:en?'How we checked the files':'Så kontrollerade vi filerna'}))
      .toHaveAttribute('href','https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/releases')
    const rows=review.locator('tbody tr')
    const facts=()=>rows.evaluateAll(list=>list.map(row=>[
      row.querySelector('a').href,...[...row.querySelectorAll('time')].map(t=>t.dateTime),row.cells[2].textContent,
    ]))
    const checks=expected.map(([day,version,time,accepted])=>[
      'https://data.samtrafiken.se/trafiklab/gtfs-sverige-2/2026/12/sweden-202612'+day+'.zip',
      '2026-12-'+day,'2026-12-'+version,'2026-12-'+accepted,time??(en?'Held':'Pausad'),
    ])
    expect(await facts()).toEqual(checks)
    await timeline.last().click()
    await expect(timeline.last()).toHaveAttribute('aria-pressed','true')
    expect(await facts()).toEqual(checks)
    await page.evaluate(()=>document.fonts.ready)
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
    const scan=await new AxeBuilder({page}).include('.release-review')
      .withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze()
    expect(scan.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([])
    await page.getByRole('link',{name:en?'Local checks':'Lokala kontroller',exact:true}).click()
    await expect(page.locator('.mon-setup')).toBeVisible()
    await expect(review).toHaveCount(0)
  })
}
