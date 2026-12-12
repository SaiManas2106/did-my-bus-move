import { useState } from 'react'
import { ArrowRight, ChevronDown, ExternalLink, GitFork, MapPin, Rows3 } from 'lucide-react'
import { conflictMembers, type QualityCase, type Side } from './report.ts'
import { clock, members, variants, type ReviewReport } from './reviews.ts'
import { dateLabel, type Language } from './schedule.ts'
import { qualityText } from './qualityText.ts'

type Props = { report:ReviewReport, item:QualityCase, lang:Language }

function Conflict({report,item,lang}:Props) {
  const t = qualityText[lang]
  const {side,index} = item.conflict!
  const groups = variants(report,item)
  const day = side === 'before' ? item.oldDate : item.newDate
  const trip = groups[0][0]
  return <section className="qa-evidence qa-conflict">
    <h3><GitFork size={18}/>{t.conflict} · {t.stop} {index+1}</h3>
    <p>{side==='before'?t.fileA:t.fileB} · {dateLabel(day,lang,true)} · {clock(trip.time)} {trip.from} → {trip.to}</p>
    <div className="qa-variants">{groups.map((group,i)=>{
      const sample = group[0]
      const call = sample.calls[index]
      return <div key={i}>
        <span className="qa-variant-top"><MapPin size={16}/>{call?.[0] ?? t.missing}
          <small>{group.length} {group.length === 1 ? t.record.toLowerCase() : t.records.toLowerCase()}</small></span>
        {call && <>
          <div className="qa-at">{clock(call[2] ?? call[1])}</div>
          <div>{t.stopId} {sample.stopIds![index]}</div>
          {call[1] !== call[2] && <div>{t.arrival} {clock(call[1])} · {t.departure} {clock(call[2])}</div>}
          <div>{t.board} · {call[3]?t.regular:t.restricted}</div>
          <div>{t.alight} · {call[4]?t.regular:t.restricted}</div>
          {!call[5] && <div>{t.estimate}</div>}
        </>}
      </div>
    })}</div>
  </section>
}

function Coverage({report,item,lang}:Props) {
  const t = qualityText[lang]
  const [a,b,c,d] = item.counts!
  const dates = item.oldDate===item.newDate ? [item.oldDate] : [item.oldDate,item.newDate]
  return <section className="qa-evidence">
    <table className="qa-coverage">
      <caption>{t.counts}</caption>
      <thead><tr><th scope="col">{t.day}</th>{[t.fileA,t.fileB].map((file,i)=>
        <th key={file} scope="col">{file}<small>{report.quality.versions[i] ?? t.unavailable}</small></th>)}</tr></thead>
      <tbody>{dates.map((day,i)=><tr key={day}>
        <th scope="row">{dateLabel(day,lang,true)}</th>
        {[i?c:a,i?d:b].map((n,k)=><td key={k} className={n===0?'qa-missing':''}>{n ?? '—'}</td>)}
      </tr>)}</tbody>
    </table>
    <p>{t.gap}</p>
  </section>
}

function RecordList({report,item,lang}:Props) {
  const t = qualityText[lang]
  const [index,setIndex] = useState(0)
  const trips = (['before','after'] as const).flatMap(side=>members(report,item,side).map(trip=>({trip,side})))
  if (!trips.length) return <p className="qa-note">{t.none}</p>
  const {trip,side} = trips[index]
  const disputed = !!item.conflict && item.conflict.side === side && conflictMembers(report,item).includes(trip)
  const label = (trip: Side, isOld:boolean) =>
    [isOld?t.fileA:t.fileB,clock(trip.time),trip.from+' → '+trip.to,trip.id].join(' · ')
  return <details className="qa-trip-detail">
    <summary><Rows3 size={16}/>{t.recordTitle} ({trips.length})<ChevronDown size={16}/></summary>
    <label>{t.observed}
      <select value={index} onChange={event=>setIndex(Number(event.target.value))}>
        {trips.map(({trip,side},i)=><option key={i} value={i}>{label(trip,side==='before')}</option>)}
      </select>
    </label>
    <p>{side==='before'?t.fileA:t.fileB} · {dateLabel(side==='before'?item.oldDate:item.newDate,lang,true)} · {trip.id}</p>
    <div className="qa-call-list" tabIndex={0} role="region" aria-label={t.recordTitle}>
      <table>
        <thead><tr><th>{t.stop}</th><th>{t.arrival}</th><th>{t.departure}</th></tr></thead>
        <tbody>{trip.calls.map(([name,arr,dep,pickup,drop,exact],i)=>
          <tr key={i} className={disputed && item.conflict?.index===i?'qa-highlight':''}>
            <th scope="row">{i+1}. {name}<small>{trip.stopIds![i]}</small>
              {!exact && <small>{t.estimate}</small>}
              {!pickup && <small>{t.board} · {t.restricted}</small>}
              {!drop && <small>{t.alight} · {t.restricted}</small>}
            </th>
            <td>{clock(arr)}</td><td>{clock(dep)}</td>
          </tr>)}</tbody>
      </table>
    </div>
  </details>
}

export function QualityEvidence({report,item,lang}:Props) {
  const t = qualityText[lang]
  const row = report.rows[item.rows[0]]
  const trip = row?.before ?? row?.after
  return <>
    <p className="qa-why">{t.why[item.kind]}</p>
    {item.conflict ? <Conflict report={report} item={item} lang={lang}/> :
     item.counts ? <Coverage report={report} item={item} lang={lang}/> :
     item.notice ? <section className="qa-evidence">
        <h3>{t.expected} · {item.notice.stop}</h3>
        <div className="qa-at">{item.notice.previous ?? t.added}<ArrowRight size={20}/>{item.notice.time}</div>
        {row?.after && <p>{t.fileB} · {item.notice.stop} → {row.after.to} · {item.notice.previous}</p>}
        <a target="_blank" rel="noopener noreferrer" href={item.notice.url}>{t.notice} <ExternalLink size={14}/></a>
      </section> :
      <section className="qa-evidence"><h3>{t.observed}</h3>
        {(['before','after'] as const).map(s=><p key={s}>{s==='before'?t.fileA:t.fileB} · {
          members(report,item,s).map(j=>clock(j.time)).join(' / ') || '—'}</p>)}
        {trip && <p>{trip.from} → {trip.to}</p>}
      </section>}
    <RecordList report={report} item={item} lang={lang}/>
  </>
}
