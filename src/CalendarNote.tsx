import { CalendarDays } from 'lucide-react'
import { dateLabel, holiday, type Language } from './schedule.ts'
import { holidayService, serviceMoment, type CalendarHold } from './serviceCalendar.ts'
import { clock } from './reviews.ts'
import type { BoardingQuery, BoardingResult } from './boarding.ts'
import type { ScheduleReport } from './report.ts'
import './calendarNote.css'

const schoolURL = 'https://www.ronneby.se/forskola--skola/grundskola-och-anpassad-grundskola/lasarstider--ledighet/lasarstider-grundskola.html'
const schoolPDF = 'https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_250_260810_270613_Tillganglig.pdf#page=1'
const words = {
  en:{
    saturdayNoNight:'Saturday timetable without night buses',
    sundayWithNight:'Sunday timetable with night buses',
    saturday:'Saturday timetable', sunday:'Sunday timetable',
    school:'Check the school-day restriction on the 07:24 before relying on this comparison.',
    holiday:'The archive lists a pickup after midnight. The holiday notice excludes night buses. Check whether this trip is affected.',
    clock:'A clock change makes the local departure time uncertain. Check the operator’s journey planner.',
    boarded:'Boarding date', service:'Service date', notice:'Holiday notice', schoolLink:'Ronneby school calendar',
    proof:'Check a dated example', teacher:'27 Nov · 250 · 07:24',
    pdf:'Line 250 timetable', records:'Direct records at', edition:'File dated', none:'None',
    caution:'Each ID identifies a timetable record. The count cannot establish how many buses ran.',
    gap:'Line 600 has 44 trip records on 23 December and none on the 24th in either edition. We cannot carry the Wednesday departures over to Thursday.',
    exceptions:'The holiday rules apply to the service date. A time after 24:00 falls on a later calendar day.',
  },
  sv:{
    saturdayNoNight:'Lördagstrafik utan nattbussar',
    sundayWithNight:'Söndagstrafik med nattbussar',
    saturday:'Lördagstrafik', sunday:'Söndagstrafik',
    school:'Kontrollera skoldagsvillkoret för avgången 07:24 innan du använder jämförelsen.',
    holiday:'Arkivet visar en avgång efter midnatt. Enligt helginformationen går inga nattbussar. Kontrollera om turen berörs.',
    clock:'Tidsomställningen gör den lokala avgångstiden osäker. Kontrollera tiden i reseplaneraren.',
    boarded:'Påstigningsdatum', service:'Trafikdag', notice:'Helginformation', schoolLink:'Läsårstider i Ronneby',
    proof:'Granska ett exempel', teacher:'27 nov · 250 · 07:24',
    pdf:'Tidtabell för linje 250', records:'Direkta turposter kl.', edition:'Fil från', none:'Inga',
    caution:'Varje id avser en post i tidtabellen. Antalet visar inte hur många bussar som körde.',
    gap:'I båda filerna har linje 600 44 turer den 23 december och inga den 24 december. Onsdagens avgångar kan inte antas gälla på torsdagen.',
    exceptions:'Helgreglerna gäller trafikdagen. Tider efter 24:00 avser ett senare kalenderdatum.',
  },
}

export function calendarExplanation(issue:CalendarHold,lang:Language) {
  return words[lang][issue]
}

type Props = {
  lang:Language, date:string, agency:string, route:string, at:number,
  issue?:string|null, earlier?:number|null, later?:number|null
}

export function CalendarNote({lang,date,agency,route,at,issue,earlier,later}:Props) {
  if (agency!=='Blekingetrafiken') return null
  const t=words[lang]
  const pattern=holidayService(agency,date)
  const school=issue==='school' && route==='250'
  const times=[...new Set([at,earlier,later].filter((v):v is number=>v!=null && v>=86400))]
  if (!pattern && !school && !times.length) return null
  return <div className="calendar-note">
    <CalendarDays size={17} aria-hidden/>
    <div>
      {pattern && <p>{t.service} · <time dateTime={date}>{dateLabel(date,lang,true)}</time>
        {' · '}{t[pattern]} · <a href={holiday} target="_blank" rel="noopener noreferrer">{t.notice}</a></p>}
      {school && <><a href={schoolURL} target="_blank" rel="noopener noreferrer">{t.schoolLink}</a>
        {' · '}<a href={schoolPDF} target="_blank" rel="noopener noreferrer">{t.pdf}</a></>}
      {times.map(seconds=>{
        const m=serviceMoment(date,seconds)
        if (m.instant===null) return null
        return <p key={seconds}><b>{clock(seconds)} → {m.clock}</b> · {t.boarded}{' '}
          <time dateTime={m.day}>{dateLabel(m.day,lang,true)}</time></p>
      })}
    </div>
  </div>
}

// Show all matching archive records for these case studies, even when a
// duplicate or calendar conflict prevents the app from selecting one.
export function CalendarRecords({lang,report,query,result}:{
  lang:Language, report:ScheduleReport, query:BoardingQuery, result:BoardingResult
}) {
  const {originId,destinationId}=result
  const versions=report.quality?.versions
  if (!originId || !destinationId || !versions?.[0] || !versions[1]) return null
  const t=words[lang]
  function records(side:'before'|'after',from:string,to:string) {
    const matches:string[]=[]
    for (const row of report.rows) {
      const trip=row[side]
      if (row.route!==query.route || row.oldDate!==query.oldDate || row.newDate!==query.newDate ||
          trip?.agency!==query.agency || !trip.stopIds) continue
      const ids=trip.stopIds, i=ids.indexOf(from), j=ids.indexOf(to)
      if (i<0 || j<=i || ids.lastIndexOf(from)!==i || ids.lastIndexOf(to)!==j) continue
      const start=trip.calls[i], end=trip.calls[j]
      if (start[2]===query.at && start[3] && start[5] && end[4] && end[5] && end[1]!==null) matches.push(trip.id)
    }
    return matches.sort()
  }
  const before=records('before',originId,destinationId)
  const after=records('after',originId,destinationId)
  return <details className="calendar-records" key={[query.route,originId,destinationId,query.at,query.oldDate,query.newDate].join('/')}>
    <summary>{t.records} {clock(query.at)} · {before.length} → {after.length}</summary>
    <small>{t.caution}</small>
    {[before,after].map((ids,index)=><div key={index}>
      <strong>{t.edition} {dateLabel(versions[index]!,lang,true)}</strong>
      <code>{ids.join(' · ') || t.none}</code>
    </div>)}
  </details>
}

export function CalendarExamples({sample,lang,choose}:{sample?:string,lang:Language,choose:(ride:string)=>void}) {
  if (sample!=='holiday' && sample!=='school') return null
  const t=words[lang]
  const examples=sample==='school'
    ? [['250-740000368-740000069-07:24',t.teacher]]
    : [['600-740000069-740020510-05:28','23','600','05:28'],
       ['150-740000104-740023372-25:05','24','150','25:05'],
       ['150-740000104-740023372-25:05','25','150','25:05'],
       ['1-740032193-740031870-05:16','25','1','05:16'],
       ['150-740000104-740023372-25:05','31','150','25:05']]
      .map(([ride,day,route,time])=>[ride+'-2026-12-'+day,day+(lang==='en'?' Dec':' dec')+' · '+route+' · '+time])
  return <div className="calendar-examples">
    <strong>{t.proof}</strong>
    <div>{examples.map(([ride,label])=><button type="button" key={ride} onClick={()=>choose(ride)}>{label}</button>)}</div>
    {sample==='holiday' && <small>{t.gap} {t.exceptions}</small>}
  </div>
}
