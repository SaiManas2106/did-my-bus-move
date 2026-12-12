import { parseReport, type ReportRow, type ScheduleReport } from './report.ts'
import { stockholmDay } from './schedule.ts'

export type Mode = 'demo' | 'local'
const states = ['baseline', 'unchanged', 'updated', 'reissued', 'held', 'failed'] as const
const issues = ['source', 'invalid', 'outdated', 'future', 'reversed', 'coverage', 'integrity', 'comparison', 'storage'] as const
export type Status = typeof states[number]
export type Issue = typeof issues[number]
export type Diagnostic = {kind:'missing'|'drop'|'surge', date:string, route:string, old:number, new:number}
export type Check = {
  resetFrom?:string
  id:string, checked:string, status:Status, version:string|null, previous:string|null, digest:string|null,
  published:string|null, start:string, end:string, issue:Issue|null, report:boolean, skipped:string[], diagnostics:Diagnostic[]
  inputs:[string,string]|null
}
export interface MonitorData {
  format:'bus-monitor/1'
  mode:Mode
  routes:string[]
  days:number
  intervalMinutes:number|null
  nextCheck:string|null
  retrying?:boolean
  latestPublication?:string
  events:Check[]
}

function object(value:unknown): value is Record<string,unknown> {
  return value !== null && typeof value === 'object' && Object.getPrototypeOf(value) === Object.prototype
}

function iso(value:unknown, stamp = false): value is string {
  if (typeof value !== 'string' || value.length !== (stamp ? 20 : 10) || value.startsWith('0000')) return false
  const date = stamp ? value : value + 'T00:00:00Z'
  const n = Date.parse(date)
  return Number.isFinite(n) && new Date(n).toISOString().replace('.000Z','Z') === date && date.endsWith('Z')
}

function amount(n:unknown): n is number {
  return typeof n === 'number' && Number.isSafeInteger(n) && n >= 0
}

function hash(value:unknown) {
  return typeof value==='string' && /^[0-9a-f]{64}$/.test(value)
}

function check(value:unknown, routes:Set<string>): value is Check {
  if (!object(value) || typeof value.id !== 'string' || !/^[0-9a-f]{24}$/.test(value.id) ||
      !iso(value.checked, true) || !states.some(s=>s === value.status) ||
      (value.version !== null && !iso(value.version)) || (value.previous !== null && !iso(value.previous)) ||
      (value.published !== null && !iso(value.published)) ||
      (value.digest !== null && !hash(value.digest)) ||
      !iso(value.start) || !iso(value.end) || value.end < value.start ||
      (value.issue !== null && !issues.some(s=>s === value.issue)) ||
      typeof value.report !== 'boolean' || !Array.isArray(value.skipped) || value.skipped.length > 20_000 ||
      !Array.isArray(value.diagnostics) || value.diagnostics.length > 20000) return false
  const {start, end} = value
  const {status, issue, version, previous, report, inputs} = value
  if ('resetFrom' in value && (status!=='baseline' || !iso(value.resetFrom) ||
      typeof version!=='string' || value.resetFrom>version)) return false
  if ((status==='failed' || status==='held') !== (issue!==null)) return false
  if (report !== (status==='updated' || status==='reissued' || (status==='held' && issue==='coverage'))) return false
  if (status!=='held' && status!=='failed' && (!version || !value.digest)) return false
  if ((status==='baseline' && previous!==null) || (status==='unchanged' && version!==previous)) return false
  if (report) {
    if (!version || !previous || !value.digest || version<previous ||
        (status==='updated' && previous===version) || (status==='reissued' && previous!==version) ||
        !Array.isArray(inputs) || inputs.length!==2 || !hash(inputs[0]) || !hash(inputs[1])) return false
  } else if (inputs!==null) return false
  const inRange = (v:unknown) => iso(v) && start <= v && v <= end
  if (new Set(value.skipped).size !== value.skipped.length) return false
  for (const date of value.skipped) if (!inRange(date)) return false
  if ((value.diagnostics.length>0)!==(issue==='coverage')) return false
  const seen = new Set<string>()
  for (const row of value.diagnostics) {
    if (!object(row) || !['missing','drop','surge'].some(k=>k === row.kind) ||
        typeof row.route !== 'string' || !routes.has(row.route) || !inRange(row.date) ||
        !amount(row.old) || !amount(row.new) || row.old===row.new ||
        value.skipped.includes(row.date) || seen.has(row.date+'/'+row.route)) return false
    const expected = !row.old || !row.new ? 'missing' : row.new*2<=row.old ? 'drop' : row.new>=row.old*2 ? 'surge' : null
    if (expected!==row.kind) return false
    seen.add(row.date+'/'+row.route)
  }
  return true
}

function manifest(value:unknown, mode:Mode): value is MonitorData {
  if (!object(value) || value.format !== 'bus-monitor/1' || value.mode !== mode ||
      !amount(value.days) || !value.days || value.days > 20_000 ||
      (value.intervalMinutes !== null && (!amount(value.intervalMinutes) || value.intervalMinutes<60 || value.intervalMinutes>1440)) ||
      (value.nextCheck !== null && !iso(value.nextCheck, true)) ||
      !Array.isArray(value.routes) || !value.routes.length || value.routes.length > 500 ||
      !Array.isArray(value.events) || value.events.length > 60) return false
  if ((value.nextCheck===null)!==(value.intervalMinutes===null) ||
      (mode==='demo' && value.nextCheck!==null)) return false
  if ('retrying' in value && (typeof value.retrying!=='boolean' || !value.nextCheck)) return false
  if ('latestPublication' in value && (mode!=='local' || !iso(value.latestPublication))) return false
  const routes = new Set<string>()
  for (const route of value.routes) {
    if (typeof route !== 'string' || !route.trim() || route.length > 100 || routes.has(route)) return false
    routes.add(route)
  }
  const ids = new Set<string>()
  let latest = ''
  for (const event of value.events) {
    if (!check(event, routes) || ids.has(event.id) || (latest && event.checked > latest)) return false
    if ((Date.parse(event.end)-Date.parse(event.start))/86400000+1!==value.days) return false
    ids.add(event.id)
    latest = event.checked
  }
  return true
}

export function parseMonitor(value:unknown, mode:Mode): MonitorData {
  if (!manifest(value, mode)) throw new Error('Invalid monitor manifest')
  return value
}

export function monitorReport(value:unknown, event:Check, routes:string[]):ScheduleReport {
  const report = parseReport(value)
  const scope = new Set(routes)
  const skipped = new Set(event.skipped)
  const days = (Date.parse(event.end)-Date.parse(event.start))/86400000 + 1
  if (!event.report || !report.quality || !event.version || !event.previous || report.board !== null ||
      !event.inputs || report.hashes.some((hash,i)=>hash!==event.inputs![i]) ||
      report.quality.versions[0] !== event.previous || report.quality.versions[1] !== event.version ||
      report.pairs.length + skipped.size !== days ||
      report.pairs.some(([a,b])=>a!==b || a<event.start || a>event.end || skipped.has(a)) ||
      report.rows.some(row=>!scope.has(row.route) ||
        [row.before,row.after].some(side=>side && side.agency!=='Blekingetrafiken'))) {
    throw new Error('Report outside monitor scope')
  }
  return report
}

export function selectedCheck(data:MonitorData, selected:string) {
  return data.events.find(e=>e.id===selected) ?? data.events.find(e=>e.report) ?? data.events[0]
}

export function pendingPublication({mode,events,latestPublication}:MonitorData) {
  const version = events[0]?.version
  if (mode!=='local' || !version) return null
  // Missing metadata cannot clear a previously observed publication gap.
  const recent = events.find(e=>e.published)?.published
  const published = latestPublication && (!recent || latestPublication>recent) ? latestPublication : recent
  return published && published>version ? published : null
}

export function firstPendingObservation(data:MonitorData) {
  const published = pendingPublication(data)
  if (!published) return null
  const {events} = data
  for (let i=events.length-1; i>=0; i--) {
    if (events[i].published===published) return events[i].checked
  }
  return null
}

export function calendarOffset(day:string|undefined, checked:string) {
  if (!iso(day) || !iso(checked,true)) return null
  // Compare calendar dates, avoiding 23- and 25-hour days in Stockholm.
  return (Date.parse(day) - Date.parse(stockholmDay(new Date(checked)))) / 86400000
}

type Movement = {row:ReportRow, index:number, from:number, to:number, arrival:boolean}

// For a through journey, the first departure may stay put while a later
// stop moves. Only compare aligned, exact times with the same access.
function movement(row:ReportRow):Movement|null {
  const {before,after} = row
  if (!before || !after || !['earlier','later','changed'].includes(row.kind)) return null
  for (let i=0; i<before.calls.length; i++) {
    const a=before.calls[i], b=after.calls[i]
    if (!a[5] || !b[5]) continue
    if (i<before.calls.length-1 && a[3] && b[3] && a[2]!==null && b[2]!==null && a[2]!==b[2]) {
      return {row, index:i, from:a[2], to:b[2], arrival:false}
    }
    if (i>0 && a[4] && b[4] && a[1]!==null && b[1]!==null && a[1]!==b[1]) {
      return {row, index:i, from:a[1], to:b[1], arrival:true}
    }
  }
  return null
}

function totals() {
  return {times:0, stops:0, single:0, held:0, same:0}
}

export function summarize(report:ScheduleReport, route = '') {
  const byRoute = new Map<string,ReturnType<typeof totals>>()
  const counts = totals()
  const days = new Set<string>()
  const shifts:Movement[] = []
  for (const row of report.rows) {
    const line = byRoute.get(row.route) ?? totals()
    const key = row.kind==='stop_pattern' ? 'stops' : row.kind==='review' ? 'held' :
      row.kind==='added'||row.kind==='removed' ? 'single' : row.kind==='unchanged' ? 'same' : 'times'
    line[key]++
    byRoute.set(row.route,line)
    if (route && row.route!==route) continue
    counts[key]++
    if (key!=='same' && key!=='held') days.add(row.newDate)
    const change = movement(row)
    if (change) shifts.push(change)
  }
  const cases = report.quality?.cases.filter(c=>!route || c.route===route)
  return {counts, byRoute, days:[...days].sort(), shifts, cases}
}
