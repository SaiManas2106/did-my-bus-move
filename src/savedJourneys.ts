import {checkBoarding, normalize, type BoardingQuery, type BoardingResult} from './boarding.ts'
import {pendingPublication, type Check, type Mode, type MonitorData} from './monitor.ts'
import type {ScheduleReport} from './report.ts'
import {stockholmDay} from './schedule.ts'
import {checkedAdvice, sourceConflict, type CheckedResult} from './sourceAgreement.ts'
import {calendarIssue, earliestServiceDay, holidayService, type CalendarHold} from './serviceCalendar.ts'

// Persist the minimum recurring request. Dates, trip IDs and decisions belong
// to individual releases and must never carry over to another comparison.
export type SavedJourney = Pick<BoardingQuery,'route'|'agency'|'from'|'to'|'at'> & {
  originId:string, destinationId:string, weekday:number
}
export const storageKey = 'did-my-bus-move/saved-journeys/v1'
export const journeyLimit = 24
const byteLimit = 64 * 1024
type StoragePort = Pick<Storage,'getItem'|'setItem'|'removeItem'>
type Snapshot = string | null | false
export type StorageIssue = 'blocked'|'corrupt'|'full'|'quota'|'changed'
export type Edit = {type:'add'|'remove', journey:SavedJourney} | {type:'clear', expected:Snapshot}

export function journeyKey(j:SavedJourney) {
  return JSON.stringify([j.agency,j.route,j.originId,j.destinationId,j.weekday,j.at])
}

const text = (v:unknown):v is string => typeof v==='string' && v.length>0 && v.length<=256 &&
  v.trim()===v && !/[\p{Cc}\u202a-\u202e\u2066-\u2069]/u.test(v)

function valid(value:unknown):value is SavedJourney {
  if (!value || typeof value!=='object' || Object.keys(value).length!==8) return false
  const j=value as SavedJourney
  return text(j.agency) && text(j.route) && text(j.originId) && text(j.destinationId) &&
    j.originId!==j.destinationId && text(j.from) && text(j.to) && normalize(j.from)!==normalize(j.to) &&
    Number.isInteger(j.weekday) && j.weekday>=0 && j.weekday<=6 &&
    Number.isInteger(j.at) && j.at>=0 && j.at<360000
}

export function journeyFrom(query:BoardingQuery, result:BoardingResult):SavedJourney|null {
  if (!['warn','quiet'].includes(result.decision) || result.anchors!==1 || !result.oldId ||
      !result.originId || !result.destinationId || result.split || result.distant || sourceConflict(query,result) || calendarIssue(query,result)) return null
  const {agency,route,from,to,oldDate,newDate,at}=query
  // Keep the weekday of the GTFS service date even for a 25:00 departure.
  const weekday=new Date(oldDate+'T00:00:00Z').getUTCDay()
  if (weekday!==new Date(newDate+'T00:00:00Z').getUTCDay()) return null
  const j={agency,route,from:from.trim(),to:to.trim(),weekday,at,
    originId:result.originId,destinationId:result.destinationId}
  return valid(j) ? j : null
}

// A string snapshot is stable across renders. false means access was denied,
// which must be distinguishable from a browser with no saved entries.
export function snapshot(store?:StoragePort):Snapshot {
  try { return (store ?? window.localStorage).getItem(storageKey) }
  catch { return false }
}

export function decodeJourneys(raw:Snapshot):{items:SavedJourney[], issue:StorageIssue|null} {
  if (raw===false) return {items:[],issue:'blocked'}
  if (raw===null) return {items:[],issue:null}
  if (raw.length <= byteLimit) {
    try {
      const items:unknown=JSON.parse(raw)
      if (Array.isArray(items) && items.length<=journeyLimit && items.every(valid) &&
          new Set(items.map(journeyKey)).size===items.length) return {items,issue:null}
    } catch { /* Leave invalid content untouched until explicitly cleared. */ }
  }
  return {items:[],issue:'corrupt'}
}

// Always merge against the current value, never the list a tab first rendered.
// Clearing is destructive and must refer to the exact snapshot the user saw.
export function editJourneys(edit:Edit, store?:StoragePort):StorageIssue|null {
  try {
    const db=store ?? window.localStorage
    const raw=db.getItem(storageKey)
    let next:string|null=null
    if (edit.type==='clear') {
      if (raw!==edit.expected) return 'changed'
    } else {
      const {items,issue}=decodeJourneys(raw)
      if (issue) return issue
      if (!valid(edit.journey)) return 'corrupt'
      const index=items.findIndex(j=>journeyKey(j)===journeyKey(edit.journey))
      if (edit.type==='add') {
        if (index!==-1) return null
        if (items.length>=journeyLimit) return 'full'
        items.push(edit.journey)
      } else {
        if (index===-1) return null
        items.splice(index,1)
      }
      if (items.length) {
        next=JSON.stringify(items)
        if (next.length>byteLimit) return 'full'
      }
    }
    if (db.getItem(storageKey)!==raw) return 'changed'
    if (next===null) db.removeItem(storageKey)
    else db.setItem(storageKey,next)
    return db.getItem(storageKey)===next ? null : 'changed'
  } catch (error) {
    return error instanceof Error && error.name==='QuotaExceededError' ? 'quota' : 'blocked'
  }
}

export type SavedContext = {
  mode:Mode, data?:MonitorData, entry?:Check, report?:ScheduleReport|null, loading?:boolean
}
type Hold = CalendarHold|'loading'|'offline'|'unsupported'|'noReport'|'invalid'|'blocked'|'older'|'stale'|
  'pending'|'publication'|'waiting'|'coverage'|'identity'|'unresolved'
export type Finding = {decision:'quiet'|'warn'|'held', date:string|null, issue:Hold|null, result:CheckedResult|null}

// Consume only the selected, validated monitor report. Never send the saved
// stops to a server, or silently fall back to another report or weekday.
export function recheck(j:SavedJourney, context:SavedContext, now=Date.now()):Finding {
  const {mode,data,entry,report,loading}=context
  let date:string|null=null
  const hold=(issue:Hold, result:CheckedResult|null=null):Finding=>({decision:'held',date,issue,result})
  if (loading) return hold('loading')
  if (!valid(j) || !Number.isFinite(now) || !Number.isFinite(new Date(now).getTime())) return hold('invalid')
  if (!data || mode!==data.mode) return hold('offline')
  if (mode==='local' && data.retrying) return hold('stale')
  if (j.agency!=='Blekingetrafiken' || !data.routes.includes(j.route)) return hold('unsupported')
  const latest=data.events[0]
  if (!latest) return hold('waiting')
  if (!entry) return hold('noReport')
  if (latest.issue || entry.issue || ['failed','held'].includes(latest.status) ||
      ['held','failed'].includes(entry.status)) return hold('blocked')
  if (!entry.report || !entry.previous || !entry.version) {
    if (pendingPublication(data)) return hold('pending')
    return hold(data.events.some(e=>e.report) ? 'noReport' : 'waiting')
  }
  const index=data.events.findIndex(e=>e.id===entry.id)
  // An unchanged check can reaffirm the last release, but a reset, a new
  // edition or a same-day reissue breaks that chain even if dates coincide.
  if (index<0 || data.events.slice(0,index).some(e=>e.status!=='unchanged' ||
      e.version!==entry.version || e.digest!==entry.digest)) return hold('older')
  let start=entry.start
  if (mode==='local') {
    const today=stockholmDay(new Date(now))
    const age=now-Date.parse(latest.checked)
    const day=86400000
    if (age < -60000 || age>day || entry.version>today ||
        Date.parse(today)-Date.parse(entry.version)>7*day ||
        (data.nextCheck && now>Date.parse(data.nextCheck)+60000)) return hold('stale')
    if (pendingPublication(data)) return hold('pending')
    if (latest.published!==entry.version) return hold('publication')
    const earliest=earliestServiceDay(today,j.at)
    if (start<earliest) start=earliest
    if (start<latest.start) start=latest.start
  }
  if (!report || !report.quality || report.board!==null || !entry.inputs ||
      report.hashes.some((v,i)=>v!==entry.inputs![i]) ||
      report.quality.versions[0]!==entry.previous || report.quality.versions[1]!==entry.version) return hold('invalid')
  const day=new Date(start+'T00:00:00Z')
  day.setUTCDate(day.getUTCDate()+(j.weekday-day.getUTCDay()+7)%7)
  const wanted=day.toISOString().slice(0,10)
  if (wanted>entry.end || wanted>latest.end || entry.skipped.includes(wanted) ||
      latest.skipped.includes(wanted) || !report.pairs.some(([a,b])=>a===wanted && b===wanted)) return hold('coverage')
  date=wanted
  const query={...j,oldDate:date,newDate:date}
  const result=checkedAdvice(query,checkBoarding(report,query))
  if (result.reason==='coverage') return hold(holidayService(j.agency,date)?'holiday':'coverage')
  if (result.originId!==j.originId || result.destinationId!==j.destinationId) return hold('identity')
  const calendar=calendarIssue(query,result)
  if (calendar) return hold(calendar)
  if (result.decision==='held' || result.decision==='missing') return hold('unresolved',result)
  return {decision:result.decision,date,issue:null,result}
}
