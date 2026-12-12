import type { Language } from './schedule.ts'
import type { StopTime } from './stopTime.ts'
import { StopTimeNote } from './StopTimeNote.tsx'
import { OrdinaryConnections, type Connections } from './OrdinaryConnections.tsx'
import { ArrowUpRight, FileSearch } from 'lucide-react'
import './splitEvidence.css'

type Reading = {
  side:string, departure:string, middle:string, intermediate:string, arrival:string,
  printedMiddle:string, printedArrival:string, page:number, trips:string[],
  minimumSeconds:number|null, platform?:string|null, revisits:boolean, departureExact?:boolean
}
type ReviewedCase = {route:string, entries:Reading[], stopTime:StopTime}
export type SplitReview = {
  sources:Record<string,{url:string}[]>, cases:Record<string,ReviewedCase>, connections?:Connections
}

export const disagrees=(r:Reading)=>r.intermediate!==r.printedMiddle || r.arrival!==r.printedArrival

function Record({row:r,lang,url}:{row:Reading,lang:Language,url:string}) {
  const en=lang==='en'
  const split=r.trips.length===2
  const gap=r.minimumSeconds
  return <div className="split-record">
    <div>
      <a href={url+'#page='+r.page} target="_blank" rel="noopener noreferrer">
        {r.departure} → {r.printedArrival} <small>{en?'p.':'s.'} {r.page}</small><ArrowUpRight size={13} aria-hidden/>
        <span className="sr">{en?' · Printed journey':' · Tryckt resa'} · {r.side==='before'?(en?'17 July':'17 juli'):(en?'11 December':'11 december')} 2026</span>
      </a>
      <span>{split ? (en?'Two records':'Två turer') : (en?'One record':'En tur')}</span>
    </div>
    <p>Via {r.middle} · {r.printedMiddle}</p>
    {disagrees(r) && <p className="split-mismatch">
      {en?'National archive':'Nationellt arkiv'} · {r.departure} → {r.intermediate} → {r.arrival}
    </p>}
    <details>
      <summary>{en?'Check source records':'Granska källposter'}</summary>
      <p>{en?'National trip IDs':'Nationella tur-ID'}</p>
      <code>{r.trips.join(' / ')}</code>
      {split && <p>{gap ? (en
        ? 'The records meet with no time to change. The general minimum for a transfer here is '+gap/60+' min.'
        : 'Turerna möts utan tid för byte. Den allmänna minsta bytestiden här är '+gap/60+' min.')
        : (en?'The general minimum transfer time is zero. This does not confirm a through ride.'
          :'Minsta bytestiden är noll. Det bekräftar inte att du kan sitta kvar.')}</p>}
      {r.platform && <p>{en?'Both records use regional platform ID ':'Båda turerna använder regionalt hållplatsläge '}{r.platform}.</p>}
      {r.revisits && <p>{en?'The second record visits this stop again after the destination.'
        :'Den andra turen passerar hållplatsen igen efter resmålet.'}</p>}
      {r.departureExact===false && <p>{en
        ? 'The regional file marks the boarding time as approximate.'
        : 'I den regionala filen är avgångstiden ungefärlig.'}</p>}
    </details>
  </div>
}

export function SplitEvidence({review,id,lang,connections}:{
  review:SplitReview,id:string,lang:Language,connections?:Connections
}) {
  const item=review.cases[id]
  const [old,...next]=item.entries
  const [july,december]=review.sources[item.route]
  const en=lang==='en'
  const different=item.entries.some(disagrees)
  return <>
    <StopTimeNote finding={item.stopTime} at={old.departure} lang={lang}/>
    <div className="split-source">
      <div className="split-title"><FileSearch size={17} aria-hidden/>
        <h4>{en?'Printed journeys and archive records':'Tryckta resor och arkivposter'}</h4>
      </div>
      {different && <p className="split-mismatch">{en?'One minute differs': 'En minut skiljer'} · {
        old.intermediate!==old.printedMiddle ? old.middle : en?'Arrival':'Ankomst'} · {
        old.intermediate!==old.printedMiddle ? old.printedMiddle : old.printedArrival} {en?'in print':'i tryck'}, {
        old.intermediate!==old.printedMiddle ? old.intermediate : old.arrival} {en?'in the archive':'i arkivet'}.</p>}
      <p>{en?'The operator shows one journey in print. The archive splits it into two records. Neither source says whether riders can stay aboard.'
        :'Operatören visar en resa i tidtabellen. Arkivet delar upp den i två turer. Ingen av källorna anger om du får sitta kvar.'}</p>
      <details className="split-options">
        <summary>{en?'Compare the printed times':'Jämför de tryckta tiderna'}</summary>
        <h5>{en?'17 July · Original departure':'17 juli · Ursprunglig avgång'}</h5>
        <Record row={old} lang={lang} url={july.url}/>
        <h5>{en?'11 December · Nearby listings':'11 december · Närliggande avgångar'}</h5>
        {next.map(r=><Record key={r.departure} row={r} lang={lang} url={december.url}/>)}
        <p>{en?'Times are from 2026. A nearby departure may be a different service. The December regional feed lists the same trip IDs. July regional data was unavailable.'
          :'Tiderna gäller 2026. En närliggande avgång kan vara en annan tur. Den regionala decemberfilen visar samma tur-ID. Regionala uppgifter saknades för juli.'}</p>
        <a href="https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/continuity" target="_blank" rel="noopener noreferrer">
          {en?'Sources and checks':'Källor och kontroller'} <ArrowUpRight size={14} aria-hidden/>
        </a>
      </details>
      <OrdinaryConnections items={connections?.[id]} lang={lang}/>
    </div>
  </>
}
