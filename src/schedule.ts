export type Language = 'sv' | 'en'
type LocalDay = `${number}-${number}-${number}`
type Time = `${number}:${number}`
export type Change = {
  id: string
  route: string
  from: string
  to: string
  alightingStop?: { short: string, plannerName: string }
  arrival?: Time
  service: 'weekdays' | 'weekends'
  first: LocalDay
  verifiedDates: readonly LocalDay[]
  time: Time
  color: 'teal' | 'violet' | 'blue'
  timetable: string
  evidence: Record<Language, string>
  pdf: string
} & ({ kind: 'moved', previous: Time } | { kind: 'new', previous?: never })

export const effective = '2026-12-14'
// The filter describes the release window. Each departure separately records
// the dates checked for its boarding stop and direction.
export const pilotDays: readonly string[] = [
  '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17',
  '2026-12-18', '2026-12-19', '2026-12-20',
]
export const lastDay = pilotDays[pilotDays.length - 1]

export function verifiedOn(change: Change, day: string) {
  return day >= change.first && pilotDays.includes(day) && change.verifiedDates.some(date => date === day)
}

export const notice = 'https://www.blekingetrafiken.se/om-oss/nyheter-och-pressmeddelanden/ny-tidtabell/'
export const planner = 'https://www.etiscloud.net/blekingeRP/querypage_adv.aspx'
export const holiday = 'https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/'

// Hand-checked for one timetable release. A first date is the first applicable
// service day, which can differ from the date the network timetable changes.
export const changes: Change[] = [
  {
    id: '150-kallinge', route: '150', color: 'teal',
    from: 'Kallinge torg', to: 'Bergåsa station', arrival: '06:43',
    kind: 'moved', previous: '06:08', time: '06:00',
    service: 'weekends', first: '2026-12-19',
    verifiedDates: ['2026-12-19', '2026-12-20'],
    timetable: 'https://www.lanstrafik.se/linje/blekinge-150/',
    pdf: 'https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_150_260810_270613_Tillganglig.pdf',
    evidence: {
      en: 'The official planner shows 06:08 from Kallinge torg on 12 December and 06:00 on both 19 and 20 December. The new arrival at Bergåsa station is 06:43. This bus continues towards Karlskrona centrum.',
      sv: 'Reseplaneraren visar 06:08 från Kallinge torg den 12 december och 06:00 både den 19 och 20 december. Ny ankomsttid till Bergåsa station är 06:43. Bussen fortsätter mot Karlskrona centrum.'
    }
  },
  {
    id: '600-ronneby', route: '600', color: 'violet',
    from: 'Ronneby resecentrum', to: 'Karlskrona', arrival: '05:59',
    alightingStop: { short: 'Kungsplan', plannerName: 'Kungsplan Karlskrona centrum' },
    kind: 'moved', previous: '05:30', time: '05:28',
    service: 'weekdays', first: '2026-12-14',
    verifiedDates: ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18'],
    timetable: 'https://www.lanstrafik.se/hallplats/ronneby-resecentrum/',
    pdf: 'https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_600_260810_270613_Tillganglig.pdf',
    evidence: {
      en: 'The planner shows 05:30 on 11 December and 05:28 on 14–18 December, arriving at Kungsplan Karlskrona centrum at 05:59. The PDF dated 8 December still shows the old time. Use the planner for your travel date.',
      sv: 'Reseplaneraren visar 05:30 den 11 december och 05:28 den 14–18 december med ankomst till Kungsplan Karlskrona centrum 05:59. PDF:en från 8 december visar fortfarande den gamla tiden. Sök på ditt resdatum i reseplaneraren.'
    }
  },
  {
    id: '1-lyckeby', route: '1', color: 'blue',
    from: 'Lyckeby Slottsbacken', to: 'Saltö', arrival: '05:48',
    kind: 'new', time: '05:16',
    service: 'weekends', first: '2026-12-19',
    verifiedDates: ['2026-12-19', '2026-12-20'],
    timetable: 'https://www.lanstrafik.se/linje/blekinge-1/',
    pdf: 'https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_01Karlskrona_1_260810_270613_Tillganglig.pdf',
    evidence: {
      en: 'Blekingetrafiken announced an extra weekend departure on Karlskrona route 1. The official planner shows 05:16 to Saltö, arriving at 05:48 on both 19 and 20 December. The older PDF from June omits it.',
      sv: 'Blekingetrafiken har meddelat en extra helgtur på linje 1 i Karlskrona. Reseplaneraren visar avgång 05:16 och ankomst till Saltö 05:48 både den 19 och 20 december. Turen saknas i den äldre PDF:en från juni.'
    }
  }
]

const zone = 'Europe/Stockholm'

export function stockholmDay(now = new Date()) {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: zone, dateStyle: 'short' }).format(now)
}

export function dateLabel(day: string, lang: Language, year = false) {
  return new Intl.DateTimeFormat(lang === 'sv' ? 'sv-SE' : 'en-GB', {
    day: 'numeric', month: 'short', weekday: 'short', timeZone: zone,
    year: year ? 'numeric' : undefined,
  }).format(new Date(day + 'T12:00:00Z')).replace(/[.,]/g, '')
}

function minutes(time: Time) {
  const [hours, mins] = time.split(':').map(Number)
  return hours * 60 + mins
}

export function difference(change: Change, lang: Language) {
  if (change.kind === 'new') return lang === 'sv' ? 'Ny avgång' : 'New departure'
  const shift = minutes(change.time) - minutes(change.previous)
  const earlier = lang === 'sv' ? 'tidigare' : 'earlier'
  const later = lang === 'sv' ? 'senare' : 'later'
  return `${Math.abs(shift)} min ${shift < 0 ? earlier : later}`
}

export function cardUrl(current: string, lang: Language, id: string, day = '') {
  const url = new URL(new URL(current).origin)
  url.searchParams.set('lang', lang)
  if (day) url.searchParams.set('date', pilotDays.includes(day) ? day : 'unknown')
  if (id) url.hash = changes.some(c => c.id === id) ? id : 'unknown'
  return url.href
}

export function readSelection(href: string, locale: string) {
  const url = new URL(href)
  const param = url.searchParams.get('lang')
  const lang: Language = param === 'en' || param === 'sv' ? param : locale.startsWith('sv') ? 'sv' : 'en'
  const dates = url.searchParams.getAll('date')
  const day = !dates.length ? '' : dates.length === 1 && pilotDays.includes(dates[0]) ? dates[0] : 'unknown'
  const id = url.hash.slice(1)
  return { lang, day, id }
}

// Never share tracking parameters, preview origins, unrecognised route IDs or arbitrary paths.
export function publicOrigin(configured?: string) {
  if (!configured) return ''
  try {
    const url = new URL(configured)
    if (url.protocol === 'https:' && url.origin + '/' === url.href &&
        /\.[a-z]{2,}$/.test(url.hostname) && !url.hostname.endsWith('.localhost')) return url.origin
  } catch { /* Treat an invalid setting as an unpublished build. */ }
  return ''
}
