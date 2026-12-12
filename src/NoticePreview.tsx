import { useState } from 'react'
import { BellOff, ChevronDown, RotateCcw } from 'lucide-react'
import { dateLabel, type Language } from './schedule.ts'
import type { Finding } from './savedJourneys.ts'
import { simulate, type Draft, type Scenario } from './notice.ts'
import './noticePreview.css'

const copy = {
  en:{
    title:'Preview a timetable alert', example:'Try an alert with line 150', line:'Line',
    demo:'Archive simulation', local:'Local preview', off:'Delivery off',
    heading:(time:string)=>'Your '+time+' departure is no longer listed',
    nearby:'Other listed departures', limit:'Check these options in the journey planner. Neither is confirmed as a replacement.',
    one:'Check this option in the journey planner. It may be a different trip.',
    expires:'Preview expires', zone:'Stockholm time',
    run:'Try a simulated event', repeat:'Repeat check', restore:'Restore old time',
    unverified:'Hold the file', expire:'Jump to expiry', remove:'Simulate removal', reset:'Reset example',
    help:'Each test starts with the original preview. Nothing is sent or saved.',
    ready:'One preview. Nothing sent.',
    duplicate:'Duplicate suppressed. One preview remains.',
    cancelled:'Preview withdrawn. The original departure is listed again.',
    blocked:'Preview withheld. The latest file needs review.',
    expired:'Preview expired. The first relevant departure time has passed.',
    removed:'Preview withdrawn. The example journey was removed.',
  },
  sv:{
    title:'Förhandsvisa en avisering', example:'Prova en avisering för linje 150', line:'Linje',
    demo:'Arkivsimulering', local:'Lokal förhandsvisning', off:'Utskick avstängda',
    heading:(time:string)=>'Din avgång kl. '+time+' finns inte längre i tidtabellen',
    nearby:'Andra avgångar', limit:'Kontrollera alternativen i reseplaneraren. Det är oklart om någon av dem ersätter din tur.',
    one:'Kontrollera alternativet i reseplaneraren. Det kan vara en annan tur.',
    expires:'Förhandsvisningen upphör', zone:'Stockholmstid',
    run:'Prova en simulerad händelse', repeat:'Upprepa kontroll', restore:'Återställ tiden',
    unverified:'Pausa filen', expire:'Gå till sluttiden', remove:'Ta bort exempelresan', reset:'Återställ exemplet',
    help:'Varje test utgår från den första förhandsvisningen. Inget skickas eller sparas.',
    ready:'En förhandsvisning. Inget har skickats.',
    duplicate:'Dubbletten stoppades. En förhandsvisning återstår.',
    cancelled:'Förhandsvisningen togs bort. Den tidigare tiden finns igen.',
    blocked:'Förhandsvisningen pausades. Den senaste filen behöver granskas.',
    expired:'Förhandsvisningen har upphört. Den första aktuella avgångstiden har passerat.',
    removed:'Förhandsvisningen togs bort när exempelresan togs bort.',
  },
}
const actions:Scenario[]=['repeat','restore','unverified','expire','remove']

export function NoticePreview({draft,finding,now,lang,example=false}:{
  draft:Draft,finding:Finding,now:number,lang:Language,example?:boolean
}) {
  const t=copy[lang]
  const [action,setAction]=useState<Scenario|null>(null)
  const simulated=action && draft.mode==='demo' ? simulate(draft,finding,action,now) : null
  const state=simulated?.state ?? 'new'
  const {journey,at,options,deadline}=draft
  const label=state==='new'||state==='quiet'||state==='revised'?t.ready:t[state]
  return <details className="notice-preview" data-state={state} id={example?'preview':undefined}
    open={example && location.hash==='#preview' ? true : undefined}>
    <summary><BellOff size={17} aria-hidden/><strong>{example?t.example:t.title}</strong>
      <span>{t.off}</span><ChevronDown size={16} aria-hidden/></summary>
    <div className="notice-body">
      <div className="notice-meta">{draft.mode==='demo'?t.demo:t.local} · {t.line} {journey.route} · {dateLabel(at.day,lang,true)}</div>
      {(!simulated || simulated.draft) && <div className="notice-copy">
        <h4>{t.heading(at.clock)}</h4>
        <p>{journey.from} → {journey.to}</p>
        <div className="notice-options">{t.nearby}
          {options.map(m=><strong key={m.instant}>{m.day!==at.day && dateLabel(m.day,lang)+' · '}{m.clock}</strong>)}
        </div>
        <p>{options.length===1?t.one:t.limit}</p>
        <small>{t.expires} · {dateLabel(deadline.day,lang,true)} · {deadline.clock} · {t.zone}</small>
      </div>}
      {draft.mode==='demo' && <>
        <p className="notice-state" role="status">{label}</p>
        <div role="group" aria-label={t.run} className="notice-tests">
          {actions.map(a=><button type="button" key={a} aria-pressed={a===action}
            onClick={()=>setAction(a)}>{t[a]}</button>)}
          <button type="button" onClick={()=>setAction(null)}><RotateCcw size={14} aria-hidden/>{t.reset}</button>
        </div>
        <small>{t.help}</small>
      </>}
    </div>
  </details>
}
