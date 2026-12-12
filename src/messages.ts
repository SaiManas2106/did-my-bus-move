import { dateLabel, difference, lastDay, notice, planner, verifiedOn, type Change, type Language } from './schedule.ts'

export const words = {
  en: {
    about: 'About the pilot', title: 'Timetable changes', region: 'Blekinge, Sweden',
    intro: 'Choose a bus and a day to see what changes in the new timetable from 14 December 2026.',
    pastIntro: 'The timetable changed on 14 December 2026. Compare the old and new bus times.',
    date: 'Travel date', allDays: '14–20 Dec 2026', unknownDay: 'Outside pilot',
    wholeWeek: 'All days', showDate: 'Show', tools: 'Timetable tools and evidence',
    archive: 'Archived timetable · 14–20 December 2026',
    historical: 'These examples are for a past week. Use the official planner for current departures.',
    disclaimer: 'Only 14–20 December 2026 was checked.',
    publicLink: 'Copy card link', publicHint: 'Share the link to this departure or copy a summary with the official source.',
    localLink: 'Copy local link', localOnlyHint: 'The card link works on this computer while the pilot is running. To share elsewhere, copy the summary with the official source.',
    linkCopied: 'Card link copied', textCopied: 'Summary copied',
    dateMismatch: (route:string, days:string) => 'Bus '+route+' was checked for '+days+' only. Other buses may run. Check the planner for your travel date.',
    missingDate: 'This pilot covers 14–20 December 2026. Check other dates in the official planner.',
    reset: 'Reset filters', skip: 'Skip to departures', archivedPreview: 'Sample message for the week of 14 December 2026.',
    routes: 'Filter by route', all: 'All routes', route: 'Bus', share: 'Share',
    count: (n: number) => n === 0 ? 'No match in pilot' : n === 1 ? '1 departure' : n + ' departures',
    unofficial: 'Unofficial pilot', weekdays: 'Monday to Friday', weekends: 'Saturdays and Sundays',
    first: 'From', past: 'Changed on', added: 'Added on', arrival: 'Arrives',
    old: 'Previous departure', next: 'New departure', alert: 'Preview alert',
    sources: 'Sources', check: 'Check trip', close: 'Close', demo: 'Demo only',
    explain: 'This is a sample alert. No reminders are set and nothing will be sent.',
    introAbout: 'Did My Bus Move? compares three planned bus departures in Blekinge. Select a route, compare the times and preview the message you could receive before a change.',
    coverage: 'Other departures may also change.',
    local: 'Times are local to Blekinge. In the planner, enter both stops, your travel date and a time just before departure.',
    exceptions: 'Holiday timetables', by: 'A project by Sai Manas Masetty',
    privacy: 'This independent pilot has no live updates, accounts, subscriptions or tracking. It is unaffiliated with Blekingetrafiken. Links to other sites open in a new tab.',
    missing: 'No verified change in this pilot', planner: 'Open trip planner',
    notes: 'Source notes', official: 'Blekingetrafiken announcement', pdf: 'Operator timetable (PDF)',
    sample: 'Länstrafik timetable sample', checked: 'Checked 12 December 2026. The online timetable samples change over time.',
    copy: 'Copy summary',
    copyManually: 'Select and copy the text below.', message: 'Share departure',
    plannerHint: 'Enter the stops and travel date in the planner.',
  },
  sv: {
    about: 'Om piloten', title: 'Ändrade avgångar', region: 'Blekinge, Sverige',
    intro: 'Välj buss och resdag. Här kan du se tre avgångar i den nya tidtabellen från den 14 december 2026.',
    pastIntro: 'Tidtabellen ändrades den 14 december 2026. Jämför utvalda avgångar före och efter ändringen.',
    date: 'Resdatum', allDays: '14–20 dec 2026', unknownDay: 'Utanför piloten',
    wholeWeek: 'Alla dagar', showDate: 'Visa', tools: 'Tidtabellsverktyg och underlag',
    archive: 'Arkiverad tidtabell · 14–20 december 2026',
    historical: 'Exemplen gäller en tidigare vecka. Sök i reseplaneraren för aktuella avgångar.',
    disclaimer: 'Endast 14–20 december 2026 har kontrollerats.',
    publicLink: 'Kopiera länk', publicHint: 'Dela länken till avgången eller kopiera texten med den officiella källan.',
    localLink: 'Kopiera lokal länk', localOnlyHint: 'Länken fungerar på den här datorn när piloten körs. Kopiera texten med den officiella källan för att dela med andra.',
    linkCopied: 'Länken har kopierats', textCopied: 'Texten har kopierats',
    dateMismatch: (route:string, days:string) => 'Vi har bara kontrollerat buss '+route+' för '+days.toLowerCase()+'. Andra turer kan gå. Sök på din resdag i reseplaneraren.',
    missingDate: 'Piloten gäller 14–20 december 2026. Sök på andra datum i reseplaneraren.',
    reset: 'Återställ filter', skip: 'Gå till avgångarna', archivedPreview: 'Exempel på notis för veckan som började den 14 december 2026.',
    routes: 'Filtrera på linje', all: 'Alla linjer', route: 'Buss', share: 'Dela',
    count: (n: number) => n === 0 ? 'Ingen träff i piloten' : n === 1 ? '1 avgång' : n + ' avgångar',
    unofficial: 'Inofficiell pilot', weekdays: 'Måndag till fredag', weekends: 'Lördagar och söndagar',
    first: 'Från', past: 'Ändrad', added: 'Tillagd', arrival: 'Framme',
    old: 'Tidigare avgång', next: 'Ny avgång', alert: 'Förhandsvisa notis',
    sources: 'Källor', check: 'Sök resa', close: 'Stäng', demo: 'Demo',
    explain: 'Det här är ett exempel. Ingen bevakning har skapats och inga notiser skickas.',
    introAbout: 'Did My Bus Move? visar tre planerade bussavgångar i Blekinge. Välj en linje, jämför tiderna och se ett exempel på en notis inför en ändring.',
    coverage: 'Även andra avgångar kan ändras.',
    local: 'Alla tider är lokala för Blekinge. Ange båda hållplatserna, resdatumet och en tid strax före avgång i reseplaneraren.',
    exceptions: 'Helgtrafik', by: 'Ett projekt av Sai Manas Masetty',
    privacy: 'Piloten saknar realtidsdata, konton, prenumerationer och spårning. Den är fristående från Blekingetrafiken. Externa länkar öppnas i en ny flik.',
    missing: 'Ingen bekräftad ändring i den här piloten', planner: 'Öppna reseplaneraren',
    notes: 'Om källorna', official: 'Nyhet från Blekingetrafiken', pdf: 'Blekingetrafikens tidtabell (PDF)',
    sample: 'Tidtabell på Länstrafik', checked: 'Kontrollerat 12 december 2026. Tidtabellerna på nätet uppdateras löpande.',
    copy: 'Kopiera text',
    copyManually: 'Markera och kopiera texten nedan.', message: 'Dela avgång',
    plannerHint: 'Ange hållplatser och resdatum i reseplaneraren.',
  }
}


export function dateText(c: Change, lang: Language, today: string) {
  const t = words[lang]
  const prefix = today < c.first ? t.first : c.kind === 'new' ? t.added : t.past
  return prefix + ' ' + dateLabel(c.first, lang, true)
}

export function travelDateText(c: Change, lang: Language, day: string) {
  if (!day || day === c.first || !verifiedOn(c, day)) return ''
  return words[lang].date + ' · ' + dateLabel(day, lang, true)
}

export function summary(c: Change, lang: Language, today: string, day = '') {
  const t = words[lang]
  const old = c.kind === 'moved' ? c.previous + ' → ' : ''
  const arrival = c.arrival ? ' · ' + t.arrival + ' ' + c.arrival : ''
  return [
    `${t.route} ${c.route} · ${c.from} → ${c.alightingStop?.plannerName ?? c.to}${arrival}`,
    `${old}${c.time} · ${difference(c, lang)}`,
    `${t[c.service]} · ${dateText(c, lang, today)}`,
    travelDateText(c, lang, day),
  ].filter(Boolean).join('\n')
}

export function shareText(c: Change, lang: Language, today: string, day = '') {
  const t = words[lang]
  return [
    today > lastDay ? t.archive : t.unofficial + ' · Blekinge',
    summary(c, lang, today, day),
    today > lastDay ? t.historical + ' ' + t.unofficial : t.disclaimer,
    t.check + ' ' + planner,
    t.official + ' ' + notice,
  ].join('\n')
}
