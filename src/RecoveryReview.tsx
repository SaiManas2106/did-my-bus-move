import { useEffect, useRef } from 'react'
import { ArrowUpRight, ChevronDown, Download, History, RotateCcw, ShieldCheck } from 'lucide-react'
import { dateLabel, stockholmDay, type Language } from './schedule.ts'
import replay from '../validation/endurance/result.json'
import './recoveryReview.css'

const method='https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/endurance'
const first=stockholmDay(new Date(replay.start))
const last=stockholmDay(new Date(replay.end))
// Inclusive Stockholm calendar dates. Elapsed hours include a clock change.
const days=1+(Date.parse(last)-Date.parse(first))/86400000
const {checks,recovery,app,statuses}=replay
const words={
  en:{
    title:'Recovery test · '+days+' simulated days', total:checks+' recorded checks',
    scope:'This offline test used synthetic timetables and a simulated clock. It measures neither live uptime nor the reliability of your journeys.',
    headline:'What happened after interruptions?',
    restarts:'The monitor kept its history and next check time across '+recovery.restarts+' restarts. It skipped '+recovery.duplicatePollsSuppressed+' duplicate checks.',
    sleep:'The monitor ran one catch-up check after each of the '+recovery.sleepRecoveries+' simulated sleep periods.',
    crash:'In a separate crash test, the database discarded an unfinished update. The monitor compared the files once on retry.',
    record:'Recorded checks', states:['First file','Unchanged','New edition','Reissued','Held for review','Failed'],
    kept:'The monitor kept the last '+replay.retained+' checks and removed '+replay.pruned+' older entries.',
    blocked:'The app withheld advice all '+app.blocked+' times the evidence was uncertain.',
    method:'Read the test method', download:'Download test results · JSON',
  },
  sv:{
    title:'Återställningstest · '+days+' simulerade dagar', total:checks+' registrerade kontroller',
    scope:'Testet kördes offline med påhittade tidtabeller och en simulerad klocka. Det mäter varken faktisk drifttid eller hur tillförlitliga dina resor är.',
    headline:'Vad hände efter avbrotten?',
    restarts:'Bevakningen behöll historiken och tiden för nästa kontroll vid '+recovery.restarts+' omstarter. Den hoppade över '+recovery.duplicatePollsSuppressed+' dubbla kontroller.',
    sleep:'Efter vart och ett av '+recovery.sleepRecoveries+' simulerade vilolägen gjorde bevakningen en enda kontroll.',
    crash:'I ett separat kraschtest tog databasen bort en ofullständig uppdatering. Vid nästa försök jämförde bevakningen filerna en gång.',
    record:'Registrerade kontroller', states:['Första filen','Oförändrad','Ny version','Ny utgåva samma dag','För granskning','Misslyckad'],
    kept:'Bevakningen sparade de senaste '+replay.retained+' kontrollerna och tog bort '+replay.pruned+' äldre poster.',
    blocked:'Appen avstod från att ge råd vid alla '+app.blocked+' tillfällen då underlaget var osäkert.',
    method:'Läs om testmetoden', download:'Hämta testresultat · JSON',
  },
}
const states=['baseline','unchanged','updated','reissued','held','failed'] as const

function download() {
  const blob=new Blob([JSON.stringify(replay,null,2)+'\n'],{type:'application/json'})
  const url=URL.createObjectURL(blob)
  const link=document.createElement('a')
  link.href=url
  link.download='monitor-endurance.json'
  link.click()
  window.setTimeout(()=>URL.revokeObjectURL(url),5000)
}

export default function RecoveryReview({lang}:{lang:Language}) {
  const t=words[lang]
  const panel=useRef<HTMLDetailsElement>(null)
  useEffect(()=>{
    const node=panel.current!
    // The archive comparison above this lazy panel can finish after the
    // browser's initial fragment jump. Stop following it on user input.
    const wrap=node.parentElement!
    const observer=new ResizeObserver(()=>{
      if (node.open && location.hash==='#recovery') node.scrollIntoView()
      if (wrap.querySelector('.mon-stats,.mon-failure,.mon-detail [role="alert"]')) observer.disconnect()
    })
    function show() {
      observer.disconnect()
      if (location.hash!=='#recovery') return
      node.open=true
      node.scrollIntoView()
      observer.observe(wrap)
    }
    const stop=()=>observer.disconnect()
    const inputs=['pointerdown','keydown','wheel','touchstart']
    inputs.forEach(type=>window.addEventListener(type,stop,{passive:true}))
    window.addEventListener('hashchange',show)
    show()
    return ()=>{
      stop()
      inputs.forEach(type=>window.removeEventListener(type,stop))
      window.removeEventListener('hashchange',show)
    }
  },[])
  return <details className="recovery-review" id="recovery" ref={panel}>
    <summary>
      <RotateCcw size={21} aria-hidden/>
      <span><strong>{t.title}</strong>
        <small><time dateTime={first}>{dateLabel(first,lang,true)}</time> – <time dateTime={last}>{dateLabel(last,lang,true)}</time> · Stockholm</small>
      </span>
      <b>{t.total}</b><ChevronDown size={18} aria-hidden/>
    </summary>
    <div className="recovery-body">
      <div>
        <h2>{t.headline}</h2>
        <p>{t.scope}</p>
        <ul>
          <li><History size={17} aria-hidden/>{t.restarts}</li>
          <li><RotateCcw size={17} aria-hidden/>{t.sleep}</li>
          {replay.abruptProcessExit==='rolled back, compared once on retry' &&
            <li><ShieldCheck size={17} aria-hidden/>{t.crash}</li>}
        </ul>
      </div>
      <div>
        <h2>{t.record}</h2>
        <dl>{states.map((s,i)=><div key={s}><dt>{t.states[i]}</dt><dd>{statuses[s]}</dd></div>)}</dl>
        <p>{t.kept}</p>
        <p><strong>{t.blocked}</strong></p>
      </div>
      <div className="recovery-actions">
        <a href={method} tabIndex={0} target="_blank" rel="noopener noreferrer">{t.method}<ArrowUpRight size={15} aria-hidden/></a>
        <button type="button" className="mon-secondary" onClick={download}><Download size={16} aria-hidden/>{t.download}</button>
      </div>
    </div>
  </details>
}
