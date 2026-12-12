import { changes, verifiedOn } from '../src/schedule.ts'

// Frozen manual transcriptions, independent of the app data. See README.md here
// for the original search inputs, scoring decisions and source limitations.
const observations = [
  {
    route: '150', from: 'Kallinge torg', destination: 'Bergåsa station',
    before: '06:08', time: '06:00', arrival: '06:43', service: 'weekends',
    dates: ['2026-12-19', '2026-12-20'],
    notice: { before: '06:08', time: '06:00', arrival: '06:43', service: 'weekends' },
    inferred: { first: '2026-12-19' },
  },
  {
    route: '600', from: 'Ronneby Resecentrum', destination: 'Kungsplan Karlskrona centrum',
    before: '05:30', time: '05:28', arrival: '05:59', service: 'weekdays',
    dates: ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18'],
    notice: { time: '05:28' },
    inferred: { before: '05:30' },
  },
  {
    route: '1', from: 'Lyckeby Slottsbacken', destination: 'Saltö',
    before: 'new', time: '05:16', arrival: '05:48', service: 'weekends',
    dates: ['2026-12-19', '2026-12-20'],
    notice: { from: 'Lyckeby Slottsbacken', before: 'new', time: '05:16', service: 'weekends' },
    inferred: { first: '2026-12-19' },
  },
]

// A card must not claim these particular journeys are verified on these dates.
// The holiday notice describes service patterns only, without stop-level times.
const exclusions = [
  ['150', '2026-12-12', 'previous timetable'],
  ['600', '2026-12-11', 'previous timetable'],
  ['600', '2026-12-19', '05:28 absent from planner results'],
  ['600', '2026-12-20', '05:28 absent from planner results'],
  ['600', '2026-12-24', 'Saturday service on a Thursday'],
  ['1', '2026-12-25', 'Sunday service on a Friday'],
  ['150', '2026-12-26', 'Sunday service on a Saturday'],
]

const fields = ['from', 'before', 'time', 'arrival', 'service', 'first']
const sameStop = (a, b) => a?.toLocaleLowerCase('sv-SE') === b.toLocaleLowerCase('sv-SE')

export function evaluate(cards = changes, onDate = verifiedOn) {
  const errors = []
  const rows = []
  let datedMatches = 0
  let withheld = 0
  if (cards.length !== observations.length) errors.push('Expected one card per documented departure')
  for (const trip of observations) {
    const candidates = cards.filter(c => c.route === trip.route && sameStop(c.from, trip.from))
    const card = candidates.length === 1 ? candidates[0] : undefined
    const destination = card?.alightingStop?.plannerName ?? card?.to
    const directionOK = sameStop(destination, trip.destination)
    if (!directionOK) errors.push(`${trip.route} needs one unambiguous card from ${trip.from} to ${trip.destination}`)
    if (card && (card.verifiedDates.length !== trip.dates.length ||
        trip.dates.some((day, i) => day !== card.verifiedDates[i]))) {
      errors.push(`${trip.route} verified dates must exactly match the recorded dates in order`)
    }

    const expected = { ...trip, first: trip.dates[0] }
    const before = card?.kind === 'moved' ? card.previous
      : card?.kind === 'new' && card.previous === undefined ? 'new' : undefined
    const actual = { ...card, before }
    const inferred = { ...trip.notice, ...trip.inferred }
    const agrees = (answers, key) => key === 'from'
      ? sameStop(answers.from, expected.from) : answers[key] === expected[key]
    const score = answers => fields.filter(key => agrees(answers, key)).length
    for (const key of fields) {
      if (!agrees(actual, key)) errors.push(`${trip.route} ${key} expected ${expected[key]}, found ${actual[key]}`)
      if (key in inferred && !agrees(inferred, key)) errors.push(`${trip.route} inconsistent notice field ${key}`)
    }

    for (const day of trip.dates) {
      if (card && directionOK && card.time === trip.time && card.arrival === trip.arrival && onDate(card, day)) {
        datedMatches++
      } else {
        errors.push(`${trip.route} ${day} expected ${trip.from} ${trip.time} → ${trip.destination} ${trip.arrival}`)
      }
    }
    rows.push({ route: trip.route, explicit: score(trip.notice), derivable: score(inferred), pilot: score(actual) })
  }
  for (const [route, day, reason] of exclusions) {
    const matching = cards.filter(c => c.route === route)
    if (matching.length === 1 && onDate(matching[0], day) === false) withheld++
    else errors.push(`${route} ${day} must stay unverified (${reason})`)
  }
  const total = key => rows.reduce((sum, row) => sum + row[key], 0)
  return {
    rows, errors, count: fields.length * rows.length,
    explicit: total('explicit'), derivable: total('derivable'), pilot: total('pilot'),
    datedMatches, datedCount: observations.reduce((sum, trip) => sum + trip.dates.length, 0),
    withheld, excludedCount: exclusions.length,
  }
}
