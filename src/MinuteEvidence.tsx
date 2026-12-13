import { ArrowDownToLine, ArrowUpRight, Clock3 } from 'lucide-react'
import type { Language } from './schedule.ts'
import findings from '../validation/discrepancies/result.json'
import './minuteEvidence.css'

type Case = typeof findings.cases[number]
const guide='https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/discrepancies'

export function MinuteEvidence({id,lang,save}:{id:string,lang:Language,save:(data:object,file:string)=>void}) {
  const c=findings.cases.find(item=>item.id===id)
  if(!c) return null
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const column=c.kind==='column'
  const branch=c.kind==='branch'
  const route=tr('Line ','Linje ')
  const links=[
    [c.gridUrl,route+c.route+tr(' · grid',' · tabell')],
    [c.accessibleUrl,route+c.route+tr(' · stop list',' · hållplatslista')],
    [c.cityUrl,route+'4 · Rödeby'],
  ]
  const path=(item:Case)=>'/?view=accuracy&lang='+lang+'&study='+(item.id.startsWith('P')?'fresh':'north')+'&run=retest&case='+item.id
  return <section className="minute-study" aria-labelledby="minute-title">
    <h4 id="minute-title"><Clock3 size={17} aria-hidden/>{column ? tr('Two stops on the same trip','Två hållplatser på samma tur')
      : branch ? tr('Two routes at the same minute','Två körvägar samma minut')
      : tr('Arrival and departure at Rödeby','Ankomst och avgång i Rödeby')}</h4>
    <p>{column
      ? tr('The printed line 173 times are one minute later at Rödeby and Fridlevstad. The difference continues to Bygatan Tving.',
        'De tryckta tiderna för linje 173 är en minut senare i Rödeby och Fridlevstad. Skillnaden kvarstår till Bygatan Tving.')
      : tr('The printed minute matches the archived arrival on line 4. Boarding is closed on that incoming trip at Rödeby.',
        'Den tryckta tiden stämmer med linje 4:s ankomst i arkivet. Påstigning är inte tillåten på den ankommande turen i Rödeby.')}</p>
    <dl>{[
      [tr('Printed 4','Tryckt 4')+' · '+(c.cityRole==='arrival'?tr('arrival','ankomst'):tr('departure','avgång')),c.cityMinute],
      [tr('Printed ','Tryckt ')+c.route+' · Rödeby',c.printedBoundary],
      [tr('Archive 4 · arrival','Arkiv 4 · ankomst'),c.incomingArrival],
      [tr('Archive ','Arkiv ')+c.route+tr(' · departure',' · avgång'),c.regionalDeparture],
    ].map(([label,minute])=><div key={label}><dt>{label}</dt><dd>{minute}</dd></div>)}</dl>
    {branch && <p>{tr(`Both departures at ${c.regionalDeparture} carry number 172. Only the trip towards ${c.regionalTerminus} calls at ${c.to}. The trip towards ${c.otherTerminus} skips it.`,
      `Båda avgångarna kl. ${c.regionalDeparture} går som linje 172. Bara turen mot ${c.regionalTerminus} stannar vid ${c.to}. Turen mot ${c.otherTerminus} passerar utan att stanna där.`)}</p>}
    <strong>{tr('The boarding minute is still unconfirmed. No alert.','Avgångstiden är fortfarande obekräftad. Ingen avisering.')}</strong>
    <details>
      <summary>{tr('Check the sources','Granska källorna')} · {c.editions.length} {tr('archive files','arkivfiler')}</summary>
      <div className="minute-links">{links.map(([url,title])=><a key={url} href={url} target="_blank" rel="noopener noreferrer">{title}<ArrowUpRight size={14} aria-hidden/></a>)}</div>
      <ol>{c.editions.map(e=><li key={e.edition+e.date}>
        <strong>{e.edition}</strong> · {tr('Service day','Trafikdag')} {e.date}
        <span>4 · {e.incomingArrival} · {e.incomingTrip}</span>
        <span>{c.route} · {e.regionalDeparture} · {e.trip}</span>
        {e.otherTrip && <span>{c.route} · {e.otherTerminus} · {e.otherTrip}</span>}
        <span>{c.from} {e.archived} → {c.to} {e.archivedDestination}</span>
      </li>)}</ol>
      <a href={guide} target="_blank" rel="noopener noreferrer">{tr('How we traced each minute','Så följde vi upp tiderna')}<ArrowUpRight size={14} aria-hidden/></a>
      <button onClick={()=>save(findings,'boarding-minutes.json')}><ArrowDownToLine size={15} aria-hidden/>{tr('All eight cases','Alla åtta fall')} · JSON</button>
    </details>
    <nav aria-label={tr('Unconfirmed minutes','Obekräftade tider')}>
      {findings.cases.map(item=><a key={item.id} href={path(item)} aria-current={c.id===item.id?'page':undefined}
        aria-label={item.id+' · '+item.from+' '+item.printed}>{item.id}</a>)}
    </nav>
  </section>
}
