import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ArrowLeft, ArrowRight, Download, FileText, FolderOpen, Upload } from 'lucide-react'
import type { Language } from './schedule.ts'
import type { Group, Entry } from './Accuracy.tsx'
import { cause, issueText, latestFor, reviewBrief, reviewQueue, reviewSource } from './studyReview.ts'
import { cleanEvidence, JournalError, journalKey, maxEvidence, maxJournalBytes, persist, readJournal, restore,
  serialize, status, type Decision, type Session } from './reviews.ts'
import './studyDesk.css'

type Props = {
  study:string, retest:boolean, report:object, groups:Group[], url:string, back:string,
  requested:string, lang:Language, render:(entry:Entry,index:number)=>ReactNode
}
type Source = Awaited<ReturnType<typeof reviewSource>>
type Feedback = JournalError['code'] | 'saved' | 'loaded' | 'erased'

const download=(file:string,data:string,type:string)=>{
  const anchor=document.createElement('a')
  anchor.href=URL.createObjectURL(new Blob([data],{type}))
  anchor.download=file
  anchor.click()
  window.setTimeout(()=>URL.revokeObjectURL(anchor.href),15000)
}

export function StudyReview(props:Props){
  const {groups,report,retest,study,lang}=props
  const queue=useMemo(()=>reviewQueue(groups,retest),[groups,retest])
  const [source,setSource]=useState<Source|null>(null)
  const [failed,setFailed]=useState(false)
  const t=issueText(lang)
  useEffect(()=>{
    let active=true
    reviewSource(report,study,retest,queue).then(s=>{if(active)setSource(s)}).catch(()=>{if(active)setFailed(true)})
    return ()=>{active=false}
  },[queue,report,study,retest])
  return <section className="wrap desk" aria-labelledby="desk-title">
    <div className="desk-heading">
      <div><h2 id="desk-title"><FolderOpen size={22} aria-hidden/>{t.title} · {retest?t.round:t.first}</h2><p>{t.local}</p></div>
      <a href={props.back}><ArrowLeft size={16} aria-hidden/>{t.back}</a>
    </div>
    {!queue.length ? <p role="status">{lang==='en'?'No unresolved or incorrect decisions in this round.':'Inga obesvarade eller felaktiga besked i denna omgång.'}</p>
      : source ? <Desk {...props} key={source.digest} source={source} queue={queue}/>
      : failed ? <p role="alert">{lang==='en'?'Could not verify the review data. Open the local app in a secure context.':'Granskningsunderlaget kunde inte verifieras. Öppna den lokala appen i en säker miljö.'}</p>
      : <p role="status">{lang==='en'?'Checking the study…':'Kontrollerar studien…'}</p>}
  </section>
}

function Desk({source,queue,study,retest,url,requested,lang,render,groups}:Props&{source:Source,queue:ReturnType<typeof reviewQueue>}){
  const t=issueText(lang)
  const line=(en:string,sv:string)=>lang==='en'?en:sv
  const words={
    invalid:line('Check the file or enter 8 to 1,200 characters of evidence.','Kontrollera filen eller skriv 8 till 1 200 tecken med underlag.'),
    mismatch:line('This backup belongs to different evidence or a different round.','Kopian gäller annat underlag eller en annan testomgång.'),
    conflict:line('The saved history differs. Keep your note and reload before continuing.','Den sparade historiken skiljer sig. Behåll anteckningen och ladda om innan du fortsätter.'),
    limit:line('This file exceeds the 4 MB limit.','Filen är större än 4 MB.'),
    erased:line('Local history cleared.','Lokal historik raderad.'),
    saved:line('Decision recorded.','Beslut registrerat.'),
    loaded:line('History restored.','Historik återställd.')
  }
  const [session,setSession]=useState(()=>restore(source,source.digest))
  const [selected,select]=useState(requested || queue[0].entry.id)
  const [note,setNote]=useState('')
  const [busy,setBusy]=useState(false)
  const [feedback,setFeedback]=useState<Feedback|null>(null)
  const [changed,setChanged]=useState(false)
  const form=useRef<HTMLTextAreaElement>(null)
  const {journal,storage}=session
  const corrupt=storage==='corrupt'
  const disabled=changed||corrupt||busy
  const active=queue.find(i=>i.entry.id===selected)
  const itemState=(id:string)=>status(latestFor(journal,id))
  const unreviewed=queue.filter(i=>itemState(i.entry.id)==='open')
  const records = active?.entry.review?.nearby?.map(n=>n.trip)??[]
  const related=records.length ? queue.filter(i=>i!==active && i.index===active?.index &&
    i.entry.review?.nearby?.some(n=>records.includes(n.trip))) : []
  const history=journal.entries.filter(e=>e.caseId===selected)
  const isOpen=itemState(selected)==='open'
  const position=active ? queue.indexOf(active) : -1
  const next=unreviewed.find(r=>queue.indexOf(r)>position)??unreviewed[0]
  const option=({entry:c}:typeof queue[number])=><option key={c.id} value={c.id}>{c.id} · {c.route} · {c.from} {c.before} · {t.states[itemState(c.id)]}</option>
  const filename=study+(retest?'-retest':'-first')+'-review'
  useEffect(()=>{
    function block(e:BeforeUnloadEvent){
      if(note.trim() || (storage==='memory' && journal.entries.length)){
        e.preventDefault()
        e.returnValue=true
      }
    }
    function other(e:StorageEvent) {
      if(e.key===journalKey(source.digest)||e.key===null)setChanged(true)
    }
    window.addEventListener('beforeunload',block)
    window.addEventListener('storage',other)
    return ()=>{window.removeEventListener('beforeunload',block);window.removeEventListener('storage',other)}
  },[source,storage,note,journal])
  function choose(id:string) {
    if(id===selected || busy || (note.trim()&&!window.confirm(line('Discard the unsaved note?','Vill du ta bort den osparade anteckningen?'))))return
    select(id)
    setNote('')
    setFeedback(null)
    window.history.replaceState(null,'',url+'&case='+id)
  }
  function failed(e:unknown){
    setFeedback(e instanceof JournalError?e.code:'invalid')
  }
  function record(outcome:Decision['outcome']) {
    try {
      const row={caseId:selected,evidence:cleanEvidence(note),at:new Date().toISOString(),outcome}
      const updated=readJournal(serialize({...journal,entries:[...journal.entries,row]}),journal,source.quality.cases)
      setSession(persist(session,updated))
      setFeedback('saved')
      setNote('')
    } catch (e){failed(e); form.current?.focus()}
  }
  async function load(file:File){
    setBusy(true)
    try{
      if(file.size>maxJournalBytes)throw new JournalError('limit')
      const updated=readJournal(await file.text(),journal,source.quality.cases)
      const added=updated.entries.length-journal.entries.length
      if(added && !window.confirm(line('Restore '+added+' additional decisions?','Återställ ytterligare '+added+' beslut?')))return
      setSession(persist(session,updated))
      setFeedback('loaded')
    }catch(e){failed(e)}finally{setBusy(false)}
  }
  function clear(){
    if(!window.confirm(line('Delete this round’s local history? Download a backup first.','Radera lokal historik för denna omgång? Hämta en kopia först.')))return
    try{
      setSession(persist(session,{...journal, entries:[]},true))
      setFeedback('erased')
    }catch(e){failed(e)}
  }
  return <>
    <div className="desk-tools">
      <label>{groups.length===2 ? line('Cases across both comparisons','Fall från båda jämförelserna') : line('Cases across all comparisons','Fall från alla jämförelser')}
        <select value={active?selected:''} disabled={busy} onChange={e=>choose(e.target.value)}>
          {!active && <option value="" disabled>{line('Select a case','Välj ett fall')}</option>}
          {study==='independent'||study==='holdout26' ? [...new Set(queue.map(i=>cause(i.entry)))].map(reason=>{
            const rows=queue.filter(i=>cause(i.entry)===reason)
            return <optgroup key={reason} label={t.labels[reason]+' · '+rows.length}>{rows.map(option)}</optgroup>
          }) : queue.map(option)}
        </select>
      </label>
      <span role="status">{corrupt?'—':unreviewed.length+' / '+queue.length} {line('open','öppna')}</span>
      <button className="desk-primary" disabled={busy||!next||next===active||corrupt} onClick={()=>choose(next.entry.id)}>{line('Next open case','Nästa öppna fall')}<ArrowRight size={16} aria-hidden/></button>
    </div>
    {changed && <p className="desk-warning" role="alert">{words.conflict}</p>}
    {storage==='memory' && <p className="desk-warning" role="alert">{line('Storage unavailable. Download your work before leaving this tab.','Lagring saknas. Hämta arbetet innan du lämnar fliken.')}</p>}
    {corrupt && <p className="desk-warning" role="alert">{line('Saved history cannot be read. Download the damaged file before clearing it.','Sparad historik kan inte läsas. Hämta den skadade filen innan du raderar den.')}</p>}
    {active ? <div className="desk-body">
      {render(active.entry as Entry,active.index)}
      <section className="desk-form" aria-labelledby="issue-kind">
        <h3 id="issue-kind">{t.labels[cause(active.entry)]}</h3>
        <p>{t.prompts[cause(active.entry)]}</p>
        {!!related.length && <div className="desk-related">
          {line('Same archive trip','Samma tur i arkivet')}
          {related.map(({entry:c})=><button key={c.id} onClick={()=>choose(c.id)}>{c.id} · {c.from} {c.before}<ArrowRight size={14} aria-hidden/></button>)}
        </div>}
        <strong className="desk-state">{corrupt?'—':t.states[itemState(selected)]}</strong>
        <label>{line('Evidence and source','Underlag och källa')}
          <textarea ref={form} value={note} rows={4} maxLength={maxEvidence} disabled={disabled}
            aria-describedby="note-rule" onChange={e=>{setNote(e.target.value);setFeedback(null)}}/>
        </label>
        <small id="note-rule">{line('8–1,200 characters. Include the document, page and reason. Leave out personal data.',
          '8–1 200 tecken. Ange dokument, sida och skäl. Utelämna personuppgifter.')}</small>
        <div className="desk-actions">
          {isOpen ? <>
            <button disabled={disabled} className="desk-primary" onClick={()=>record('confirmed')}>{line('Confirm discrepancy','Bekräfta avvikelse')}</button>
            <button disabled={disabled} onClick={()=>record('dismissed')}>{line('Mark as explained','Markera som förklarad')}</button>
          </> : <button disabled={disabled} onClick={()=>record('reopened')}>{line('Reopen case','Öppna igen')}</button>}
        </div>
        {history.length>0 && <details key={selected} className="desk-history">
          <summary>{line('Decision history','Beslutshistorik')} · {history.length}</summary>
          {history.map((d,i)=><div key={i}><strong>{t.states[d.outcome]}</strong>
            <time dateTime={d.at}>{d.at.slice(0,19).replace('T',' ')} UTC</time><p>{d.evidence}</p></div>)}
        </details>}
      </section>
    </div> : <p role="alert">{line('That case is outside this review. Select one from the list.','Det här fallet ingår inte i granskningen. Välj ett fall i listan.')}</p>}
    {feedback && <p role={['saved','loaded','erased'].includes(feedback)?'status':'alert'} className="desk-feedback">{words[feedback]}</p>}
    <div className="desk-data">
      <div className="desk-actions">
        <button disabled={corrupt||busy||changed} onClick={()=>download(filename+'-'+lang+'.txt',reviewBrief(queue,journal,study,retest,lang),'text/plain;charset=utf-8')}>
          <FileText size={17} aria-hidden/>{line('Download review brief','Hämta granskningsrapport')}</button>
        <button disabled={busy} onClick={()=>download(filename+(corrupt?'-damaged':'')+'.json',corrupt?session.raw!:serialize(journal),'application/json')}>
          <Download size={17} aria-hidden/>{corrupt?line('Damaged file','Skadad fil'):line('Back up history','Säkerhetskopiera')}</button>
      </div>
      <details>
        <summary>{line('Restore or clear local history','Återställ eller radera lokal historik')}</summary>
        <p>{line('The report includes all listed cases and saved notes. A backup can add decisions to this round only.','Rapporten innehåller alla listade fall och sparade anteckningar. Kopian kan endast lägga till beslut i denna omgång.')}</p>
        <label><Upload size={15} aria-hidden/>{line('Restore JSON backup','Återställ JSON-kopia')}
          <input type="file" accept=".json" disabled={disabled||!!note.trim()} onChange={e=>{const f=e.target.files?.[0];e.target.value='';if(f)void load(f)}}/>
        </label>
        <button disabled={changed||busy||!!note.trim()||(!corrupt&&!journal.entries.length)} onClick={clear}>{line('Clear this history','Radera denna historik')}</button>
        <small>SHA-256 · {source.digest}</small>
      </details>
    </div>
  </>
}
