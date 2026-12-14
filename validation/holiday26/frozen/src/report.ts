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
  stopIds?: string[]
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

type Bounds = [start: string | null, end: string | null]
const caseKinds = ['conflict', 'duplicate', 'coverage', 'ambiguous', 'timing', 'notice'] as const

export interface QualityCase {
  id: string
  kind: typeof caseKinds[number]
  route: string
  agency: string
  oldDate: string
  newDate: string
  rows: number[]
  conflict: {side: 'before' | 'after', index: number} | null
  counts: [number, number | null, number | null, number] | null
  notice: {stop: string, previous: string | null, time: string, url: string} | null
}

export interface ReportQuality {
  versions: [string | null, string | null]
  coverage: [Bounds, Bounds]
  cases: QualityCase[]
}

export interface ThroughLink {
  side:'before'|'after'
  oldDate:string
  newDate:string
  agency:string
  route:string
  incoming:string
  outgoing:string
  stopId:string
}

export interface ScheduleReport {
  format: 'did-my-bus-move/1'
  source: 'local' | 'synthetic' | 'archive'
  hashes: [string, string]
  board: string | null
  pairs: [string, string][]
  counts: Partial<Record<Kind, number>>
  rows: ReportRow[]
  quality?: ReportQuality
  through?: ThroughLink[]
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
  if ('stopIds' in side) {
    if (!Array.isArray(side.stopIds) || side.stopIds.length !== side.calls.length) return false
    for (const id of side.stopIds) if (!text(id)) return false
  }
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

function bounds(value: unknown): value is Bounds {
  return Array.isArray(value) && value.length === 2 &&
    (value[0] === null || day(value[0])) && (value[1] === null || day(value[1])) &&
    (!value[0] || !value[1] || value[0] <= value[1])
}

function covers([first, last]: Bounds, date: string) {
  return (!first || first <= date) && (!last || date <= last)
}

function validNotice(value: unknown): value is NonNullable<QualityCase['notice']> {
  const clock = (v: unknown) => text(v) && /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(v)
  return object(value) && text(value.stop) && (value.previous === null || clock(value.previous)) &&
    clock(value.time) && text(value.url) &&
    /^https:\/\/(?:www\.)?blekingetrafiken\.se\/[^?#\\\s]+$/.test(value.url)
}

function label(name:string) {
  return name.normalize('NFC').trim().replace(/\s+/g, ' ').toLowerCase()
}

// These public stop names differ in the announcement and GTFS. Keep the
// explicit aliases in sync with validation/archive/replay.py. Never use a
// substring or the nearest departure to justify attaching a journey.
const aliases = new Map([
  ['Ryd bussterminal','Ryd terminal'], ['Karlshamn','Karlshamn Resecentrum'],
  ['Karlshamns resecentrum','Karlshamn station'], ['Sölvesborgs resecentrum','Sölvesborg station'],
  ['Verkö färjeterminal','Verkö färjeterminalen'], ['Hasslö Horn','Hasslö Horn kyrka'],
  ['Fur','Fur sjukhus'], ['Ronneby resecentrum','Ronneby station'],
  ['Bräkne-Hoby','Bräkne-Hoby station'], ['Hörviks hamn','Hörvik hamn'],
])

function validNoticeLink(rows: ReportRow[], notice: NonNullable<QualityCase['notice']>) {
  if (!rows.length) return true
  if (!notice.previous || rows.length !== 1 || rows[0].kind !== 'unchanged') return false
  const [hours, minutes] = notice.previous.split(':').map(Number)
  const clock = hours * 3600 + minutes * 60
  const stop = label(notice.stop)
  const alias = label(aliases.get(notice.stop) ?? notice.stop)
  return [rows[0].before, rows[0].after].every(trip => trip && trip.calls.some(
    ([name,,dep,pickup,,exact], i) => i < trip.calls.length - 1 && pickup && exact && dep === clock &&
      (label(name) === stop || label(name) === alias)))
}

// A single connected review case can contain several duplicate departures
// and other unpaired trips. Compare calls only within a single departure.
function duplicateEvidence(rows: ReportRow[]) {
  let first: {side:'before'|'after', index:number, group:Side[]} | null = null
  for (const side of ['before', 'after'] as const) {
    const groups = new Map<string, Side[]>()
    for (const row of rows) {
      if (row.reason !== 'duplicate') continue
      if (row.before && row.after) return null
      const current = row[side]
      if (!current) continue
      const key = JSON.stringify([label(current.from), label(current.to), current.time])
      const group = groups.get(key)
      if (group) group.push(current)
      else groups.set(key, [current])
    }
    // Visit the groups in engine order, preferring the earlier file on ties.
    for (const group of groups.values()) {
      if (group.length < 2) return null
      const ref = group.reduce((a,b) => a.calls.length >= b.calls.length ? a : b)
      for (const current of group) {
        if (current === ref) continue
        for (let i = 0; i < ref.calls.length && (!first || i < first.index); i++) {
          if (!current.calls[i] || ref.stopIds![i] !== current.stopIds![i] ||
              ref.calls[i].some((value, j) => current.calls[i][j] !== value)) {
            first = {side, index:i, group}
            break
          }
        }
      }
    }
  }
  return {first}
}

export function conflictMembers(report: ScheduleReport, item: QualityCase): Side[] {
  if (!item.conflict) return []
  const found = duplicateEvidence(item.rows.map(i => report.rows[i]))?.first
  return found && found.side === item.conflict.side && found.index === item.conflict.index ? found.group : []
}

type LineCounts = [before: number, after: number]

function validCoverage(counts:unknown, observed:LineCounts, filtered:boolean,
                       start:string, end:string, oldBounds:Bounds, newBounds:Bounds) {
  const count = (n: unknown) => typeof n === 'number' && Number.isSafeInteger(n) && n >= 0
  if (!Array.isArray(counts) || counts.length !== 4) return false
  const [oldStart, newStart, oldEnd, newEnd] = counts
  if (!count(oldStart) || !count(newEnd) || (newStart !== null && !count(newStart)) ||
      (oldEnd !== null && !count(oldEnd))) return false
  if (filtered ? oldStart < observed[0] || newEnd < observed[1]
    : oldStart !== observed[0] || newEnd !== observed[1]) return false
  // Null denotes unavailable evidence, never a count of zero. Partial feed
  // bounds do not establish that an optional day was covered.
  const plausible = (span:Bounds, date:string, value:number|null) =>
    value === null ? span.includes(null) || !covers(span, date) : covers(span, date)
  if (!plausible(oldBounds, end, oldEnd) || !plausible(newBounds, start, newStart)) return false
  if ((oldStart === 0) === (newEnd === 0)) return false
  if (start === end) return oldStart === oldEnd && newStart === newEnd
  return oldStart === 0 ? newStart > 0 && oldEnd !== 0 : oldEnd > 0 && newStart !== 0
}

function validQuality(data: unknown, report: ScheduleReport): data is ReportQuality {
  if (!object(data) || !Array.isArray(data.versions) || data.versions.length !== 2 ||
      !Array.isArray(data.coverage) || data.coverage.length !== 2 ||
      !bounds(data.coverage[0]) || !bounds(data.coverage[1]) ||
      !Array.isArray(data.cases) || data.cases.length > 20_000) return false
  for (const version of data.versions) if (version !== null && !text(version)) return false
  const [oldBounds, newBounds] = data.coverage
  const sameFile = report.hashes[0] === report.hashes[1]
  if (sameFile && (data.versions[0] !== data.versions[1] ||
      oldBounds[0] !== newBounds[0] || oldBounds[1] !== newBounds[1])) return false
  const pairs = new Set<string>()
  for (const [start, end] of report.pairs) {
    if (!covers(oldBounds, start) || !covers(newBounds, end)) return false
    pairs.add(start + '/' + end)
  }

  const trips = new Set<string>()
  const counts = new Map<string, LineCounts>()
  const outstanding = new Set<number>()
  const candidates = new Set<string>()
  for (const [index, row] of report.rows.entries()) {
    if (row.kind === 'review') outstanding.add(index)
    if (row.before && row.after) {
      if (row.before.agency !== row.after.agency) return false
      if (row.reason === 'same_stops' && (row.before.calls.length !== row.after.calls.length ||
          row.before.calls.some((c,i)=>label(c[0]) !== label(row.after!.calls[i][0])))) return false
    }
    for (const side of ['before','after'] as const) {
      const trip = row[side]
      if (!trip) continue
      const id = JSON.stringify([row.oldDate, row.newDate, side, trip.id])
      candidates.add(JSON.stringify([row.oldDate,row.newDate,row.route,trip.agency,side,trip.id]))
      if (!trip.stopIds || trips.has(id)) return false
      trips.add(id)
      const line = JSON.stringify([row.oldDate, row.newDate, row.route, trip.agency])
      const totals = counts.get(line) ?? [0, 0]
      totals[side === 'before' ? 0 : 1]++
      counts.set(line, totals)
    }
  }

  if (report.board===null) for (const row of report.rows) {
    if (row.reason!=='uncertain_match' || !row.alternatives.length) continue
    const agency=(row.before??row.after)!.agency
    if ((row.before && row.after) || new Set(row.alternatives).size!==row.alternatives.length ||
        row.alternatives.some(id=>!candidates.has(JSON.stringify([
          row.oldDate,row.newDate,row.route,agency,row.before?'after':'before',id
        ])))) return false
  }
  const ids = new Set<string>()
  for (const item of data.cases) {
    if (!object(item) || !oneOf(item.kind, caseKinds) ||
        !text(item.id) || ids.has(item.id) || !text(item.route) || !text(item.agency, true) ||
        !text(item.oldDate) || !text(item.newDate) || !pairs.has(item.oldDate + '/' + item.newDate) ||
        !Array.isArray(item.rows) || item.rows.length > report.rows.length) return false
    const notice = item.kind === 'notice'
    if (!(notice ? /^n[1-9]\d{0,6}$/ : /^c[1-9]\d{0,6}$/).test(item.id)) return false
    ids.add(item.id)
    if ((!notice && item.notice !== null) ||
        (item.kind === 'conflict' ? !object(item.conflict) : item.conflict !== null) ||
        (item.kind !== 'coverage' && item.counts !== null)) return false

    const rows: ReportRow[] = []
    const seen = new Set<number>()
    for (const index of item.rows) {
      if (!Number.isInteger(index) || index < 0 || index >= report.rows.length || seen.has(index)) return false
      seen.add(index)
      const row = report.rows[index]
      if (row.route !== item.route || row.oldDate !== item.oldDate || row.newDate !== item.newDate ||
          (row.before && row.before.agency !== item.agency) || (row.after && row.after.agency !== item.agency)) return false
      if (!notice && !outstanding.delete(index)) return false
      rows.push(row)
    }
    if (notice) {
      if (!validNotice(item.notice) || !validNoticeLink(rows, item.notice)) return false
      continue
    }
    if (!rows.length) return false
    const reasons = new Set(rows.map(row => row.reason))
    if (reasons.has('coverage_gap')) {
      const key = JSON.stringify([item.oldDate, item.newDate, item.route, item.agency])
      if (sameFile || item.kind !== 'coverage' || reasons.size !== 1 ||
          !validCoverage(item.counts, counts.get(key)!, !!report.board,
                         item.oldDate, item.newDate, oldBounds, newBounds)) return false
    } else if (reasons.has('duplicate')) {
      const evidence = duplicateEvidence(rows)
      if (!evidence) return false
      if (evidence.first) {
        if (item.kind !== 'conflict' || !object(item.conflict) || item.conflict.index !== evidence.first.index ||
            item.conflict.side !== evidence.first.side) return false
      } else if (item.kind !== 'duplicate') return false
    } else if (item.kind !== (reasons.size === 1 && reasons.has('unreliable_time') ? 'timing' : 'ambiguous')) return false
  }
  return outstanding.size === 0
}

// An explicit type 4 link is useful only inside its dated, unfiltered line.
// Check the projected records again on import, including competing edges.
// The engine can retain a type 4 link into the start of one timed circuit.
// Keep these checks in sync with engine.through._outgoing_platform.
function validOnwardPlatform(t:Side,stop:string) {
  const ids=t.stopIds!
  if(ids[0]!==stop) return false
  const visit=ids.indexOf(stop,1)
  if(visit<0) return true
  const start=t.calls[0], back=t.calls[visit]
  if(visit<2 || visit===ids.length-1 || new Set(ids).size!==ids.length-1 ||
      !start[3] || start[4] || start[0]!==back[0]) return false
  let previous=-1
  for(const [,arrival,departure,,,exact] of t.calls.slice(0,visit+1)) {
    if(!exact || arrival===null || departure===null || arrival<previous || departure<arrival) return false
    previous=departure
  }
  return back[1]!==null && back[1]>t.time
}

function validThrough(report:ScheduleReport) {
  const links=report.through
  if (!report.quality || report.board!==null || !Array.isArray(links) || links.length>report.rows.length*2) return false
  const key=(side:string,a:string,b:string,id:string)=>JSON.stringify([side,a,b,id])
  const records = new Map<string,{trip:Side,route:string}>()
  const boundaryIds=new Set(links.map(l=>l?.stopId))
  const boundaries=new Map<string,string>()
  for (const row of report.rows) {
    for (const side of ['before','after'] as const) {
      const trip=row[side]
      if (!trip) continue
      for (const [i,id] of trip.stopIds!.entries()) {
        if (!boundaryIds.has(id)) continue
        const k=JSON.stringify([side,row.oldDate,row.newDate,row.route,trip.agency,id])
        const name=label(trip.calls[i][0])
        if (boundaries.has(k) && boundaries.get(k)!==name) return false
        boundaries.set(k,name)
      }
      if (row.kind==='review' && (row.reason!=='uncertain_match'||!row.alternatives.length)) continue
      records.set(key(side,row.oldDate,row.newDate,trip.id),{trip,route:row.route})
    }
  }
  const edges=new Map<string,string>(), inbound=new Set<string>()
  for (const link of links) {
    if (!object(link) || !oneOf(link.side,['before','after']) || !text(link.incoming) ||
        !text(link.outgoing) || !text(link.stopId) || !text(link.agency) || !text(link.route) ||
        !day(link.oldDate) || !day(link.newDate) || Object.keys(link).length!==8) return false
    const a=key(link.side,link.oldDate,link.newDate,link.incoming)
    const b=key(link.side,link.oldDate,link.newDate,link.outgoing)
    const left=records.get(a), right=records.get(b)
    if (a===b || edges.has(a) || inbound.has(b) || !left || !right ||
        left.route!==link.route || right.route!==link.route ||
        left.trip.agency!==link.agency || right.trip.agency!==link.agency) return false
    const t=left.trip, u=right.trip, stop=link.stopId
    const arrival=t.calls.at(-1)!, departure=u.calls[0]
    if (t.stopIds!.indexOf(stop)!==t.calls.length-1 || !validOnwardPlatform(u,stop) ||
        label(arrival[0])!==label(departure[0]) || !arrival[5] || !departure[5] ||
        (arrival[2]??t.arrival)>(departure[1]??u.time) || u.time-t.arrival>1800) return false
    edges.set(a,b)
    inbound.add(b)
  }
  // Each leg has at most one neighbour in either direction. A cycle has no root.
  let visited=0
  for (const start of edges.keys()) {
    if (inbound.has(start)) continue
    for (let node=start;edges.has(node);node=edges.get(node)!) visited++
  }
  return visited===edges.size
}

export function parseReport(input: unknown): ScheduleReport {
  if (!validReport(input) || ('quality' in input && !validQuality(input.quality, input)) ||
      ('through' in input && !validThrough(input))) {
    throw new Error('Invalid or unsupported timetable comparison report')
  }
  return input
}
