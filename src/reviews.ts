import { conflictMembers, type QualityCase, type ReportQuality, type ScheduleReport, type Side } from './report.ts'

export type ReviewReport = ScheduleReport & { quality: ReportQuality }
export type Decision = { caseId: string, outcome: 'confirmed' | 'dismissed' | 'reopened', evidence: string, at: string }
export type Journal = { format: 'bus-review/1', digest: string, hashes: [string, string], entries: Decision[] }
export type ReviewStatus = 'open' | 'dismissed' | 'confirmed'
export const maxEvidence = 1200
export const maxJournalBytes = 4 * 1024 * 1024

export function clock(value: number | null | undefined) {
  if (value == null) return '—'
  const pad = (n: number) => String(n).padStart(2, '0')
  return pad(Math.floor(value/3600)) + ':' + pad(Math.floor(value/60)%60) + (value%60 ? ':' + pad(value%60) : '')
}

// Include the evidence, inputs, dates, scope and case membership. Even a change
// to one stop with unchanged file labels must start a separate local journal.
export async function reportDigest(report: object) {
  const bytes = new TextEncoder().encode(JSON.stringify(report))
  const hash = await crypto.subtle.digest('SHA-256', bytes)
  return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('')
}

type JournalSource = {hashes: Journal['hashes'], quality: {cases: {id:string}[]}}

export function emptyJournal(report: Pick<JournalSource,'hashes'>, digest: string): Journal {
  return {format:'bus-review/1', digest, hashes:report.hashes, entries:[]}
}

export class JournalError extends Error {
  code: 'invalid' | 'mismatch' | 'conflict' | 'limit'
  constructor(code: JournalError['code']) {
    super(code)
    this.code = code
  }
}

export function cleanEvidence(value: string) {
  const cleaned = value.trim()
  if (cleaned.length < 8 || cleaned.length > maxEvidence || /[\u0000-\u0008\u000b\u000c\u000e-\u001f]/u.test(cleaned)) {
    throw new JournalError('invalid')
  }
  return cleaned
}

export function serialize(journal: Journal) {
  const raw = JSON.stringify(journal)
  if (new TextEncoder().encode(raw).byteLength > maxJournalBytes) throw new JournalError('limit')
  return raw
}

export function readJournal(raw: string, active: Journal, cases: {id:string}[]): Journal {
  if (new TextEncoder().encode(raw).byteLength > maxJournalBytes) throw new JournalError('limit')
  let input
  try { input = JSON.parse(raw) } catch { throw new JournalError('invalid') }
  if (input?.format !== active.format || !Array.isArray(input.entries)) throw new JournalError('invalid')
  if (input.digest !== active.digest || JSON.stringify(input.hashes) !== JSON.stringify(active.hashes)) {
    throw new JournalError('mismatch')
  }
  const ids = new Set(cases.map(c => c.id))
  const state = new Map<string, ReviewStatus>()
  const entries: Decision[] = input.entries.map((entry: unknown)=>{
    if (!entry || typeof entry !== 'object') throw new JournalError('invalid')
    const {caseId,outcome,evidence,at} = entry as Decision
    if (!ids.has(caseId) || !['confirmed','dismissed','reopened'].includes(outcome) ||
        typeof evidence !== 'string' || typeof at !== 'string' || !Number.isFinite(Date.parse(at)) ||
        new Date(at).toISOString() !== at) throw new JournalError('invalid')
    const isOpen = (state.get(caseId) ?? 'open') === 'open'
    if (isOpen === (outcome === 'reopened')) throw new JournalError('invalid')
    state.set(caseId,outcome === 'reopened' ? 'open' : outcome)
    return {caseId,outcome,evidence:cleanEvidence(evidence),at}
  })
  // Restoration is append-only. A stale backup must never silently discard work.
  if (active.entries.some((old,i) => JSON.stringify(old) !== JSON.stringify(entries[i]))) {
    throw new JournalError('conflict')
  }
  return {...active, entries}
}

export function status(entry?: Decision): ReviewStatus {
  return !entry || entry.outcome === 'reopened' ? 'open' : entry.outcome
}

export function journalKey(digest: string) {
  return 'dmbm:quality:1:' + digest
}

export type StorageState = 'stored' | 'memory' | 'corrupt'
export function restore(report: JournalSource, digest: string) {
  const journal = emptyJournal(report, digest)
  let raw: string | null
  try { raw = localStorage.getItem(journalKey(digest)) }
  catch { return {journal, raw:null, storage:'memory' as StorageState} }
  try {
    const saved = raw === null ? journal : readJournal(raw,journal,report.quality.cases)
    return {journal:saved,raw,storage:'stored' as StorageState}
  } catch {
    return {journal,raw,storage:'corrupt' as StorageState}
  }
}

export type Session = ReturnType<typeof restore>
export function persist(current: Session, journal: Journal, erase = false): Session {
  const key = journalKey(current.journal.digest)
  if (current.storage === 'corrupt' && !erase) throw new JournalError('invalid')
  if (journal.digest !== current.journal.digest) throw new JournalError('mismatch')
  const raw = erase ? null : serialize(journal)
  try {
    if (localStorage.getItem(key) !== current.raw) throw new JournalError('conflict')
    if (raw === null) localStorage.removeItem(key)
    else localStorage.setItem(key,raw)
    return {journal,raw,storage:'stored'}
  } catch (error) {
    if (error instanceof JournalError) throw error
    if (erase && current.raw !== null) throw new JournalError('conflict')
    return {journal,raw:current.raw,storage:'memory'}
  }
}

export function freshness(report: ReviewReport, today: string) {
  const [first, last] = report.quality.versions
  const days = (v: string|null) => v && /^\d{4}-\d{2}-\d{2}$/.test(v) && Number.isFinite(Date.parse(v)) &&
    new Date(v).toISOString().slice(0,10) === v ? (Date.parse(today)-Date.parse(v))/86400000 : null
  const earlierAge = days(first), age = days(last)
  if (report.quality.coverage[1][1] && report.quality.coverage[1][1] < today) return 'expired'
  if (report.pairs.every(([,end])=>end < today)) return 'past'
  if (age === null || earlierAge === null) return 'unknown'
  if (age < 0 || earlierAge < age) return 'chronology'
  // A local, visible caution threshold. An ISO version is not a publication timestamp.
  return age > 7 ? 'old' : 'dated'
}

export function members(report: ReviewReport, item: QualityCase, side: 'before'|'after') {
  return item.rows.map(i=>report.rows[i][side]).filter((s):s is Side => s !== null)
}

export function variants(report: ReviewReport, item: QualityCase) {
  if (!item.conflict) return []
  const {index} = item.conflict
  const groups = new Map<string, Side[]>()
  for (const trip of conflictMembers(report,item)) {
    const key = JSON.stringify([trip.stopIds?.[index],trip.calls[index]])
    const group = groups.get(key)
    if (group) group.push(trip)
    else groups.set(key,[trip])
  }
  return [...groups.values()]
}
