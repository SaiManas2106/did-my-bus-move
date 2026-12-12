import { useId, useMemo, useState } from 'react'
import { ChevronDown, CircleCheck, CircleHelp, Route, TriangleAlert } from 'lucide-react'
import { checkBoarding, normalize } from './boarding.ts'
import { boardingExplanation } from './boardingText.ts'
import { clock } from './reviews.ts'
import { dateLabel, type Language } from './schedule.ts'
import type { Call, ReportRow, ScheduleReport } from './report.ts'
import './boarding.css'

type Props = {report:ScheduleReport, lang:Language}
type Choice = {line?:string, dates?:string, from?:string, to?:string, at?:number}
const words = {
  en:{
    title:'Check a departure', hint:'Does your usual departure still serve both stops?',
    scope:'Uses the full report, regardless of the filters below. Times follow the service day. 24:10 means 00:10 the next day.',
    line:'Operator and line', unknown:'Operator unspecified', dates:'Service dates', from:'From stop', to:'To stop',
    at:'Old departure', direct:'Later on a listed journey', other:'Other stops on this line',
    empty:'No exact boarding times are available in the earlier schedule for this selection.',
    warn:'Possible timetable change', quiet:'Same departure time listed', held:'Needs review', missing:'Insufficient evidence',
    nearby:'Nearby direct departures in the later schedule', earlier:'Earlier', later:'Later',
    limit:'Within two hours of the selected time. A nearby departure may be a different service.',
    split:'Separate trip records', before:'Earlier schedule', after:'Later schedule', records:'Trip IDs',
    separate:'Check with the operator before planning this journey.',
  },
  sv:{
    title:'Kontrollera en avgång', hint:'Går bussen fortfarande mellan hållplatserna vid din vanliga tid?',
    scope:'Hela rapporten används oavsett filtren nedan. Tiderna följer trafikdygnet. 24:10 betyder 00:10 nästa dag.',
    line:'Operatör och linje', unknown:'Operatör saknas', dates:'Trafikdagar', from:'Från hållplats', to:'Till hållplats',
    at:'Tidigare avgångstid', direct:'Senare på samma tur', other:'Andra hållplatser på linjen',
    empty:'Den tidigare tidtabellen saknar exakta påstigningstider för ditt val.',
    warn:'Möjlig tidtabellsändring', quiet:'Samma avgångstid finns kvar', held:'Behöver granskas', missing:'Otillräckligt underlag',
    nearby:'Direktavgångar nära vald tid i den senare tidtabellen', earlier:'Tidigare', later:'Senare',
    limit:'Inom två timmar från vald tid. En närliggande avgång kan vara en annan tur.',
    split:'Separata turer i tidtabellen', before:'Tidigare tidtabell', after:'Senare tidtabell', records:'Tur-ID',
    separate:'Kontrollera med operatören innan du planerar resan.',
  },
}

const collator = new Intl.Collator('sv',{numeric:true})
const pickup = (c:Call) => c[3] && c[5] && c[2]!==null
const dropoff = (c:Call) => c[4] && c[5] && c[1]!==null

// Use a real old journey for the initial selection. Prefer a boarding whose
// time changed, without consulting the result of the boarding check.
function example(row:ReportRow) {
  const calls = row.before?.calls
  if (!calls) return
  let end = calls.length-1
  while (end>0 && !dropoff(calls[end])) end--
  const to = normalize(calls[end][0])
  let fallback
  for (let i=0;i<end;i++) {
    const c = calls[i]
    const from = normalize(c[0])
    if (!pickup(c) || from===to) continue
    const sample = {from, to, at:c[2]!}
    const next = row.after?.calls[i]
    if (row.kind!=='review' && next && normalize(next[0])===from && pickup(next) && next[2]!==c[2]) return {...sample,rank:0}
    fallback ??= {...sample,rank:row.kind==='review' ? 2 : 1}
  }
  return fallback
}

function indexReport(report:ScheduleReport) {
  type Day = {oldDate:string, newDate:string, rows:ReportRow[], sample?:ReturnType<typeof example>}
  type Line = {agency:string, route:string, days:Map<string,Day>, dates:string, rank:number}
  const lines = new Map<string,Line>()
  let first = ''
  for (const row of report.rows) {
    const {route,oldDate,newDate} = row
    const agency = (row.before ?? row.after)!.agency
    const key = JSON.stringify([agency,route])
    const dates = oldDate+'/'+newDate
    const line:Line = lines.get(key) ?? {agency,route,days:new Map(),dates,rank:3}
    const day:Day = line.days.get(dates) ?? {oldDate,newDate,rows:[]}
    day.rows.push(row)
    if (day.sample?.rank!==0) {
      const sample = example(row)
      if (sample && sample.rank<(day.sample?.rank ?? 3)) day.sample = sample
      if (sample && sample.rank<line.rank) {
        line.rank = sample.rank
        line.dates = dates
      }
    }
    line.days.set(dates,day)
    lines.set(key,line)
    if (!first || line.rank<lines.get(first)!.rank) first = key
  }
  return {first,lines}
}

function stops(rows:ReportRow[]) {
  // Match the checker's keys, but display the first spelling in the old file.
  const origins = new Set<string>(), labels = new Map<string,string>()
  for (const side of ['before','after'] as const) {
    for (const row of rows) row[side]?.calls.forEach((c,i,calls)=>{
      const key = normalize(c[0])
      if (!labels.has(key)) labels.set(key,c[0].normalize('NFC').trim().replace(/\s+/gu,' '))
      if (side==='before' && i<calls.length-1 && pickup(c)) origins.add(key)
    })
  }
  return {origins:[...origins].sort(collator.compare),all:[...labels.keys()].sort(collator.compare),labels}
}

// Keep departures that end before the requested destination available for
// inspection. They can provide evidence of a gap, never an inferred transfer.
function boardings(rows:ReportRow[], from:string) {
  const direct = new Map<string,number>()
  const departures = new Set<number>()
  for (const {before} of rows) {
    if (!before) continue
    let first:number|undefined
    for (const [i,c] of before.calls.entries()) {
      const key = normalize(c[0])
      if (first!==undefined && key!==from && dropoff(c)) {
        direct.set(key,Math.min(first,direct.get(key) ?? first))
      }
      if (i<before.calls.length-1 && key===from && pickup(c)) {
        first ??= c[2]!
        departures.add(c[2]!)
      }
    }
  }
  return {direct,times:[...departures].sort((a,b)=>a-b)}
}

function Result({data,lang}:{data:ReturnType<typeof checkBoarding>, lang:Language}) {
  const t = words[lang]
  const {decision,reason,earlier,later,split} = data
  const Icon = decision==='quiet' ? CircleCheck : decision==='warn' ? TriangleAlert : CircleHelp
  return <div className="boarding-result" data-decision={decision} data-reason={reason} aria-live="polite" aria-atomic="true">
    <div><Icon size={20} aria-hidden/><strong>{t[decision]}</strong></div>
    <p>{boardingExplanation(reason,lang)}</p>
    {(decision==='warn' || decision==='quiet') && (earlier!==null || later!==null) &&
      <div className="boarding-nearby">
        <b>{t.nearby}</b>
        {earlier!==null && <span>{t.earlier} <strong>{clock(earlier)}</strong></span>}
        {later!==null && <span>{t.later} <strong>{clock(later)}</strong></span>}
        <small>{t.limit}</small>
      </div>}
    {split && <div className="boarding-split">
      <strong>{t.split} · {t[split.side]}</strong>
      <span>{split.stop} · {clock(split.at)}</span>
      <small>{t.separate}</small>
      <code>{t.records} · {split.incoming} / {split.outgoing}</code>
    </div>}
  </div>
}

function Form({report,lang,choice,set}:Props & {choice:Choice, set:(next:Choice)=>void}) {
  const t = words[lang]
  const {lines,first} = useMemo(()=>indexReport(report),[report])
  const line = choice.line ?? first
  const group = lines.get(line)
  const dates = choice.dates ?? group?.dates
  const day = dates && group?.days.get(dates)
  const available = useMemo(()=>stops(day ? day.rows : []),[day])
  const sample = day ? day.sample : undefined
  const from = choice.from ?? sample?.from ?? available.origins[0]
  const {direct,times} = useMemo(()=>boardings(day ? day.rows : [],from),[day,from])
  const later = available.all.filter(s=>direct.has(s))
  const other = available.all.filter(s=>s!==from && !direct.has(s))
  const to = choice.to ?? (sample?.from===from ? sample?.to : undefined) ?? later[0] ?? other[0]
  const at = choice.at ?? (sample?.from===from && sample?.to===to ? sample?.at : undefined)
    ?? direct.get(to) ?? times[0]
  const result = useMemo(()=> group && day && from && to && at!==undefined
    ? checkBoarding(report,{agency:group.agency,route:group.route,oldDate:day.oldDate,newDate:day.newDate,from,to,at})
    : null,[report,group,day,from,to,at])
  const options = (values:string[])=>values.map(v=>
    <option key={v} value={available.labels.get(v)}>{available.labels.get(v)}</option>)
  if (!group || !day) return <p>{t.empty}</p>
  return <div className="boarding-body">
    <div className="boarding-fields">
      <label>{t.line}<select aria-label={t.line} value={line} onChange={e=>set({line:e.target.value})}>
        {[...lines].sort((a,b)=>collator.compare(a[1].route,b[1].route) || collator.compare(a[1].agency,b[1].agency))
          .map(([key,l])=><option key={key} value={key}>{l.route} · {l.agency || t.unknown}</option>)}
      </select></label>
      <label>{t.dates}<select aria-label={t.dates} value={dates} onChange={e=>set({line,dates:e.target.value})}>
        {[...group.days].sort(([a],[b])=>a.localeCompare(b)).map(([key,d])=>
          <option key={key} value={key}>
            {d.oldDate!==d.newDate && dateLabel(d.oldDate,lang,d.oldDate.slice(0,4)!==d.newDate.slice(0,4))+' → '}
            {dateLabel(d.newDate,lang,true)}
          </option>)}
      </select></label>
      {from && <>
        <label>{t.from}<select aria-label={t.from} value={available.labels.get(from)}
          onChange={e=>set({line,dates,from:normalize(e.target.value)})}>
          {options(available.origins)}
        </select></label>
        <label>{t.to}<select aria-label={t.to} value={available.labels.get(to)}
          onChange={e=>set({line,dates,from,to:normalize(e.target.value),at:choice.at})}>
          {!!later.length && <optgroup label={t.direct}>{options(later)}</optgroup>}
          {!!other.length && <optgroup label={t.other}>{options(other)}</optgroup>}
        </select></label>
        <label>{t.at}<select aria-label={t.at} value={at} onChange={e=>set({line,dates,from,to,at:Number(e.target.value)})}>
          {times.map(time=><option key={time} value={time}>{clock(time)}</option>)}
        </select></label>
      </>}
    </div>
    {result ? <Result data={result} lang={lang}/> : <p>{t.empty}</p>}
    <small>{t.scope}</small>
  </div>
}

// Links from the study only identify public archive records. Start with a
// closed checker when a link cannot be reconstructed from the old timetable.
function linkedChoice(report:ScheduleReport, ride:string):Choice|undefined {
  const parsed = /^(\d+)-(\d+)-(\d+)-(\d\d:[0-5]\d)$/.exec(ride)
  if (!parsed || report.pairs.length!==1 || report.source!=='archive') return
  const [,route,a,b,time] = parsed
  const agency = 'Blekingetrafiken'
  const names = [new Set<string>(),new Set<string>()]
  let at:number|undefined
  for (const {route:r,before} of report.rows) {
    if (r!==route || before?.agency!==agency) continue
    before.calls.forEach((c,i)=>{
      const stop=before.stopIds?.[i]
      if (stop===a) {
        names[0].add(normalize(c[0]))
        if (i<before.calls.length-1 && pickup(c) && clock(c[2])===time) at=c[2]!
      }
      if (stop===b) names[1].add(normalize(c[0]))
    })
  }
  if (at===undefined || names.some(set=>set.size!==1)) return
  const [from,to] = names.map(set=>[...set][0])
  if (from!==to) return {line:JSON.stringify([agency,route]),dates:report.pairs[0].join('/'),from,to,at}
}

export function BoardingCheck({report,lang,ride}:Props & {ride?:string}) {
  const id = useId()
  const t = words[lang]
  const [state,update] = useState(()=>{
    const choice = ride && linkedChoice(report,ride)
    return {report,open:!!choice,choice:choice || {} as Choice}
  })
  const {open,choice} = state?.report===report ? state : {open:false,choice:{}}
  return <section className="boarding-check">
    <h2><button className="boarding-toggle" aria-expanded={open} aria-controls={id}
      onClick={()=>update({report,open:!open,choice})}>
      <Route size={21} aria-hidden/>
      <span>{t.title}<small>{t.hint}</small></span>
      <ChevronDown size={18} aria-hidden/>
    </button></h2>
    <div id={id} hidden={!open}>
      {open && <Form report={report} lang={lang} choice={choice} set={next=>update({report,open:true,choice:next})}/>}
    </div>
  </section>
}
