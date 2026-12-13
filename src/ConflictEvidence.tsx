import { ArrowDownToLine, ArrowUpRight, CalendarDays } from 'lucide-react'
import type { Language } from './schedule.ts'
import type { Entry } from './Accuracy.tsx'
import findings from '../validation/conflicts/result.json'
import './conflictEvidence.css'

type Props = {
  entry:Pick<Entry,'id'|'route'|'from'|'to'|'before'>
  dates:string[], lang:Language, save:(report:object,filename:string)=>void
}
const guide='https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/conflicts'

function Source({url,label}:{url:string,label:string}) {
  return <a href={url} target="_blank" rel="noopener noreferrer">{label}<ArrowUpRight size={14} aria-hidden/></a>
}

export default function ConflictEvidence({entry,dates,lang,save}:Props) {
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const c=findings.cases.find(item=>item.id===entry.id && item.route===entry.route &&
    item.from===entry.from && item.to===entry.to && item.printed===entry.before &&
    item.dates.length===dates.length && item.dates.every((d,i)=>d.date===dates[i]))
  if(!c) return <p role="alert">{tr('The source review does not match this journey.',
    'Källgranskningen stämmer inte med den här resan.')}</p>

  const school=c.kind==='school', holiday=c.kind==='holiday'
  const {before,after,last,first}=c.transition
  const short=new Intl.DateTimeFormat(tr('en-GB','sv-SE'),{day:'numeric',month:'short',timeZone:'UTC'})
  const day=(value:string)=>short.format(new Date(value))
  const journeys=Object.entries(findings.journeys).filter(([,j])=>j.pattern.route===c.route)
    .sort(([,a],[,b])=>a.active[0].localeCompare(b.active[0]))
  const page=(url:string)=>tr(' · p. ',' · s. ')+url.split('#page=')[1]
  return <section className="conflict-trace" aria-labelledby="conflict-heading" data-case={c.id}>
    <h4 id="conflict-heading"><CalendarDays size={17} aria-hidden/>{tr('Morning departures in seven archives',
      'Morgonavgångar i sju arkivfiler')}</h4>
    <p>{tr('Direct trips','Direktturer')} · {findings.morning.join('–')} · {c.from} → {c.to}</p>
    <dl>{c.dates.map(d=><div key={d.date} data-date={d.date}>
      <dt>{d.date}</dt>
      <dd>
        <b>{d.departures.join(' · ')}</b>
        <span className={d.conflict?'differs':undefined}>{c.printed}{d.conflict
          ? tr(' only in print',' bara i tidtabellen')
          : d.exact ? tr(' in both sources',' i båda källorna') : tr(' absent from both',' saknas i båda')}</span>
      </dd>
    </div>)}</dl>
    <p>{school
      ? tr('The 07:28 trip starts in Ryd. The separate 07:32 from Kyrkhult first appears on 21 December, after the school term ends. Its printed column gives no such restriction.',
        'Turen kl. 07:28 börjar i Ryd. Den separata turen kl. 07:32 från Kyrkhult syns först den 21 december, efter terminens slut. Den tryckta kolumnen saknar en sådan begränsning.')
      : holiday
        ? tr('The sources agree on Sunday service on Christmas Day. The conflict concerns the original Friday, 18 December.',
          'Källorna stämmer överens om söndagstrafiken på juldagen. Skillnaden gäller den ursprungliga fredagen den 18 december.')
        : tr(`The archives list ${before} on ${day(last)} and ${after} from ${day(first)}. The operator’s announcement describes the opposite direction.`,
          `Arkiven visar ${before} den ${day(last)} och ${after} från den ${day(first)}. Trafikföretagets besked gäller motsatt riktning.`)}</p>
    <strong>{tr('Still unresolved. No alert.','Fortfarande oklart. Ingen avisering.')}</strong>
    <details>
      <summary>{tr('Service dates and sources','Trafikdagar och källor')}</summary>
      <h5>{tr('When the archive switches columns','När arkivet byter kolumn')}</h5>
      <p className="conflict-switch">{last} · {before} → {first} · {after}</p>
      <p>{tr('Dates listed at ','Trafikdagar vid ')}{c.from} · {findings.window.join(' – ')}</p>
      <ol>{journeys.map(([id,j])=><li key={id}>
        <b>{j.active.includes(last)?before:after}</b> · {tr('Trip ','Tur ')}{id}
        <span>{j.active.map(day).join(', ')}</span>
      </li>)}</ol>
      {school && <p>{tr(
        'The term ends on 18 December. The 07:28 trip returns on 11 January when classes resume. Both November editions also list 07:28 on 27 November, a staff training day. School dates alone cannot settle this.',
        'Höstterminen slutar den 18 december. Turen kl. 07:28 återkommer vid terminsstarten den 11 januari. Båda novemberfilerna visar även 07:28 på studiedagen den 27 november. Skolans kalender räcker inte för att avgöra frågan.')}</p>}
      {holiday && <p>{tr('The November and December editions use different trip IDs for the same 09:02 boarding.',
        'November- och decemberfilerna har olika tur-ID för samma avgång kl. 09:02.')}</p>}
      <div className="conflict-links">
        <Source url={c.grid} label={tr('Weekday grid','Vardagstabell')+page(c.grid)}/>
        <Source url={c.accessible} label={tr('Accessible PDF','Tillgänglig PDF')+page(c.accessible)}/>
        {school ? <Source url={findings.school.url} label={tr('Olofström school dates','Läsårstider i Olofström')}/>
          : <Source url={findings.changeUrl} label={tr('14 December notice','Tidtabellsskiftet 14 december')}/>}
        {holiday && <>
          <Source url={c.dates[1].grid} label={tr('Sunday grid','Söndagstabell')+page(c.dates[1].grid)}/>
          <Source url={findings.holidayUrl} label={tr('Christmas service notice','Jultrafik')}/>
        </>}
      </div>
      <h5>{tr('Archive editions','Arkivutgåvor')}</h5>
      <p>{tr('National timetable files · Large ZIP downloads','Nationella tidtabeller · Stora zip-filer')}</p>
      <div className="conflict-links conflict-files">{findings.editions.map(e=>
        <Source key={e.date} label={e.date} url={e.url}/>)}</div>
      <p>{tr('The regional file agrees on the scheduled minutes. Samtrafiken supplies both formats. The regional times are estimates. Neither records actual bus movements.',
        'Regionfilen visar samma planerade tider. Samtrafiken levererar båda formaten. Tiderna i regionfilen är ungefärliga. Ingen av källorna visar hur bussarna faktiskt körde.')}</p>
      <div className="conflict-links">
        <Source url={findings.regional.url} label={tr('Regional ZIP','Regional zip-fil')+' · '+findings.regional.date}/>
        <Source url={guide} label={tr('How we checked the dates','Så kontrollerade vi datumen')}/>
      </div>
      <button type="button" onClick={()=>save(findings,'timetable-conflicts.json')}>
        <ArrowDownToLine size={16} aria-hidden/>{tr('Download eight source reviews','Hämta åtta källgranskningar')} · JSON
      </button>
    </details>
  </section>
}
