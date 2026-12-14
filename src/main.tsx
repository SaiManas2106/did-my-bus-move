import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight, ArrowUpRight, Bell, BusFront, CalendarDays, CalendarCheck2, ChartColumn, Check,
  CircleHelp, Clock3, Copy, Info, Link2, MapPin, Plus, Share2, X, GitCompareArrows, ArrowLeft, ClipboardCheck, Activity
} from 'lucide-react'
import '@fontsource-variable/dm-sans'
import './styles.css'
import {
  cardUrl, changes, dateLabel, difference, effective, holiday, notice, planner, stockholmDay,
  pilotDays, verifiedOn, lastDay, publicOrigin, readSelection,
  type Change, type Language,
} from './schedule.ts'

import { words, dateText, travelDateText, summary, shareText } from './messages.ts'
import { Comparison } from './Comparison.tsx'
import { Monitor } from './Monitor.tsx'
import './comparison.css'
import './navigation.css'

// The evidence panels and the operator journal are only needed on the study page.
const Accuracy = lazy(()=>import('./Accuracy.tsx').then(module=>({default:module.Accuracy})).catch(()=>({
  default:({lang}:{lang:Language})=><main className="wrap" role="alert">{lang==='en'
    ?'The evaluation could not be loaded. Reload to try again.'
    :'Utvärderingen kunde inte laddas. Ladda om sidan för att försöka igen.'}</main>
})))

const site = publicOrigin(import.meta.env.VITE_PUBLIC_ORIGIN)
const startingView = new URLSearchParams(location.search).get('view')
const showcase = startingView === 'demo'
const Demonstration=lazy(()=>import('./Demonstration.tsx').catch(()=>({default:({lang}:{lang:Language})=>
  <main className="wrap" role="alert">{lang==='en'?'Could not load the demo.':'Kunde inte ladda demon.'}</main>})))
const monitoring = startingView === 'monitor'
const accuracy = startingView === 'accuracy'
const toolView = startingView === 'compare' || startingView === 'quality' || monitoring || accuracy || showcase
const monitorMode = new URLSearchParams(location.search).get('mode') === 'demo' ? 'demo' :
  document.querySelector('meta[name=local-monitor]') ? 'local' : 'demo'
const loadSelection = () => readSelection(location.href, navigator.language)

type Panel = { view: 'about' } | { view: 'share' | 'sources' | 'preview', item: Change }
function External({ href, children, title, label }: { href: string, children: ReactNode, title?: string, label?: string }) {
  return <a href={href} target="_blank" rel="noopener noreferrer" tabIndex={0} title={title} aria-label={label}>
    {children}<ArrowUpRight size={16} aria-hidden />
  </a>
}

type Common = { lang: Language, today: string, day: string }
function Ticket({ item: c, lang, today, day, open }: Common & { item: Change, open: (p: Panel) => void }) {
  const t = words[lang]
  const travelDate = travelDateText(c, lang, day)
  const name = (action: string) => action + ' · ' + t.route + ' ' + c.route
  return <article className={'ticket ' + c.color} id={c.id} aria-labelledby={c.id + '-title'}>
    <div className="ticket-main">
      <div className="row">
        <h2 className="badge" id={c.id + '-title'}>
          <BusFront size={20} aria-hidden /><span className="sr">{t.route} </span>{c.route}
        </h2>
        <button className="share" aria-label={name(t.share)}
          onClick={() => open({view:'share', item:c})}><Share2 size={17} />{t.share}</button>
      </div>
      <div className="stops">
        <div>{c.from}</div>
        <div><span className="sr"> → </span>{c.alightingStop?.plannerName ?? c.to}</div>
      </div>
      {c.arrival && <div className="arrival">{t.arrival} <strong>{c.arrival}</strong></div>}
      <div className="times">
        {c.kind === 'moved' && <>
          <span className="sr">{t.old} </span><s>{c.previous}</s>
          <ArrowRight size={28} strokeWidth={2} aria-hidden />
        </>}
        <span className="sr">{t.next} </span><strong>{c.time}</strong>
      </div>
      <span className={'delta ' + c.kind}>
        {c.kind === 'new' ? <Plus size={16}/> : <Clock3 size={15}/>} {difference(c, lang)}
      </span>
      <div className="days"><CalendarDays size={18}/>{t[c.service]}</div>
      <div className="days"><CalendarCheck2 size={18}/><time dateTime={c.first}>{dateText(c,lang,today)}</time></div>
      {travelDate && <div className="days"><CalendarDays size={18}/><time dateTime={day}>{travelDate}</time></div>}
    </div>
    <div className="ticket-end">
      <External href={planner} title={t.plannerHint} label={name(t.check)}>{t.check}</External>
      <div className="row">
        <button className="text-button" aria-label={name(t.sources)} onClick={() => open({view:'sources', item:c})}><Info size={15}/>{t.sources}</button>
        <button className="text-button" aria-label={name(t.alert)} onClick={() => open({view:'preview', item:c})}><Bell size={15}/>{t.alert}</button>
      </div>
    </div>
  </article>
}

function Dialog({ panel, lang, today, day, close }: Common & { panel: Panel, close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const [copied, setCopied] = useState('')
  const [fallback, setFallback] = useState('')
  const t = words[lang]
  const item = panel.view === 'about' ? null : panel.item
  const label = { about: t.about, sources: t.notes, preview: t.alert, share: t.message }[panel.view]
  const body = item ? summary(item, lang, today, day) : ''
  useLayoutEffect(() => {
    const dialog = ref.current!
    const opener = document.activeElement
    dialog.showModal()
    return () => {
      dialog.close()
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus({preventScroll:true})
    }
  }, [])
  async function copy(value: string) {
    setCopied('')
    setFallback('')
    try {
      await navigator.clipboard.writeText(value)
      setCopied(value)
    } catch { setFallback(value) }
  }
  const link = item ? cardUrl(site || location.href, lang, item.id, day) : ''
  const text = item ? shareText(item, lang, today, day) : ''
  const archived = today > lastDay
  return <dialog ref={ref} aria-labelledby="modal-title" onCancel={close}
    onClick={e => { if (e.target === e.currentTarget) close() }}>
    <div className="dialog-body">
      <div className="row"><h2 id="modal-title">{label}</h2>
        <button aria-label={t.close} className="close" onClick={close}><X size={21}/></button>
      </div>
      {panel.view === 'about' && <>
        <p>{t.introAbout}</p><p>{t.disclaimer} {t.local}</p><p>{t.privacy}</p>
        <External href={notice}>{t.official}</External><small>{t.by}</small>
      </>}
      {panel.view === 'preview' && <>
        <div className="sample"><strong><Bell size={17}/> {t.demo} · Did My Bus Move?</strong>{body}</div>
        <p>{archived ? t.archivedPreview : t.disclaimer} {t.explain}</p><External href={planner}>{t.planner}</External>
      </>}
      {panel.view === 'sources' && <>
        <p><strong>{t.route} {panel.item.route} · {panel.item.from}</strong></p>
        <p>{panel.item.evidence[lang]}</p>
        <div className="docs"><External href={notice}>{t.official}</External>
          <External href={planner}>{t.planner}</External>
          <External href={panel.item.timetable}>{t.sample}</External>
          <External href={panel.item.pdf}>{t.pdf}</External></div>
        <small>{t.checked}</small>
      </>}
      {panel.view === 'share' && <>
        <div className="sample">{archived && <strong>{t.archive}</strong>}{body}</div>
        <p>{archived ? t.historical : t.disclaimer}</p>
        <p>{site ? t.publicHint : t.localOnlyHint}</p>
        <div className="actions">
          <button onClick={() => copy(text)}><Copy size={17}/>{t.copy}</button>
          <button onClick={() => copy(link)}><Link2 size={17}/>{site ? t.publicLink : t.localLink}</button>
        </div>
        <div role="status">{copied && <span className="done"><Check size={18}/>{copied === link ? t.linkCopied : t.textCopied}</span>}</div>
        {fallback && <label>{t.copyManually}<textarea readOnly value={fallback} onFocus={e => e.target.select()} /></label>}
      </>}
    </div>
  </dialog>
}

function App() {
  const [{ lang, id, day }, setSelection] = useState(loadSelection)
  const [panel, setPanel] = useState<Panel | null>(null)
  const [today, setToday] = useState(() => stockholmDay())
  const t = words[lang]
  const archived = today > lastDay
  const [quality, setQuality] = useState(startingView === 'quality')
  const qualityLabel = lang === 'en' ? 'Quality review' : 'Kvalitetsgranskning'
  const monitorLabel = lang === 'en' ? 'Timetable monitor' : 'Tidtabellsbevakning'
  const accuracyLabel = lang === 'en' ? 'Historical accuracy' : 'Historisk träffsäkerhet'
  const compareLabel = lang === 'en' ? 'Compare schedules' : 'Jämför tidtabeller'
  const demoTitle = lang==='en'?'Guided demo':'Guidad demo'
  const viewLabel = showcase ? demoTitle : accuracy ? accuracyLabel : monitoring ? monitorLabel : quality ? qualityLabel : compareLabel
  const pilotLabel = lang === 'en' ? 'Back to pilot' : 'Till piloten'

  useLayoutEffect(() => {
    function restore() {
      const current = loadSelection()
      setSelection(last => last.lang === current.lang && last.id === current.id && last.day === current.day
        ? last : current)
      setPanel(null)
    }
    function checkDate() { setToday(stockholmDay()) }
    function resume() { restore(); checkDate() }
    const timer = window.setInterval(checkDate, 60000)
    window.addEventListener('popstate', restore)
    window.addEventListener('hashchange', restore)
    window.addEventListener('focus', checkDate)
    window.addEventListener('pageshow', resume)
    // A shared hash can arrive between the first render and subscription.
    // Reconcile after attaching listeners, before painting stale cards.
    restore()
    return () => {
      clearInterval(timer)
      window.removeEventListener('popstate', restore)
      window.removeEventListener('hashchange', restore)
      window.removeEventListener('focus', checkDate)
      window.removeEventListener('pageshow', resume)
    }
  }, [])

  useEffect(() => {
    document.documentElement.lang = lang
    document.title = (toolView ? viewLabel : archived ? t.archive : t.title) + ' · Did My Bus Move?'
  }, [lang, archived, t, viewLabel])

  function navigate(nextId: string, nextDay: string, nextLang = lang) {
    if (nextId === id && nextDay === day && nextLang === lang) return
    const url = toolView ? new URL(location.href) : new URL(cardUrl(location.href, nextLang, nextId, nextDay))
    url.searchParams.set('lang', nextLang)
    if (nextLang === lang) history.pushState(null, '', url)
    else history.replaceState(null, '', url)
    setSelection(loadSelection())
  }

  const items = changes.filter(c => (!id || c.id === id) && (!day || verifiedOn(c, day)))
  const badDate = day === 'unknown'
  const selected = changes.find(c => c.id === id)
  const alternateDays = !badDate && selected && !items.length ? pilotDays.filter(d => verifiedOn(selected,d)) : []
  const alternate = alternateDays.find(d => d > day) ?? alternateDays.at(-1)

  return <>
    <button className="skip" onClick={() => document.getElementById('departures')?.focus()}>{toolView ? viewLabel : t.skip}</button>
    <header className={toolView ? '' : 'pilot-header'}>
      <div className="wrap row">
        <a className="brand" href={'/?lang=' + lang}><img src="/bus.svg" alt="" width="41" height="41"/>Did My Bus Move?</a>
        <div className="settings">
          {!monitoring && <a className="compare-link monitor-link" title={monitorLabel} tabIndex={0} href={'/?view=monitor&lang='+lang+'&mode='+monitorMode}>
            <Activity aria-hidden size={17}/><span>{monitorLabel}</span><span className="compact">{lang==='en'?'Monitor':'Bevakning'}</span>
          </a>}
          {toolView && <a className="compare-link" href={'/?lang=' + lang}><ArrowLeft size={17}/>{pilotLabel}</a>}
          {!toolView && <button className="about" aria-label={t.about} onClick={() => setPanel({view:'about'})}>
            <CircleHelp size={18}/><span>{t.about}</span>
          </button>}
          <div className="languages">
            {(['sv','en'] as const).map(l => <button key={l} lang={l} aria-pressed={lang === l}
              aria-label={l === 'sv' ? 'SV · Svenska' : 'EN · English'} onClick={() => navigate(id, day, l)}>{l.toUpperCase()}</button>)}
          </div>
        </div>
      </div>
    </header>
    {showcase ? <Suspense fallback={<p className="wrap" role="status">{lang==='en'?'Loading the demo…':'Laddar demon…'}</p>}>
      <Demonstration lang={lang} today={today} local={monitorMode==='local'}/>
    </Suspense> : accuracy ? <Suspense fallback={<p className="wrap" role="status">{lang==='en'?'Loading the evaluation…':'Laddar utvärderingen…'}</p>}>
      <Accuracy lang={lang}/>
    </Suspense> : monitoring ? <Monitor lang={lang} today={today}/> : toolView ? <Comparison lang={lang} today={today} quality={quality} setQuality={setQuality}/> : <main>
      <section className="hero">
        <div className="wrap">
          <div className="intro">
            <div className="region"><MapPin size={16} strokeWidth={2.5}/>{t.region} · {t.unofficial}</div>
            <h1>{t.title}</h1>
            <p>{today < effective ? t.intro : t.pastIntro}</p>
          </div>
          <img className="scene" src="/blekinge.svg" alt="" />
        </div>
      </section>
      <div className="wrap content" id="departures" tabIndex={-1}>
        {archived && <div className="archive" role="note">
          <div><strong>{t.archive}</strong><p>{t.historical}</p></div>
          <External href={planner}>{t.planner}</External>
        </div>}
        <div className="toolbar row">
          <div className="filters" role="group" aria-label={t.routes}>
            <button onClick={() => navigate('', day)} aria-pressed={!id}>{t.all}</button>
            {changes.map(c => <button key={c.id} className={c.color} onClick={() => navigate(c.id, day)}
              aria-label={t.route + ' ' + c.route} aria-pressed={id === c.id}><i/>{c.route}</button>)}
          </div>
          <div className="travel-week" role="radiogroup" aria-label={t.date}>
            <label>
              <input type="radio" name="travel" value="" checked={!day} onChange={() => navigate(id,'')} aria-label={t.wholeWeek+' · '+t.allDays}/>
              <span>{t.wholeWeek}</span>
            </label>
            {pilotDays.map(d => <label key={d}>
              <input type="radio" name="travel" value={d} checked={day===d} onChange={() => navigate(id,d)} aria-label={dateLabel(d,lang,true)}/>
              <span>{dateLabel(d,lang).split(' ')[0]}<b>{d.slice(-2)}</b></span>
            </label>)}
          </div>
        </div>
        <div className="coverage">
          <span><CalendarDays size={16} aria-hidden/>{badDate?t.unknownDay:day?dateLabel(day,lang,true):t.allDays}</span>
          <span role="status" aria-atomic="true">
            <span className="sr">{selected && t.route+' '+selected.route+' · '}{badDate?t.unknownDay:day?dateLabel(day,lang,true):t.allDays} · </span>
            {t.count(items.length)}
          </span>
        </div>
        <div className={'grid'+(items.length===1?' single-ticket':'')}>
          {items.map(item => <Ticket key={item.id} item={item} lang={lang} today={today} day={day} open={setPanel}/>)}
        </div>
        {!items.length && <div className="empty">
          <h2>{t.missing}</h2>
          <p>{badDate ? t.missingDate : !selected ? t.coverage : t.dateMismatch(selected.route, t[selected.service])}</p>
          <div className="empty-options">
            {alternate && <button onClick={()=>navigate(id,alternate)}>{t.showDate} {dateLabel(alternate,lang)}<ArrowRight size={16}/></button>}
            <button onClick={() => navigate('', '')}>{t.reset}</button>
            {!archived && <External href={planner}>{t.planner}</External>}
          </div>
        </div>}
        <footer><Info size={17}/><div>{t.disclaimer} {t.local} <External href={holiday}>{t.exceptions}</External></div></footer>
        <nav className="pilot-tools" aria-label={t.tools}>
          <a tabIndex={0} href={'/?view=compare&lang=' + lang}><GitCompareArrows size={17}/>{compareLabel}</a>
          <a tabIndex={0} href={'/?view=accuracy&lang=' + lang}><ChartColumn size={17}/>{accuracyLabel}</a>
          <a tabIndex={0} href={'/?view=quality&lang=' + lang}><ClipboardCheck size={17}/>{qualityLabel}</a>
          <a tabIndex={0} href={'/?view=demo&lang='+lang}><ArrowRight size={17}/>{demoTitle}</a>
        </nav>
      </div>
    </main>}
    {panel && <Dialog panel={panel} day={day} lang={lang} today={today} close={() => setPanel(null)} />}
  </>
}

createRoot(document.getElementById('root')!).render(<App/>)
