import { useEffect, useMemo, useRef, useState, type RefObject } from 'react'
import { AlertCircle, Check, ChevronDown, ChevronRight, CircleDashed, ClipboardCheck,
  Download, FileDown, FileUp, FileText, Info, RotateCcw, Search, Trash2 } from 'lucide-react'
import { dateLabel, type Language } from './schedule.ts'
import type { QualityCase, ScheduleReport } from './report.ts'
import { cleanEvidence, emptyJournal, freshness, JournalError, journalKey, maxEvidence,
  maxJournalBytes, persist, readJournal, reportDigest, restore, serialize, status,
  type Decision, type Journal, type ReviewReport, type Session } from './reviews.ts'
import { caseTitle, decisionLabel, reviewText } from './reviewText.ts'
import { qualityText } from './qualityText.ts'
import { QualityEvidence } from './QualityEvidence.tsx'

type Context = {lang:Language, today:string, imported:boolean, dirty:RefObject<boolean>}
type Ready = Context & {report:ReviewReport}
type Feedback = 'saved'|'erased'|'restored'|'invalid'|'mismatch'|'conflictError'|'limit'|'need'

function download(filename:string, text:string, type:string) {
  const url = URL.createObjectURL(new Blob([text],{type}))
  const link = document.createElement('a')
  link.download = filename
  link.href = url
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(()=>URL.revokeObjectURL(url),30_000)
}

function SourceInfo({report,lang,today,imported,digest}: Ready & {digest:string}) {
  const t = qualityText[lang]
  const age = freshness(report,today)
  return <details className="qa-provenance">
    <summary><Info size={16}/> <span>{imported?t.file:t.archive} · {report.quality.versions.map(v=>v ?? '—').join(' → ')} · {t.stale[age]}</span>
      <span>{t.source}</span><ChevronDown size={16}/></summary>
    <div>{report.hashes.map((hash,i)=><section key={i}>
      <strong>{i ? t.fileB : t.fileA} · {t.version} {report.quality.versions[i] || t.unavailable}</strong>
      <p>{t.declared} · {report.quality.coverage[i].map(d=>d ?? '—').join(' → ')}</p>
      <code>SHA-256 · {hash}</code>
    </section>)}</div>
    <p>{t.reportId} · <code>{digest}</code></p>
    <p>{t.dates} · {report.pairs.map(p=>p.join(' → ')).join(', ')}</p>
    {report.board && <p>{t.board} · {report.board}</p>}
    <a target="_blank" rel="noopener noreferrer" href="https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/archive">
      {lang==='sv'?'Data och metod':'Data and method'} ↗
    </a>
  </details>
}

const priority:QualityCase['kind'][] = ['conflict','coverage','notice','ambiguous','timing','duplicate']

function Workspace(props: Ready & {initial:Session}) {
  const {report,lang,today,dirty,initial} = props
  const t = qualityText[lang]
  const cases = useMemo(()=>[...report.quality.cases].sort((a,b)=>priority.indexOf(a.kind)-priority.indexOf(b.kind)),[report])
  const [session,setSession] = useState(initial)
  const {journal,storage} = session
  const {entries,digest} = journal
  const [chosen,setChosen] = useState(cases[0]?.id)
  const [show,setShow] = useState<'all'|'open'|'done'>('all')
  const [search,setSearch] = useState('')
  const [more,setMore] = useState(40)
  const [note,setNote] = useState('')
  const [outcome,setOutcome] = useState<Decision['outcome'] | ''>('')
  const [message,setMessage] = useState<Feedback>()
  const [reset,setReset] = useState(false)
  const [exporting,setExporting] = useState(false)
  const [restoring,setRestoring] = useState(false)
  const [external,setExternal] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const detail = useRef<HTMLElement>(null)
  const queue = useRef<HTMLDivElement>(null)
  const latest = useMemo(()=>new Map(entries.map(e=>[e.caseId,e])),[entries])
  const completed = [...latest.values()].filter(e=>status(e)!=='open').length
  const term = search.trim().toLocaleLowerCase('sv-SE')
  const options = useMemo(()=>cases.filter(item=>{
    const reviewed = status(latest.get(item.id))!=='open'
    if ((show==='open' && reviewed)||(show==='done' && !reviewed)) return false
    if (!term) return true
    const has = (text:string)=>text.toLocaleLowerCase('sv-SE').includes(term)
    return [item.route,item.agency,item.id,item.notice?.stop ?? '',qualityText.en.kinds[item.kind],qualityText.sv.kinds[item.kind]].some(has) ||
      item.rows.some(i=>[report.rows[i].before,report.rows[i].after].some(trip=>trip &&
        (has(trip.id)||trip.calls.some(c=>has(c[0]))||trip.stopIds?.some(has))))
  }),[cases,show,latest,term,report])
  const item = options.find(c=>c.id===chosen) ?? options[0]
  const history = entries.filter(e=>e.caseId===item?.id)
  const decided = status(history.at(-1))!=='open'
  const error = message && !['saved','restored','erased'].includes(message)
  const active = note!=='' || !!outcome

  useEffect(()=>{
    function changed(e:StorageEvent) {
      if ((e.key===journalKey(digest)||e.key===null) && e.newValue!==session.raw) setExternal(true)
    }
    function onUnload(e:BeforeUnloadEvent) {
      if (dirty.current) { e.preventDefault(); e.returnValue = true }
    }
    window.addEventListener('storage',changed)
    window.addEventListener('beforeunload',onUnload)
    return ()=>{
      window.removeEventListener('storage',changed)
      window.removeEventListener('beforeunload',onUnload)
    }
  },[session.raw,digest,dirty])

  function draft(text:string, choice:typeof outcome) {
    setNote(text)
    setOutcome(choice)
    dirty.current = !!(text || choice || (storage==='memory' && entries.length))
    setMessage(undefined)
  }
  function canLeave() {
    if (active && !window.confirm(t.reset)) return false
    draft('','')
    return true
  }
  function jump(id:string) {
    if (item?.id!==id && !canLeave()) return
    setChosen(id)
    requestAnimationFrame(()=>detail.current?.focus())
  }
  function feedback(err:unknown) {
    const code = err instanceof JournalError ? err.code : 'invalid'
    setMessage(code==='conflict' ? 'conflictError' : code)
  }
  function commit(next: Journal, action:'saved'|'erased'|'restored') {
    const result = persist(session,next,action==='erased')
    setSession(result)
    setOutcome('')
    setNote('')
    dirty.current = result.storage==='memory' && !!next.entries.length
    setMessage(action)
    setReset(false)
    if (action!=='saved') {
      setChosen(cases[0]?.id)
      setSearch('')
      setShow('all')
    } else {
      setChosen(item.id)
      setShow('all')
    }
  }
  function save() {
    if (!item || (!decided && !outcome)) return setMessage('need')
    let evidence
    try { evidence = cleanEvidence(note) } catch { return setMessage('need') }
    const event:Decision = {caseId:item.id,outcome:decided?'reopened':outcome || 'confirmed',
      evidence, at:new Date().toISOString()}
    try { commit({...journal,entries:[...entries,event]},'saved') }
    catch (err) { feedback(err) }
  }
  async function importFile(file:File) {
    setRestoring(true)
    try {
      if (file.size > maxJournalBytes) throw new JournalError('limit')
      const next = readJournal(await file.text(),journal,cases)
      if (active && !window.confirm(t.reset)) return
      commit(next,'restored')
    } catch (err) { feedback(err) }
    finally { setRestoring(false) }
  }
  const file = 'blekinge-review-' + digest.slice(0,12)
  const announce = <div className="qa-result" role={error?'alert':'status'}>{
    message && (storage==='memory' && message!=='erased' && !error ? t.memory : t[message])
  }</div>
  const tools = <div className="qa-tools">
    <button className="qa-action dark" onClick={()=>{setExporting(!exporting);setReset(false);setMessage(undefined)}} aria-expanded={exporting}>
      <Download size={16}/>{t.export}<ChevronDown size={14}/>
    </button>
    <button className="qa-action" onClick={()=>input.current?.click()} disabled={restoring||external||storage==='corrupt'}>
      <FileUp size={16}/>{t.restore}
    </button>
    <input hidden ref={input} type="file" accept=".json,application/json" aria-label={t.restore} onChange={e=>{
      const selected = e.target.files?.[0]
      e.target.value=''
      if (selected) void importFile(selected)
    }}/>
  </div>
  return <div className="qa">
    <div className="qa-top">
      <div className="qa-count"><ClipboardCheck size={19}/><strong>{completed} / {cases.length}</strong> {t.reviewed}
        <progress value={completed} max={cases.length || 1} aria-label={t.reviewed}/></div>
      {tools}
    </div>
    {exporting && <div className="qa-options">
      <p>{t.backupHint}</p>
      <button onClick={()=>download(file+'.txt',reviewText(report,journal,lang,today),'text/plain;charset=utf-8')}><FileText size={16}/>{t.download}</button>
      <button onClick={()=>download(file+'.json',serialize(journal),'application/json')} disabled={!entries.length}><FileDown size={16}/>{t.backup}</button>
      {(!!entries.length||storage==='corrupt') && <button className="qa-remove" disabled={external||restoring} onClick={()=>setReset(true)}><Trash2 size={15}/>{t.clear}</button>}
      {reset && <div className="qa-confirm"><strong>{t.clearPrompt}</strong>
        <button onClick={()=>setReset(false)}>{t.cancel}</button>
        <button className="qa-remove" onClick={()=>{
          if (!canLeave()) return
          try {commit(emptyJournal(report,digest),'erased')} catch (err) {feedback(err)}
        }}>{t.erase}</button>
      </div>}
    </div>}
    <SourceInfo {...props} digest={digest}/>
    {external && <p role="alert">{t.conflictError}</p>}
    {storage!=='stored' && <p role="alert">{t[storage]}</p>}
    {message!=='saved' && message!=='need' && announce}
    {!cases.length ? <p className="qa-empty">{t.noCases}</p> :
    <div className="qa-layout">
      <div className="qa-queue" ref={queue} tabIndex={-1}>
        <h2>{t.backlog} <span>{options.length}</span></h2>
        <label className="qa-search"><Search size={16}/><input aria-label={t.search} type="search" value={search}
          placeholder={t.placeholder} onChange={e=>{if(canLeave()){setSearch(e.target.value); setMore(40)}}}/></label>
        <div className="qa-switch">{(['all','open','done'] as const).map(f=><button key={f} onClick={()=>{
          if (f!==show && canLeave()){setShow(f);setMore(40)}
        }} aria-pressed={show===f}>{t[f]}</button>)}</div>
        <div className="qa-items">
          {options.slice(0,more).map(c=>{
            const reviewed = status(latest.get(c.id)) !== 'open'
            return <button key={c.id} aria-pressed={item===c} onClick={()=>jump(c.id)}>
              <span className="qa-item-top"><span className="qa-line">{c.route}</span>
                {reviewed?<Check size={15}/>:<CircleDashed size={15}/>} {reviewed?t.done:t.open}
                <ChevronRight size={15}/>
              </span>
              <strong>{t.kinds[c.kind]}</strong>
              <span>{c.counts ? dateLabel(c.oldDate,lang,true)+' → '+dateLabel(c.newDate,lang,true) : caseTitle(report,c,lang)}</span>
            </button>
          })}
          {options.length>more && <button onClick={()=>setMore(more+40)}>{lang==='sv'?'Visa fler':'Show more'}</button>}
          {!options.length && <div className="qa-empty">{t.empty}
            <button onClick={()=>{setShow('all');setSearch('')}}>{t.clearFilters}</button>
          </div>}
        </div>
      </div>
      {item ? <section className="qa-detail" ref={detail} tabIndex={-1} aria-labelledby="case-label">
        <div className="qa-case-top">
          <span className="qa-line">{t.route} {item.route}</span> {item.agency} · {item.id.toUpperCase()}
          <span className={'qa-status '+status(history.at(-1))}>{decisionLabel(history.at(-1),lang)}</span>
        </div>
        <h2 id="case-label">{t.kinds[item.kind]}</h2>
        <p className="qa-dates">{dateLabel(item.oldDate,lang,true)} → {dateLabel(item.newDate,lang,true)}</p>
        <QualityEvidence key={item.id} report={report} item={item} lang={lang}/>
        <form className="qa-decision" onSubmit={e=>{e.preventDefault();save()}}>
          <h3>{t.decision}</h3>
          {!!history.length && <ol aria-label={t.history}>
            {history.map((e,i)=><li key={i}><strong>{decisionLabel(e,lang)}</strong>
              <time dateTime={e.at}>{new Date(e.at).toLocaleString(lang==='sv'?'sv-SE':'en-GB',{timeZone:'Europe/Stockholm'})} · Stockholm</time>
              <p>{e.evidence}</p></li>)}
          </ol>}
          {!decided && <div className="qa-choices">
            <button type="button" aria-pressed={outcome==='confirmed'} onClick={()=>draft(note,'confirmed')}><AlertCircle size={16}/>{t.confirm}</button>
            <button type="button" aria-pressed={outcome==='dismissed'} onClick={()=>draft(note,'dismissed')}><Check size={16}/>{t.explain}</button>
          </div>}
          <label>{t.evidence}
            <textarea rows={3} readOnly={restoring} value={note} maxLength={maxEvidence} placeholder={t.hint} onChange={e=>draft(e.target.value,outcome)}/>
          </label>
          <div className="qa-save">
            <button className="qa-action dark" disabled={external||restoring||storage==='corrupt'}>
              {decided?<RotateCcw size={16}/>:<ClipboardCheck size={16}/>}{decided?t.reopen:t.save}
            </button>
            <small>{t.privacy} {t.noAlert}</small>
          </div>
          {(message==='saved'||message==='need') && announce}
        </form>
        <button className="qa-return" onClick={()=>queue.current?.focus()}>{t.back} ↑</button>
      </section> : <p className="qa-empty">{t.noSelection}</p>}
    </div>}
  </div>
}

export function QualityReview(props:Context & {report:ScheduleReport}) {
  const [session,setSession] = useState<Session>()
  const [failed,setFailed] = useState(false)
  const t = qualityText[props.lang]
  useEffect(()=>{
    if (!props.report.quality) return
    const report = props.report as ReviewReport
    let cancelled = false
    reportDigest(report).then(digest=>{
      if (!cancelled) setSession(restore(report,digest))
    }).catch(()=>{if(!cancelled)setFailed(true)})
    return ()=>{cancelled=true}
  },[props.report])
  if (!props.report.quality) return <p role="alert">{t.legacy}</p>
  if (failed) return <p role="alert">{t.noCrypto}</p>
  if (!session) return <p role="status">{t.title}…</p>
  return <Workspace {...props} report={props.report as ReviewReport} initial={session}/>
}
