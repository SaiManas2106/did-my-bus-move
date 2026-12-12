import { useId, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { Bookmark, BookmarkCheck, ArrowRight } from 'lucide-react'
import type { BoardingQuery, BoardingResult } from './boarding.ts'
import { boardingExplanation } from './boardingText.ts'
import { clock } from './reviews.ts'
import { dateLabel, type Language } from './schedule.ts'
import {
  decodeJourneys, editJourneys, journeyFrom, journeyKey, journeyLimit, recheck, snapshot, storageKey,
  type Edit, type SavedContext, type SavedJourney, type StorageIssue,
} from './savedJourneys.ts'
import './savedJourneys.css'

const words = {
  en:{
    title:'Saved journeys', save:'Save journey', unsave:'Remove saved journey', view:'View saved journeys',
    privacy:'Only in this browser at this address. No alerts.',
    saveHelp:'Save the stops, line, weekday and departure time here. No alerts.',
    scope:'The local monitor covers Blekingetrafiken lines 1, 150 and 600 only.',
    ineligible:'To save a journey, choose a verified departure on matching weekdays.',
    empty:'Choose a departure in Compare schedules, then select “Save journey”.',
    open:'Choose a departure', remove:'Remove', removed:'Journey removed.', cleared:'Saved journeys cleared.',
    clear:'Clear saved journeys', confirm:'Confirm clear', cancel:'Cancel', prompt:'Remove all saved journeys from this browser?',
    archive:'Archive replay only. This example does not check the current timetable.',
    local:'Local monitor', editions:'Selected editions', line:'Line', nearby:'Other departures',
    quiet:'Same time listed', warn:'Time no longer listed', held:'Check needed',
    loading:'Opening the comparison…', offline:'No connection to the monitor.',
    unsupported:'This line or operator is outside the monitor’s coverage.',
    noReport:'Select a check that compares two editions.',
    invalid:'The comparison could not be verified.', blocked:'A failed or held check prevents a reliable result.',
    older:'This comparison is older than the latest release or the sequence of checks was interrupted.',
    stale:'The last check or edition is out of date. Wait for a fresh check.',
    pending:'A newer edition is waiting for the archive.',
    publication:'The published date could not be verified against the archive.',
    waiting:'The monitor needs two timetable editions before it can check this journey.',
    coverage:'No comparable service on this weekday in the selected window.',
    identity:'The stop names and IDs no longer match the saved journey reliably.',
    unresolved:'The timetable needs a closer look.',
    storage:{
      blocked:'This browser blocked access to saved journeys.',
      corrupt:'Saved journeys could not be read. Clear them to start again.',
      quota:'Browser storage is full. The change could not be saved.',
      full:'Journey limit reached. Remove a saved journey first.',
      changed:'Another tab changed the list. Review it and try again.',
    },
  },
  sv:{
    title:'Sparade resor', save:'Spara resa', unsave:'Ta bort sparad resa', view:'Visa sparade resor',
    privacy:'Endast i den här webbläsaren på den här adressen. Inga aviseringar.',
    saveHelp:'Spara hållplatser, linje, veckodag och avgångstid här. Inga aviseringar.',
    scope:'Den lokala bevakningen omfattar bara Blekingetrafikens linjer 1, 150 och 600.',
    ineligible:'För att spara en resa, välj en bekräftad avgång på samma veckodag.',
    empty:'Välj en avgång i Jämför tidtabeller och sedan ”Spara resa”.',
    open:'Välj en avgång', remove:'Ta bort', removed:'Resan har tagits bort.', cleared:'Sparade resor har tagits bort.',
    clear:'Rensa sparade resor', confirm:'Bekräfta rensning', cancel:'Avbryt', prompt:'Ta bort alla sparade resor från den här webbläsaren?',
    archive:'Endast arkivexempel. Den aktuella tidtabellen kontrolleras inte.',
    local:'Lokal bevakning', editions:'Valda versioner', line:'Linje', nearby:'Andra avgångar',
    quiet:'Samma tid finns kvar', warn:'Tiden finns inte kvar', held:'Behöver kontrolleras',
    loading:'Öppnar jämförelsen…', offline:'Ingen kontakt med bevakningen.',
    unsupported:'Linjen eller operatören ingår inte i bevakningen.',
    noReport:'Välj en kontroll som jämför två versioner.',
    invalid:'Jämförelsen kunde inte verifieras.', blocked:'En misslyckad eller stoppad kontroll hindrar ett säkert besked.',
    older:'Det finns en nyare version eller ett avbrott i kontrollerna.',
    stale:'Den senaste kontrollen eller versionen är inaktuell. Vänta på en ny kontroll.',
    pending:'En nyare version väntar på att läggas in i arkivet.',
    publication:'Publiceringsdatumet kunde inte bekräftas mot arkivet.',
    waiting:'Bevakningen behöver två tidtabellsversioner för att kunna kontrollera resan.',
    coverage:'Ingen jämförbar trafik för veckodagen under den valda perioden.',
    identity:'Hållplatsernas namn och ID stämmer inte säkert med den sparade resan.',
    unresolved:'Tidtabellen behöver granskas.',
    storage:{
      blocked:'Webbläsaren blockerar åtkomst till sparade resor.',
      corrupt:'Sparade resor kunde inte läsas. Rensa dem för att börja om.',
      quota:'Webbläsarens lagring är full. Ändringen kunde inte sparas.',
      full:'Listan är full. Ta bort en sparad resa först.',
      changed:'Listan ändrades i en annan flik. Kontrollera den och försök igen.',
    },
  },
}

const changed = 'saved-journeys-change'
function subscribe(notify:()=>void) {
  function onStorage(e:StorageEvent) {
    if (e.key===storageKey || e.key===null) notify()
  }
  window.addEventListener('storage',onStorage)
  window.addEventListener(changed,notify)
  window.addEventListener('pageshow',notify)
  return ()=>{
    window.removeEventListener('storage',onStorage)
    window.removeEventListener(changed,notify)
    window.removeEventListener('pageshow',notify)
  }
}

function useJourneys() {
  const raw = useSyncExternalStore(subscribe,snapshot,()=>null)
  const list = useMemo(()=>decodeJourneys(raw),[raw])
  const [failure,setFailure] = useState<StorageIssue|null>(null)
  const [busy,setBusy] = useState(false)
  async function apply(edit:Edit) {
    if (busy) return false
    setBusy(true)
    let issue:StorageIssue|null
    try {
      // Serialise writes across tabs where supported. The fallback still
      // reads the latest value and verifies the write before reporting success.
      issue = navigator.locks
        ? await navigator.locks.request(storageKey,()=>editJourneys(edit))
        : editJourneys(edit)
    } catch { issue='blocked' }
    setBusy(false)
    setFailure(issue)
    window.dispatchEvent(new Event(changed))
    return !issue
  }
  return {raw, ...list, failure, busy, apply}
}

function when(j:SavedJourney,lang:Language) {
  const weekday = new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',{
    weekday:'long', timeZone:'UTC',
  }).format(Date.UTC(2024,0,7+j.weekday))
  return weekday+' · '+clock(j.at)
}

function SaveButton({journey,lang}:{journey:SavedJourney,lang:Language}) {
  const t = words[lang]
  const {items,issue,failure,busy,apply} = useJourneys()
  const description = useId()
  const saved = items.some(item=>journeyKey(item)===journeyKey(journey))
  const local = document.querySelector('meta[name="local-monitor"]')?.getAttribute('content')==='enabled'
    && new URLSearchParams(location.search).get('mode')!=='demo'
  const monitor = '/?view=monitor&lang='+lang+'&mode='+(local?'local':'demo')+'#saved-journeys'
  const limited = journey.agency!=='Blekingetrafiken' || !['1','150','600'].includes(journey.route)
  const error = issue ?? failure
  return <div className="saved-action">
    <div className="saved-tools">
      <button type="button" className="saved-toggle" disabled={!!issue} aria-disabled={busy}
        aria-describedby={description} onClick={()=>void apply({type:saved?'remove':'add',journey})}>
        {saved ? <BookmarkCheck size={17} aria-hidden/> : <Bookmark size={17} aria-hidden/>}
        {saved ? t.unsave : t.save}
      </button>
      {(saved || error==='corrupt' || error==='full') && <a href={monitor}>{t.view}<ArrowRight size={15} aria-hidden/></a>}
    </div>
    <small id={description} aria-live="polite">
      <b>{when(journey,lang)}</b> · {saved?t.privacy:t.saveHelp} {limited && t.scope}
      {error && <span className="saved-error">{t.storage[error]}</span>}
    </small>
  </div>
}

export function SaveJourney({query,result,lang}:{query:BoardingQuery,result:BoardingResult,lang:Language}) {
  const journey = journeyFrom(query,result)
  return journey ? <SaveButton key={journeyKey(journey)} journey={journey} lang={lang}/>
    : <small>{words[lang].ineligible}</small>
}

function Card({journey:j,context,lang,remove,busy}:{
  journey:SavedJourney, context:SavedContext, lang:Language, remove:()=>void, busy:boolean
}) {
  const t = words[lang]
  const id = useId()
  const {decision,date,result,issue} = recheck(j,context)
  return <article className="saved-journey" data-decision={decision} aria-labelledby={id}>
    <div id={id}>
      <strong>{t.line} {j.route} · {when(j,lang)}</strong>
      <h3>{j.from} → {j.to}</h3>
      <span>{j.agency}</span>
    </div>
    <div>
      <strong className="saved-state">{t[decision]}</strong>
      {date && <time dateTime={date}>{dateLabel(date,lang,true)}</time>}
      <p>{result ? boardingExplanation(result.reason,lang) : issue && t[issue]}</p>
      {decision==='warn' && result && <b>{t.nearby} · {[result.earlier,result.later]
        .filter(time=>time!==null).map(time=>clock(time)).join(' · ')}</b>}
    </div>
    <button type="button" aria-describedby={id} aria-disabled={busy} onClick={remove}>{t.remove}</button>
  </article>
}

export function SavedJourneys({lang,...context}:SavedContext & {lang:Language}) {
  const t = words[lang]
  const {mode,entry,report} = context
  const {raw,items,issue,failure,busy,apply} = useJourneys()
  const [confirm,setConfirm] = useState<string|null>(null)
  const [message,setMessage] = useState<'removed'|'cleared'|null>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const error = issue ?? failure
  const compare = '/?view=compare&lang='+lang+(entry && report?'&monitor='+entry.id+'&mode='+mode:'')
  async function remove(edit:Edit) {
    if (busy) return
    const success = await apply(edit)
    setMessage(success ? edit.type==='clear'?'cleared':'removed' : null)
    setConfirm(null)
    heading.current?.focus()
  }
  return <section id="saved-journeys" className="saved-panel" aria-labelledby="saved-title">
    <div className="saved-head">
      <h2 tabIndex={-1} ref={heading} id="saved-title"><Bookmark size={20} aria-hidden/>{t.title}</h2>
      {!issue && <a href={compare}>{t.open}<ArrowRight size={16} aria-hidden/></a>}
    </div>
    {items.length>0 ? <>
      <p><b>{mode==='demo'?t.archive:t.local}</b> {entry?.report && entry.previous && entry.version &&
        <>{t.editions} · {dateLabel(entry.previous,lang,true)} → {dateLabel(entry.version,lang,true)}</>}</p>
      {items.map(j=><Card key={journeyKey(j)} journey={j} lang={lang} context={context}
        remove={()=>void remove({type:'remove',journey:j})} busy={busy}/>)}
    </> : !issue && <p>{t.empty} {t.privacy}</p>}
    <div aria-live="polite" aria-atomic="true">
      {error ? <span className="saved-error">{t.storage[error]}</span> : message && t[message]}
    </div>
    {typeof raw==='string' && (items.length>0 || issue==='corrupt') && <div className="saved-tools saved-footer">
      {confirm===null ? <>
        <span>{items.length>0 && items.length+' / '+journeyLimit+' · '}{t.privacy}</span>
        <button type="button" aria-disabled={busy} onClick={()=>setConfirm(raw)}>{t.clear}</button>
      </> : <>
        <span>{t.prompt}</span>
        <button type="button" aria-disabled={busy} onClick={()=>void remove({type:'clear',expected:confirm})}>{t.confirm}</button>
        <button type="button" aria-disabled={busy} onClick={()=>setConfirm(null)}>{t.cancel}</button>
      </>}
    </div>}
  </section>
}
