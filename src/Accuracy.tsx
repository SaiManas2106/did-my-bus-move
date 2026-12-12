import { useEffect, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowRight, ArrowUpRight, ChartColumn, ChevronLeft, ChevronRight, Info, Link2, Search } from 'lucide-react'
import type { Language } from './schedule.ts'
import { accuracyText } from './accuracyText.ts'
import './accuracy.css'

// Vite packages only the per-case baseline checked against the engine in prebuild.
// A separate chunk keeps its data off the rider page.
const loadReport = () => import('../validation/accuracy/observed.json').then(m => m.default)
type Report = Awaited<ReturnType<typeof loadReport>>
type Phase = 'transition' | 'control'
type Entry = Report['transition']['cases'][number] | Report['control']['cases'][number]
type Words = ReturnType<typeof accuracyText>
type Score = Report['transition']['scores']['all']
const plan = 'https://github.com/SaiManas2106/did-my-bus-move/blob/606437e674d25ad254f9614925229f96aef2a533/validation/accuracy/PROTOCOL.md'

function save(report: Report) {
  const blob = new Blob([JSON.stringify(report, null, 2) + '\n'], {type:'application/json'})
  const link = document.createElement('a')
  link.download = 'karlskrona-historical-accuracy.json'
  link.href = URL.createObjectURL(blob)
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 5000)
}

function Breakdown({t, score:s, changed}: {t:Words, score:Score, changed:boolean}) {
  const total = changed ? s.changed : s.retained
  const values = changed ? [s.hit, s.miss, s.heldChanged, s.missingChanged]
    : [s.correctQuiet, s.falseWarning, s.heldRetained, s.missingRetained]
  const labels = [changed ? t.outcomes.hit : t.outcomes.correctQuiet, changed ? t.outcomes.miss : t.falseWarnings,
    t.outcomes.held, t.outcomes.missing]
  return <section className="acc-breakdown">
    <h3>{changed ? t.changed : t.retained} <span>· {total}</span></h3>
    {total === 0 ? <p>{t.noSample}</p> : <>
      <svg aria-hidden viewBox={'0 0 '+total+' 1'} preserveAspectRatio="none">
        {values.map((n,i) => <rect key={i} x={values.slice(0,i).reduce((a,b)=>a+b,0)}
          width={n} height={1} className={'acc-color-'+i} />)}
      </svg>
      <dl>{values.map((n,i) => <div key={i}><dt><i className={'acc-color-'+i}/>{labels[i]}</dt><dd>{n}</dd></div>)}</dl>
    </>}
  </section>
}

function Evidence({report, phase, entry:c, lang, t}: {
  report:Report, phase:Phase, entry:Entry, lang:Language, t:Words
}) {
  const data = report[phase]
  const source = report.sources[c.route as keyof Report['sources']]
  const disputed = c.retained === null
  const date = (d:string) => new Intl.DateTimeFormat(lang === 'en' ? 'en-GB' : 'sv-SE',
    {day:'numeric', month:'short', timeZone:'UTC'}).format(new Date(d))
  const extra = c.id === 'T31' ? t.earlier : disputed ? t.disputed :
    c.route === '5' && c.reason === 'no_anchor' ? c.from === 'Dalby' ? t.dalby : t.beyond : ''
  return <article className="acc-evidence" aria-labelledby="acc-journey">
    <div className="acc-tagline"><a href={'/?view=accuracy&lang='+lang+'&case='+c.id}
      aria-label={t.route+' '+c.route+' · '+c.id+' · '+t.permalink} title={t.permalink}>{t.route} {c.route} · {c.id}<Link2 size={15}/></a>
      <span className={'acc-chip '+c.outcome}>{t.outcomes[c.outcome]}</span></div>
    <h3 id="acc-journey">{c.from} <span>→</span> {c.to}</h3>
    <div className="acc-clocks">
      <div>{t.old}<strong>{c.before}</strong></div><ArrowRight size={19} aria-hidden/>
      <div>{t.paired}<strong>{c.paired ?? '—'}</strong></div>
      <div>{t.printed}<strong>{disputed ? t.outcomes.disputed : c.retained ? t.retained : t.changed}</strong></div>
    </div>
    <p>{t.reasons[c.reason]} {extra}</p>
    <table>
      <caption>{t.after} {c.threshold}</caption>
      <thead><tr><th scope="col">{lang === 'en' ? 'Friday' : 'Fredag'}</th><th scope="col">{t.printed}</th><th scope="col">{t.archive}</th></tr></thead>
      <tbody>{data.dates.map((day,i) => {
        const printed = i ? c.firstAfter : c.before
        const url = source[phase === 'control' ? 1 : i].url + '#page=' + c.pages[i]
        return <tr key={day}>
          <th scope="row"><time dateTime={day}>{date(day)}</time></th>
          <td><a href={url} target="_blank" rel="noopener noreferrer"
            aria-label={t.pdf+' · '+date(day)+' · '+printed+' · '+t.page+' '+c.pages[i]}>
            {printed} <small>{t.page} {c.pages[i]}</small><ArrowUpRight size={14} aria-hidden/></a></td>
          <td className={printed === c.first[i] ? '' : 'acc-diff'}>{c.first[i] ?? t.none}</td>
        </tr>
      })}</tbody>
    </table>
    <details className="acc-record">
      <summary>{t.detail}</summary>
      <dl>{[[t.editions,data.snapshots.join(' / ')], [t.record,[c.oldId || '—',c.newId || '—'].join(' / ')],
        [t.anchor,c.anchors], [t.count,c.sameMinute], ['GTFS', [c.kind,c.engineReason].filter(Boolean).join(' · ') || '—']]
        .map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    </details>
  </article>
}

function Board({report,lang,t}: {report:Report, lang:Language, t:Words}) {
  const [direct] = useState(()=>new URLSearchParams(location.search).get('case') || '')
  const [phase,setPhase] = useState<Phase>(()=>report.control.cases.some(c=>c.id===direct)?'control':'transition')
  const [line,setLine] = useState('all')
  const [outcome,setOutcome] = useState('')
  const [query,setQuery] = useState('')
  const [requested,setRequested] = useState(direct)
  const [selected,setSelected] = useState('')
  const evidence = useRef<HTMLDivElement>(null)
  const data = report[phase]
  const scores:Record<string,Score> = data.scores
  const score = scores[line]
  const scoped = data.cases.filter(c => line === 'all' || c.route === line)
  const term = query.trim().normalize('NFC').toLowerCase()
  const matches = scoped.filter(c => (!requested || c.id === requested) && (!outcome || c.outcome === outcome) &&
    [c.id,c.from,c.to,c.before,c.firstAfter,c.paired].some(v=>v?.toLowerCase().includes(term)))
  const index = Math.max(0, matches.findIndex(c=>c.id === selected))
  const entry = matches[index]
  const pageSize = 5
  const offset = index - index % pageSize
  useEffect(()=>{
    if (direct) evidence.current?.scrollIntoView({block:'start'})
  },[direct])
  function clearRequest() {
    if (!requested) return
    const url = new URL(location.href)
    url.searchParams.delete('case')
    history.replaceState(null,'',url)
    setRequested('')
  }
  function reset(nextLine='all') {
    clearRequest()
    setLine(nextLine)
    setQuery('')
    setOutcome('')
    setSelected('')
  }
  function showGaps() {
    reset('5')
    setOutcome('missing')
    evidence.current?.focus()
    evidence.current?.scrollIntoView({block:'start'})
  }
  return <div className="wrap acc-main">
    <div className="acc-picker">
      <div className="acc-switch" role="group" aria-label={t.sample}>
        {(['transition','control'] as const).map((id,i)=>
          <button key={id} aria-pressed={phase===id} onClick={()=>{setPhase(id);reset()}}>
            {t[id]}<small>{t.dates[i]}</small>
          </button>)}
      </div>
      <div className="acc-routes" role="group" aria-label={t.route}>
        {['all',...Object.keys(scores).filter(r=>r!=='all')].map(r=><button key={r} aria-pressed={line===r}
          onClick={()=>reset(r)} aria-label={r==='all'?t.all:t.route+' '+r}>{r==='all'?t.all:r}</button>)}
      </div>
    </div>
    <section className="acc-panel" aria-label={t[phase]}>
      <div className="acc-scores">
        <div className="acc-total"><h2>{t.coverage}</h2><strong>{score.decided} <span>/ {score.labelled}</span></strong>
          <p>{score.changed ? t.found(score.hit,score.changed,score.heldChanged+score.missingChanged)
            : t.quiet(score.correctQuiet,score.retained)}</p>
          {score.disputed > 0 && <small>{t.excluded} · {score.disputed}</small>}
        </div>
        <Breakdown t={t} score={score} changed/>
        <Breakdown t={t} score={score} changed={false}/>
      </div>
      {phase === 'control' ? <div className="acc-callout"><Info size={17} aria-hidden/>{t.controlHint}</div>
        : (line === 'all' || line === '5') && <div className="acc-callout acc-gap"><Info size={17} aria-hidden/>
          <span>{t.routeGap}</span><button onClick={showGaps}>{t.seeGaps}<ArrowRight size={15}/></button></div>}
    </section>
    <div className="acc-explain">
      <details><summary>{t.method}</summary>
        <p>{t.methodDetails}</p>
        <p><strong>{score.firstMatches} / {score.firstTotal}</strong> {t.firstMatches}</p>
        <p>{t.caveat}</p>
        <a href={plan} target="_blank" rel="noopener noreferrer">{t.plan}<ArrowUpRight size={15}/></a>
      </details>
      <button onClick={()=>save(report)}><ArrowDownToLine size={16}/>{t.save} · JSON</button>
    </div>
    <div className="acc-inspect" ref={evidence} tabIndex={-1}>
      <div className="acc-tools">
        <h2>{t.inspect} <small role="status">{matches.length} / {scoped.length}</small></h2>
        <select aria-label={t.result} value={outcome} onChange={e=>{clearRequest();setOutcome(e.target.value);setSelected('')}}>
          <option value="">{t.any}</option>
          {Object.keys(t.outcomes).map(k=><option key={k} value={k}>
            {t.outcomes[k]} ({scoped.filter(c=>c.outcome===k).length})
          </option>)}
        </select>
        <label><Search size={16} aria-hidden/><input aria-label={t.query} type="search" value={requested || query} maxLength={100}
          placeholder={t.query} onChange={e=>{clearRequest();setQuery(e.target.value);setSelected('')}}/></label>
      </div>
      {entry ? <div className="acc-grid">
        <div className="acc-list">
          {matches.slice(offset,offset+pageSize).map(c=><button key={c.id} aria-pressed={entry.id===c.id} onClick={()=>setSelected(c.id)}>
            <b>{c.route}</b><span>{c.from}<small>{c.before} · {c.id}</small></span>
            <span className={'acc-chip '+c.outcome}>{t.outcomes[c.outcome]}</span>
          </button>)}
          <div className="acc-step">
            <button disabled={!index} aria-label={t.previous} onClick={()=>setSelected(matches[index-1].id)}><ChevronLeft size={18}/></button>
            <span aria-live="polite">{index+1} / {matches.length}<span className="sr"> · {entry.id} · {entry.from} · {t.outcomes[entry.outcome]}</span></span>
            <button disabled={index+1>=matches.length} aria-label={t.next} onClick={()=>setSelected(matches[index+1].id)}><ChevronRight size={18}/></button>
          </div>
        </div>
        <Evidence key={entry.id} report={report} phase={phase} entry={entry} lang={lang} t={t}/>
      </div> : <div className="acc-empty"><p>{t.empty}</p><button onClick={()=>reset(line)}>{t.clear}</button></div>}
    </div>
  </div>
}

export function Accuracy({lang}:{lang:Language}) {
  const t = accuracyText(lang)
  const [report,setReport] = useState<Report|null>(null)
  const [failed,setFailed] = useState(false)
  useEffect(()=>{
    let active = true
    loadReport().then(data=>{if(active)setReport(data)}).catch(()=>{if(active)setFailed(true)})
    return ()=>{active=false}
  },[])
  return <main className="accuracy" id="departures" tabIndex={-1}>
    <div className="review-head"><div className="wrap">
      <div className="region"><ChartColumn size={17} aria-hidden/> Karlskrona · 2026</div>
      <h1>{t.title}</h1><p>{t.intro}</p>
    </div></div>
    {report ? <Board report={report} lang={lang} t={t}/> :
      <p className="wrap acc-main" role={failed?'alert':'status'}>{failed?t.problem:t.loading}</p>}
  </main>
}
