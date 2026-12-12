// Strictly validate the local JSON contract emitted by engine.report.
// The source label and digests describe the file. They do not prove its origin.
export const kinds = ['earlier', 'later', 'added', 'removed', 'changed', 'stop_pattern', 'review', 'unchanged'] as const
export const reasons = [
  'same_stops', 'shared_stops', 'unpaired', 'uncertain_match', 'duplicate',
  'unreliable_time', 'boarding_change', 'repeated_stop', 'coverage_gap',
] as const
export type Kind = typeof kinds[number]
export type Reason = typeof reasons[number]
export type Call = [name: string, arrival: number | null, departure: number | null,
  pickup: boolean, dropoff: boolean, exact: boolean]

export interface Side {
  id: string
  agency: string
  direction: string
  headsign: string
  from: string
  to: string
  time: number
  arrival: number
  calls: Call[]
}

export interface ReportRow {
  oldDate: string
  newDate: string
  route: string
  kind: Kind
  reason: Reason
  before: Side | null
  after: Side | null
  alternatives: string[]
}

export interface ScheduleReport {
  format: 'did-my-bus-move/1'
  source: 'local' | 'synthetic' | 'archive'
  hashes: [string, string]
  board: string | null
  pairs: [string, string][]
  counts: Partial<Record<Kind, number>>
  rows: ReportRow[]
}

function object(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && Object.getPrototypeOf(value) === Object.prototype
}

function text(value: unknown, optional = false): value is string {
  return typeof value === 'string' && value.length <= 1024 && (optional || !!value.trim())
}

function oneOf<T extends string>(value: unknown, options: readonly T[]): value is T {
  return options.some(option => option === value)
}

function day(value: unknown): value is string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith('0000')) return false
  const date = new Date(value)
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value
}

function seconds(value: unknown): value is number {
  // Service-day times such as 25:05:00 are valid GTFS times.
  return typeof value === 'number' && Number.isInteger(value) && value >= 0 && value < 100 * 3600
}

function validSide(side: unknown): side is Side {
  if (!object(side) || !text(side.id) || !text(side.agency, true) || !text(side.headsign, true) ||
      !oneOf(side.direction, ['', '0', '1']) || !text(side.from) || !text(side.to) ||
      !seconds(side.time) || !seconds(side.arrival) || !Array.isArray(side.calls) ||
      side.calls.length < 2 || side.calls.length > 500) return false
  let latest = 0
  for (const call of side.calls) {
    if (!Array.isArray(call) || call.length !== 6 || !text(call[0]) ||
        typeof call[3] !== 'boolean' || typeof call[4] !== 'boolean' || typeof call[5] !== 'boolean') return false
    for (const time of [call[1], call[2]]) {
      if (time === null) continue
      if (!seconds(time) || time < latest) return false
      latest = time
    }
  }
  const first = side.calls[0], last = side.calls[side.calls.length - 1]
  return first[0] === side.from && first[2] === side.time && last[0] === side.to && last[1] === side.arrival
}

function validRow(row: unknown): row is ReportRow {
  if (!object(row) || !text(row.oldDate) || !text(row.newDate) || !text(row.route) ||
      !oneOf(row.kind, kinds) || !oneOf(row.reason, reasons) ||
      !Array.isArray(row.alternatives) || row.alternatives.length > 500) return false
  for (const id of row.alternatives) if (!text(id)) return false
  const {before, after, kind, reason} = row
  if ((before !== null && !validSide(before)) || (after !== null && !validSide(after)) ||
      (!before && !after)) return false
  if (kind === 'review') return !['same_stops', 'shared_stops', 'unpaired'].includes(reason)
  if (row.alternatives.length) return false
  if (kind === 'added') return before === null && reason === 'unpaired'
  if (kind === 'removed') return after === null && reason === 'unpaired'
  if (!before || !after) return false
  if (kind === 'stop_pattern') return reason === 'shared_stops' || reason === 'same_stops'
  if (reason !== 'same_stops' || before.calls.length !== after.calls.length) return false
  if (kind === 'earlier') return before.time > after.time
  if (kind === 'later') return before.time < after.time
  if (before.time !== after.time) return false
  // Match the engine's comparison of times and flags, independent of name formatting.
  const same = before.calls.every((call, i) => call.every((value, j) => j === 0 || value === after.calls[i][j]))
  return kind === 'unchanged' ? same : !same
}

function validReport(data: unknown): data is ScheduleReport {
  if (!object(data) || data.format !== 'did-my-bus-move/1' ||
      !oneOf(data.source, ['local', 'synthetic', 'archive']) || (data.board !== null && !text(data.board)) ||
      !Array.isArray(data.hashes) || data.hashes.length !== 2 ||
      !Array.isArray(data.pairs) || !data.pairs.length || data.pairs.length > 20_000 ||
      !object(data.counts) || !Array.isArray(data.rows) || !data.rows.length || data.rows.length > 20_000) return false
  for (const hash of data.hashes) if (typeof hash !== 'string' || !/^[a-f0-9]{64}$/.test(hash)) return false

  const dates = new Set<string>()
  for (const pair of data.pairs) {
    if (!Array.isArray(pair) || pair.length !== 2 || !day(pair[0]) || !day(pair[1]) ||
        pair[0] > pair[1] || new Date(pair[0]).getUTCDay() !== new Date(pair[1]).getUTCDay()) return false
    const key = pair.join('/')
    if (dates.has(key)) return false
    dates.add(key)
  }
  const counts = new Map<Kind, number>()
  for (const row of data.rows) {
    if (!validRow(row) || !dates.has(row.oldDate + '/' + row.newDate)) return false
    counts.set(row.kind, (counts.get(row.kind) ?? 0) + 1)
  }
  if (Object.keys(data.counts).length !== counts.size) return false
  for (const [kind, total] of counts) if (data.counts[kind] !== total) return false
  return true
}

export function parseReport(input: unknown): ScheduleReport {
  if (!validReport(input)) throw new Error('Invalid or unsupported timetable comparison report')
  return input
}
