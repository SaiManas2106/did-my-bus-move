import type { Language } from './schedule.ts'
import './splitEvidence.css'

type Option = {
  fromLine:string, toLine:string, departure:string, junction:string, at:string,
  minimumSeconds:number, waitSeconds:number, next:string, arrival:string,
  incoming:string, outgoing:string, platform:string
}
export type Connections = Record<string,Option[]>

// This dated history has no path into saved journeys, alert logic or scores.
export function OrdinaryConnections({items,lang}:{items?:Option[],lang:Language}) {
  if (!items?.length) return null
  const en=lang==='en'
  const first=items[0]
  const line=en?'Line ':'Linje '
  return <details className="ordinary-connections">
    <summary>{en?'What if you changed buses at ':'Om du bytte buss vid '}{first.at}?</summary>
    <p>{en?'11 December 2026 · A regular change here needs at least ':'11 december 2026 · Ett vanligt byte här kräver minst '}
      {first.minimumSeconds/60} min. {en?
      'Each example keeps the first bus and checks a later departure from the same platform.':
      'Varje exempel behåller den första bussen och visar en senare avgång från samma hållplatsläge.'}</p>
    {items.map(c=><div key={c.incoming} className="connection-plan">
      <div>
        <span>{line}{c.fromLine} <b>{c.departure} → {c.junction}</b></span>
        <span>{en?'Wait':'Väntetid'} <b>{c.waitSeconds/60} min</b></span>
        <span>{line}{c.toLine} <b>{c.next} → {c.arrival}</b></span>
      </div>
      {c.waitSeconds===c.minimumSeconds && <p className="connection-tight">{en?
        'This leaves no time beyond the minimum.':'Ingen marginal utöver minsta bytestiden.'}</p>}
      <details>
        <summary>{en?'Trip IDs and platform':'Tur-ID och hållplatsläge'} · {c.departure}</summary>
        <code>{c.incoming} / {c.outgoing}</code>
        <p>{en?'Regional platform':'Hållplatsläge i regionalfilen'} · {c.platform}</p>
      </details>
    </div>)}
    <p>{en?'Both national files list these times. Regional times are approximate. The transfer is unconfirmed and the files do not establish permission to stay aboard.':
      'Båda nationella filerna visar dessa tider. Tiderna i regionalfilen är ungefärliga. Bytet är inte garanterat och det framgår inte om du får sitta kvar.'}</p>
    <a href="https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/continuity/CONNECTIONS.md" tabIndex={0} target="_blank" rel="noopener noreferrer">
      {en?'How we checked the transfers':'Så kontrollerade vi bytena'}
    </a>
  </details>
}
