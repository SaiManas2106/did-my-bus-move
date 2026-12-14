import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity, Archive, ArrowRight, ArrowUpRight, CalendarDays, CheckCircle2, ChevronDown, ChevronRight,
  Clock3, ClipboardCheck, Database, GitCompareArrows, Monitor as Desktop, RefreshCw, ShieldAlert,
} from 'lucide-react'
import { dateLabel, type Language } from './schedule.ts'
import { clock } from './reviews.ts'
import {
  calendarOffset, firstPendingObservation, pendingPublication, monitorReport, parseMonitor, selectedCheck, summarize,
  type Check, type Mode, type MonitorData,
} from './monitor.ts'
import { labels } from './monitorText.ts'
import type { ScheduleReport } from './report.ts'
import './monitor.css'
import { StopChanges } from './StopChanges.tsx'
import { SavedJourneys } from './SavedJourneys.tsx'
import { PublicationLag } from './PublicationLag.tsx'

type Props = {lang:Language, today:string}
type Context = Props & {data:MonitorData, entry:Check}
const docs = 'https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/'
// This replay is independent of the selected check. Keep its data out of local monitoring.
const ReleaseReview = lazy(()=>import('./ReleaseReview.tsx').catch(()=>({
  default:({lang}:{lang:Language})=><p role="alert">{labels[lang].failed}</p>,
})))
const RecoveryReview = lazy(()=>import('./RecoveryReview.tsx').catch(()=>({
  default:({lang}:{lang:Language})=><p role="alert">{labels[lang].failed}</p>,
})))

function stamp(value:string, lang:Language) {
  return new Intl.DateTimeFormat(lang === 'en' ? 'en-GB' : 'sv-SE', {
    timeZone:'Europe/Stockholm', day:'numeric', month:'short', year:'numeric',
    hour:'2-digit', minute:'2-digit', hourCycle:'h23',
  }).format(new Date(value))
}

// Only the small loopback status document is polled. A selected report is
// immutable for its check ID. Never reuse data from a previous URL on error.
export function useFile(url:string|null, limit:number, polling=false) {
  const [attempt, retry] = useState(0)
  const [file, setFile] = useState<{url:string, value?:unknown, error?:boolean} | null>(null)
  useEffect(()=>{
    if (!url) return
    const target = url
    let active = true
    let timer:number
    let request:AbortController
    async function read() {
      request = new AbortController()
      const deadline = window.setTimeout(()=>request.abort(), 20_000)
      try {
        const response = await fetch(target, {cache:'no-store', signal:request.signal, redirect:'error', mode:'same-origin'})
        if (!response.ok || !response.headers.get('content-type')?.includes('application/json') ||
            Number(response.headers.get('content-length')) > limit) throw new Error()
        const bytes = await response.arrayBuffer()
        if (bytes.byteLength > limit) throw new Error()
        const value:unknown = JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes))
        if (active) setFile({url:target,value})
      } catch {
        if (active) setFile({url:target,error:true})
      } finally {
        clearTimeout(deadline)
        if (active && polling) timer = window.setTimeout(read, 30_000)
      }
    }
    void read()
    return ()=>{active=false; clearTimeout(timer); request.abort()}
  },[url,limit,polling,attempt])
  return {file:file?.url===url ? file : null, retry:()=>{setFile(null); retry(a=>a+1)}}
}

function Setup({lang}:{lang:Language}) {
  const t = labels[lang]
  return <section className="mon-setup">
    <h2>{t.start}</h2><p>{t.help}</p>
    <pre><code>{'npm run build\nnpm run monitor'}</code></pre>
    <a className="mon-cta" href={'http://127.0.0.1:5187/?view=monitor&mode=local&lang='+lang}>
      {t.open}<ArrowUpRight size={16}/>
    </a>
  </section>
}

function StatusBar({data,lang}:{data:MonitorData, lang:Language}) {
  const t = labels[lang]
  const last = data.events[0]
  const local = data.mode==='local'
  const pending = local && data.nextCheck
  const delayed = pending && Date.parse(pending)+60_000 < Date.now()
  const firstSeen = firstPendingObservation(data)
  const waiting = pendingPublication(data)
  const edition = waiting ? dateLabel(waiting, lang, true)+' '+t.waiting :
    !last?.published ? t.missing : !last.version ? t.unknown : last.version===last.published ? t.even : t.ahead
  const flagged = data.retrying || waiting || delayed || (local && last && !last.published) || last?.status==='held' || last?.status==='failed'
  return <section className="mon-overview" aria-label={t.status}>
    <div className={'mon-state'+(flagged ? ' warn':'')} role="status">
      {flagged ? <ShieldAlert size={20}/> : <Database size={19}/>}
      <strong>{data.retrying ? t.retrying : last ? t.tags[last.status] : t.starting}</strong>
      {local && <span>{pending ? t.active : t.inactive}</span>}
      {last?.issue && <span>{t.problems[last.issue]}</span>}
      {last?.version && <span>{t.file} · {dateLabel(last.version,lang,true)}</span>}
      {local && <span>{edition}{firstSeen && <><br/><small>
        {t.firstSeen} <time dateTime={firstSeen}>{stamp(firstSeen,lang)}</time> · {t.zone}
      </small></>}{waiting && !last?.published && <><br/><small>{t.missing}</small></>}</span>}
    </div>
    <dl>
      <div><dt>{t.scope} · {data.days} {t.days}</dt><dd>{data.routes.join(' · ')}</dd></div>
      <div><dt>{t.last}</dt><dd>{last ? <time dateTime={last.checked}>{stamp(last.checked,lang)}</time> : '—'}</dd></div>
      <div><dt>{t.upcoming}{local && data.intervalMinutes ? ' · '+data.intervalMinutes+' min' : ''}</dt>
        <dd>{pending ? <time dateTime={pending}>{stamp(pending,lang)}</time> : t.off}</dd>
        {delayed && <span>{t.late}</span>}
      </div>
    </dl>
  </section>
}

function Movements({summary,lang}:{summary:ReturnType<typeof summarize>, lang:Language}) {
  const t = labels[lang]
  const [limit, setLimit] = useState(4)
  const {shifts, cases} = summary
  return <>
    <h3>{t.differences}</h3>
    {!shifts.length ? <p>{t.noTimes}</p> : <>
      <div className="mon-samples">
        {shifts.slice(0,limit).map(({row,index,from,to,arrival},i)=>{
          const trip = row.before!
          const diff = Math.abs(to-from)
          return <div key={i} className="mon-shift">
            <span className="mon-number"><span className="sr">{t.route} </span>{row.route}</span>
            <div><strong>{trip.calls[index][0]}</strong>
              <small>{dateLabel(row.newDate,lang)} · {arrival ? t.arrives : t.at}</small>
              <small>{clock(trip.time)} {trip.from} → {trip.to}</small>
            </div>
            <div><strong>{clock(from)} <ArrowRight size={14}/> {clock(to)}</strong>
              <small>{diff%60===0 ? diff/60+' min' : diff+' '+t.second} {to<from ? t.earlier : t.later}</small>
            </div>
          </div>
        })}
      </div>
      <p>{t.example}</p>
      {shifts.length>limit && <button className="mon-secondary" onClick={()=>setLimit(n=>n+10)}>{t.more} ({shifts.length-limit})</button>}
    </>}
    {cases && cases.length>0 && <details className="mon-expand">
      <summary><ShieldAlert size={16}/>{t.cases} · {cases.length}<ChevronDown size={16}/></summary>
      <ul>{cases.map(c=><li key={c.id}>{t.route} {c.route} · {dateLabel(c.newDate,lang)} · {t.why[c.kind]} ({c.rows.length})</li>)}</ul>
    </details>}
  </>
}

function Breakdown({data,entry,report,lang}:Context & {report:ScheduleReport}) {
  const t = labels[lang]
  const [route,setRoute] = useState('')
  const summary = useMemo(()=>summarize(report,route),[report,route])
  const {counts,days,byRoute} = summary
  const offset = calendarOffset(days[0],entry.checked)
  const query = '&lang='+lang+'&monitor='+entry.id+'&mode='+data.mode
  const fields = ['times','stops','single','held'] as const
  return <>
    <div className="mon-tools">
      <label className="mon-select">
        <select aria-label={t.focus} value={route} onChange={e=>setRoute(e.target.value)}>
          <option value="">{t.all}</option>
          {data.routes.map(v=><option key={v} value={v}>{t.route} {v}</option>)}
        </select><ChevronDown size={16}/>
      </label>
      <a className="mon-secondary" href={'/?view=compare'+query}><GitCompareArrows size={16}/>{t.see}</a>
      <a className="mon-cta" href={'/?view=quality'+query}><ClipboardCheck size={16}/>{t.review}</a>
    </div>
    <div className="mon-stats" aria-live="polite">
      {fields.map(k=><div key={k} className={'mon-'+k}><strong>{counts[k]}</strong>{k==='held'?t.heldRows:t[k]}</div>)}
    </div>
    {offset!==null && <p><b>{t.firstDifference} <time dateTime={days[0]}>{dateLabel(days[0],lang,true)}</time></b>
      {' · '}{t.offset(offset,data.mode==='demo')}</p>}
    <p><b>{t.dates}</b> · {days.length ? days.map(d=>dateLabel(d,lang)).join(' · ') : t.none}</p>
    <details className="mon-expand">
      <summary>{t.details}<ChevronDown size={16}/></summary>
      {[...byRoute].map(([key,line])=><div className="mon-line" key={key}>
        <span className="mon-number">{key}</span>
        <span>{[...fields,'same' as const].map(k=>line[k]+' '+(k==='held'?t.heldRows:t[k]).toLowerCase()).join(' · ')}</span>
      </div>)}
    </details>
    <StopChanges key={'stops'+route} lang={lang} report={report} route={route}/>
    <Movements key={route} summary={summary} lang={lang}/>
    <p>{t.sourceNote}</p>
    <details className="mon-expand"><summary>{t.extracts}<ChevronDown size={16}/></summary>
      <p>{t.prev}</p><code>{report.hashes[0]}</code><p>{t.next}</p><code>{report.hashes[1]}</code>
    </details>
  </>
}

function Overview({data,lang,today}:Props & {data:MonitorData}) {
  const t = labels[lang]
  const [selected, setSelected] = useState('')
  const entry = selectedCheck(data,selected)
  // Both panels consume the same validated file. Saved stops never enter a URL.
  const {file,retry} = useFile(entry?.report ? '/monitor/reports/'+entry.id+'.json' : null,32*1024*1024)
  const report = useMemo(()=>{
    if (!entry || !file || file.error) return null
    try { return monitorReport(file.value,entry,data.routes) } catch { return null }
  },[file,entry,data.routes])
  const focus = useRef<HTMLElement>(null)
  function choose(id:string) {
    setSelected(id)
    if (window.matchMedia('(max-width:820px)').matches) {
      focus.current?.focus({preventScroll:true})
      focus.current?.scrollIntoView({block:'start'})
    }
  }
  return <>
    <StatusBar data={data} lang={lang}/>
    {data.mode==='local' && data.publicationLag!==undefined && <PublicationLag data={data} lang={lang}/>}
    <SavedJourneys lang={lang} mode={data.mode} data={data} entry={entry} report={report}
      loading={!!entry?.report && !file}/>
    {entry && <div className="mon-grid">
      <section className="mon-history">
        <h2>{t.activity}<span>{data.events.length}</span></h2>
        <p>{t.zone}</p>
        <div className="mon-timeline">
          {data.events.map(check=><button key={check.id} aria-pressed={entry.id===check.id} onClick={()=>choose(check.id)}>
            {['failed','held'].includes(check.status) ? <ShieldAlert size={18}/> : <CheckCircle2 size={17}/>}
            <span><strong>{t.tags[check.status]}</strong>
              <time dateTime={check.checked}>{stamp(check.checked,lang)}</time>
            </span><ChevronRight size={17}/>
          </button>)}
        </div>
      </section>
      <section ref={focus} tabIndex={-1} className="mon-detail">
        <div key={entry.id}>
          <div className="region"><CalendarDays size={15}/>{entry.report?t.result:t.tags[entry.status]}</div>
          <h2>{entry.report && entry.previous && entry.version
            ? <>{dateLabel(entry.previous,lang,true)} <ArrowRight size={19}/> {dateLabel(entry.version,lang,true)}</>
            : stamp(entry.checked,lang)}</h2>
          <p>{t.service} · {dateLabel(entry.start,lang,true)} – {dateLabel(entry.end,lang,true)}
            {entry.end<today && ' · '+t.historical}</p>
          {entry.issue && <p className="mon-warning">{t.problems[entry.issue]} {entry.status==='held' && t.held}</p>}
          {!!entry.diagnostics.length && <details className="mon-expand"><summary>{t.diagnostics} · {entry.diagnostics.length}<ChevronDown size={16}/></summary>
            <ul>{entry.diagnostics.map((d,i)=><li key={i}>{t.route} {d.route} · {dateLabel(d.date,lang)} · {t.warnings[d.kind]} · {d.old} → {d.new}</li>)}</ul>
          </details>}
          {!!entry.skipped.length && <p>{t.skipped} · {entry.skipped.map(d=>dateLabel(d,lang)).join(' · ')}</p>}
          {entry.resetFrom && <p className="mon-warning">
            {lang==='en'?'Reference manually replaced. No comparison with the previous file':'Referensen har ersatts manuellt. Ingen jämförelse med föregående fil'} · {entry.resetFrom}
          </p>}
          {!entry.report ? <p>{entry.status==='baseline'&&!entry.resetFrom?t.first:t.unchanged}</p> :
            !file ? <p role="status">{t.load}</p> : report ? <Breakdown {...{entry,data,lang,today,report}}/> :
            <div role="alert"><p>{t.invalid}</p><button className="mon-secondary" onClick={retry}>{t.retry}</button></div>}
          {entry.digest && <details className="mon-expand"><summary>{t.digest}<ChevronDown size={16}/></summary><code>{entry.digest}</code></details>}
        </div>
      </section>
    </div>}
  </>
}

function Feed({lang,today,mode}:Props & {mode:Mode}) {
  const t = labels[lang]
  const local = mode==='local'
  const {file,retry} = useFile(local?'/monitor/current.json':'/monitor/demo.json',4*1024*1024,local)
  const data = useMemo(()=>{
    if (!file || file.error) return null
    try { return parseMonitor(file.value,mode) } catch { return null }
  },[file,mode])
  if (!file) return <p role="status">{t.load}</p>
  if (!data) return <>
    <div className="mon-failure" role="alert">
      <ShieldAlert size={20}/>{local?t.stopped:t.failed}
      <button className="mon-secondary" onClick={retry}><RefreshCw size={15}/>{t.retry}</button>
    </div>
    <SavedJourneys lang={lang} mode={mode}/>
    {local && <Setup lang={lang}/>}
  </>
  return <Overview {...{data,lang,today}}/>
}

export function Monitor({lang,today}:Props) {
  const t = labels[lang]
  const mode = new URLSearchParams(location.search).get('mode')==='local'?'local':'demo'
  const connected = ['localhost','127.0.0.1','[::1]'].includes(location.hostname) &&
    document.querySelector('meta[name="local-monitor"]')?.getAttribute('content')==='enabled'
  return <main className="mon" id="departures" tabIndex={-1}>
    <div className="review-head"><div className="wrap">
      <div className="mon-heading">
        <div><div className="region"><Activity size={17}/>{t.overline}</div><h1>{t.title}</h1></div>
        <nav aria-label={t.mode}>
          {(['demo','local'] as const).map(m=><a key={m} aria-current={m===mode?'page':undefined}
            href={'/?view=monitor&lang='+lang+'&mode='+m}>
            {m==='demo'?<Archive size={16}/>:<Desktop size={16}/>}{t[m]}</a>)}
        </nav>
      </div>
      <p>{mode==='demo'?t.replay:t.live} {t.private}</p>
    </div></div>
    <div className="wrap mon-main">
      {mode==='local'&&!connected ? <>
        <div className="mon-failure" role="status"><ShieldAlert size={20}/>{t.stopped}</div>
        <SavedJourneys lang={lang} mode={mode}/>
        <Setup lang={lang}/>
      </> : <Feed {...{mode,lang,today}}/>}
      {mode==='demo' && <Suspense fallback={null}><ReleaseReview lang={lang}/></Suspense>}
      {mode==='demo' && <Suspense fallback={null}><RecoveryReview lang={lang}/></Suspense>}
      <div className="mon-foot">
        <span><Clock3 size={15}/>{t.zone}</span>
        <a href={docs} target="_blank" rel="noopener noreferrer">{t.source}<ArrowUpRight size={15}/></a>
      </div>
    </div>
  </main>
}
