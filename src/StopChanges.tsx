import { useMemo, useState } from 'react'
import { ChevronDown, MapPin } from 'lucide-react'
import { clock } from './reviews.ts'
import { dateLabel, type Language } from './schedule.ts'
import { stopChanges } from './stopChanges.ts'
import type { ScheduleReport } from './report.ts'

const words = {
  en:{title:'Find time changes by stop',select:'Choose a stop',day:'Choose a day',all:'All days',
    explanation:'Each record is a visit to this stop. Only exact times at matching stop IDs on paired journeys are included. A single journey can change at several stops.',
    earlier:'earlier',later:'later',arr:'Arrival',dep:'Departure',origin:'From',more:'Show more visits',id:'Stop ID',position:'Stop'},
  sv:{title:'Hitta tidsändringar per hållplats',select:'Välj hållplats',day:'Välj dag',all:'Alla dagar',
    explanation:'Varje post är ett besök vid hållplatsen. Endast exakta tider med samma hållplats-ID på matchade turer ingår. En tur kan ändras vid flera hållplatser.',
    earlier:'tidigare',later:'senare',arr:'Ankomst',dep:'Avgång',origin:'Från',more:'Visa fler besök',id:'Hållplats-ID',position:'Hållplats'},
}

export function StopChanges({lang,report,route}:{lang:Language,report:ScheduleReport,route:string}) {
  const t = words[lang]
  const stops=useMemo(()=>stopChanges(report,route),[report,route])
  const [picked,setPicked]=useState('')
  const [day,setDay]=useState('')
  const [limit,setLimit]=useState(4)
  const stop=stops.find(s=>s.id===picked) ?? stops[0]
  if (!stop) return null
  const days=[...new Set(stop.shifts.map(s=>s.day))].sort()
  const visits=stop.shifts.filter(s=>!day || day===s.day)
  const earlier=visits.filter(s=>s.before>s.after).length
  return <details className="mon-expand stop-changes">
    <summary><MapPin size={16}/>{t.title} · {stops.length}<ChevronDown size={16}/></summary>
    <div>
      <div className="stop-controls">
        <select aria-label={t.select} value={stop.id} onChange={e=>{
          setPicked(e.target.value); setDay(''); setLimit(4)
        }}>
          {stops.map(s=><option key={s.id} value={s.id}>{s.name} ({s.shifts.length})</option>)}
        </select>
        <select aria-label={t.day} value={day} onChange={e=>{setDay(e.target.value); setLimit(4)}}>
          <option value="">{t.all}</option>
          {days.map(d=><option key={d} value={d}>{dateLabel(d,lang,true)}</option>)}
        </select>
      </div>
      <div className="stop-totals" role="status">{t.id} {stop.id} · {earlier} {t.earlier} · {visits.length-earlier} {t.later}</div>
      {visits.slice(0,limit).map((s,i)=><div className="mon-shift" key={i}>
        <span className="mon-number">{s.route}</span>
        <div><strong>{dateLabel(s.day,lang)} · {s.arrival?t.arr:t.dep}</strong>
          <small>{t.origin} {s.origin} {clock(s.at)} · {t.position} {s.position}</small></div>
        <div><strong>{clock(s.before)} → {clock(s.after)}</strong></div>
      </div>)}
      {visits.length>limit && <button className="mon-secondary" onClick={()=>setLimit(n=>n+10)}>{t.more}</button>}
      <p>{t.explanation}</p>
    </div>
  </details>
}
