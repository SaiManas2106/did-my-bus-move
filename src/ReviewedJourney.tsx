import {useEffect,useRef,useState} from 'react'
import {ArrowUpRight, CircleCheck, CircleHelp} from 'lucide-react'
import type {Language} from './schedule.ts'
import {openSchedule,type Corridor,type ScheduleFinding} from './reviewedSchedule.ts'
import {question,reproduce,type HolidayQuestion,type HolidayGroup} from './holidayStudy.ts'
import retest from '../validation/holiday26/timetable.json'
import airport from '../validation/remaining/airport.json' with {type:'json'}
import short from '../validation/remaining/short.json' with {type:'json'}
import regional from '../validation/holiday26/regional.json'

const guide='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/holiday26/'
const traffic='https://www.trafiklab.se/docs/using-trafiklab-data/frequently-asked-questions/'
const outward={target:'_blank',rel:'noopener noreferrer'}
export const regionalCases=regional.cases.map(row=>({...row,group:'regional' as const}))
export const regionalById=new Map(regionalCases.map(row=>[row.id,row]))
const decisions=new Map(retest.cases.map(row=>[row.id,row]))

type Entry=typeof regionalCases[number]
const labels=(lang:Language)=>(en:string,sv:string)=>lang==='en'?en:sv
export function RegionalJourney({entry:r,lang,compact=false}:{entry:Entry,lang:Language,compact?:boolean}){
  const tr=labels(lang)
  const status=!r.oldListed?'disputed':r.same?'retained':'changed'
  const Icon=r.oldListed?CircleCheck:CircleHelp
  return <section className="dated-evidence" data-review={r.id} data-minute={status}>
    <div className="dated-cap"><span><Icon size={16} aria-hidden/>Skånetrafiken · 561</span><b>{r.id}</b></div>
    {!compact&&<h2>{r.from} → {r.to}</h2>}
    <strong>{!r.oldListed?tr('Old journey needs review','Den tidigare resan behöver granskas'):
      r.same?tr('Same boarding minute','Samma avgångstid'):tr('Boarding minute changed','Ändrad avgångstid')}</strong>
    <div className="dated-list">
      {[false,true].map(later=><div key={String(later)}>
        <div className="dated-label">{later?tr('25 Dec','25 dec'):tr('18 Dec','18 dec')}
          {later&&!r.same&&tr(' · Next shown',' · Nästa visade')}</div>
        <span>{tr('Board','Påstigning')} · {later?r.board:r.oldBoard}</span>
        <b>{later?r.time:r.oldTime}</b>
        <span>{tr('Arrival','Ankomst')} · {later?r.end:r.oldEnd}</span>
        <b>{later?r.arrival:r.oldArrival}</b>
      </div>)}
    </div>
    {!r.oldListed&&<p className="dated-issue">{tr(
      'The short journey to Näsum appears in print and the archives. The dated planner did not show it. This cannot establish a cancellation. No decision.',
      'Kortturen till Näsum finns i tidtabellen och i arkiven. Reseplaneraren visade den inte för resdagen. Det bevisar ingen inställd tur. Inget besked.')}</p>}
    {r.same&&r.oldArrival!==r.arrival&&<p>{tr('The boarding minute stays the same, but the scheduled arrival changes.','Avgångstiden är oförändrad men ankomsttiden ändras.')}</p>}
    {r.reason==='partial'&&<p>{tr('Another bus calls at the same minute in the opposite direction. We checked the order of the stops.',
      'En annan buss stannar samma minut i motsatt riktning. Vi kontrollerade hållplatsernas ordning.')}</p>}
    {r.reason==='no_nearby'&&<p>{tr('No journey within two hours. The timetable check covers the whole service day.',
      'Ingen resa inom två timmar. Kontrollen omfattar hela trafikdygnet.')}</p>}
    {r.afterWindow&&<p>{tr('The next option starts after the original 22:59 cutoff. It is shown for context only.',
      'Nästa tur går efter urvalets slut kl. 22:59. Den visas bara som jämförelse.')}</p>}
    <p>{tr('Signal the driver to board and use the stop button to get off. Code 3 describes that request. It does not indicate advance booking.',
      'Visa föraren att du vill åka med och tryck på stoppknappen när du vill gå av. Kod 3 avser den signalen och innebär ingen förbokning.')}</p>
    <p className="dated-limit">{tr('Scheduled minutes only. No passenger alert.','Endast tidtabellstider. Ingen varning till resenärer.')}</p>
    <div className="dated-links">
      <a href={traffic} {...outward}>{tr('How code 3 works','Så fungerar kod 3')}<ArrowUpRight size={14} aria-hidden/></a>
      <a href={r.pdf+'#page='+r.page} {...outward}>{tr('25 Dec · p. ','25 dec · s. ')}{r.page}<ArrowUpRight size={14} aria-hidden/></a>
      <a href={guide+'REGIONAL.md'} {...outward}>{tr('Compare sources','Jämför källor')}</a>
      <a href={'/?view='+(compact?'demo&lang='+lang+'&step=review':'accuracy&lang='+lang+'&study=holiday26')+'&case='+r.id}>
        {compact?tr('All regional checks','Alla regionkontroller'):tr('Original test','Första testet')}</a>
    </div>
  </section>
}

type ReplayProps={period:Corridor,group:HolidayGroup,c:HolidayQuestion,lang:Language,demo?:boolean}
export function Replay({period,group,c,lang,demo=false}:ReplayProps){
  const tr=labels(lang)
  const [state,setState]=useState<'ready'|'checking'|'verified'|'failed'>('ready')
  const bay=Object.hasOwn(airport.cases,c.id)?airport.cases[c.id as keyof typeof airport.cases]:null
  const working=short.holds.includes(c.id)
  const [finding,show]=useState<ScheduleFinding|null>(null)
  const active=useRef<AbortController|null>(null)
  useEffect(()=>()=>active.current?.abort(),[])
  async function verify(){
    const controller=new AbortController()
    active.current?.abort()
    active.current=controller
    show(null)
    setState('checking')
    const timer=setTimeout(()=>controller.abort(),15000)
    try{
      const response=await fetch('/comparisons/holiday'+period+'.json',{signal:controller.signal,mode:'same-origin',redirect:'error',cache:'no-store'})
      const {file,compare}=await openSchedule(response,period)
      const original=reproduce(file,group,c)
      const row=decisions.get(c.id)
      const followup=compare(question(group,c))
      const status=followup?.status??(original.decision==='quiet'?'same':original.decision==='warn'?'changed':null)
      if(!row||row.status!==status||row.corridor!==period||
         row.oldTrip!==(followup?.old.trip??original.oldId)||row.match!==(followup?.match?.trip??original.newId)||
         row.originId!==(followup?.originId??original.originId)||row.destinationId!==(followup?.destinationId??original.destinationId)||
         row.evidence!==(followup?.evidence??original.reason)||controller.signal.aborted)throw Error('Replay mismatch')
      if(active.current===controller){show(followup);setState('verified')}
    }catch{
      if(active.current===controller){show(null);setState('failed')}
    }finally{clearTimeout(timer)}
  }
  return <div className="holiday-replay">
    <button type="button" onClick={()=>void verify()} disabled={state==='checking'}>
      {state==='checking'?tr('Checking…','Kontrollerar…'):demo?tr('Check against archive','Kontrollera mot arkivet'):tr('Replay this question','Kör om frågan')}</button>
    <span role="status" data-replay={state}>
      {state==='verified'?tr('Verified file. The checker reproduced this result.','Filen är verifierad. Kontrollen gav samma resultat.'):
       state==='failed'?tr('Could not verify the file or reproduce the result. The original score is unchanged.',
         'Kunde inte verifiera filen eller återskapa resultatet. Den ursprungliga poängen är oförändrad.'):''}
      {finding&&state==='verified'&&<strong data-timetable={finding.status}>
        {finding.status==='disputed'?tr('Source conflict · still held','Källorna skiljer sig · fortsatt öppet'):
          finding.status==='same'?tr('Timetable retest · same minute','Omtest av tidtabellen · samma minut'):
          tr('Timetable retest · changed minute','Omtest av tidtabellen · ändrad minut')}</strong>}
    </span>
    {state==='verified'&&finding?.status==='disputed'&&(bay||working)&&<div className="holiday-scope" data-source-review={c.id}>
      <b>{bay?tr('Same departure, different arrival bay','Samma avgång, annat ankomstläge'):
        tr('Same line and bay, opposite direction','Samma linje och läge, motsatt riktning')}</b>
      {bay?<><p>{tr('12 Dec','12 dec')} · Kallinge torg B {bay.boarding} → Fanjunkarevägen A {bay.oldArrival}</p>
        <p>{tr('26 Dec','26 dec')} · Kallinge torg B {bay.boarding} → Fanjunkarevägen C ≈ {bay.arrival}</p>
        <p>{tr('The planner lists the stop on the airport trip. The printed grid omits it. The two bays are about 78 m apart in a straight line.',
          'Reseplaneraren visar hållplatsen på flygplatsturen. Den saknas i den tryckta tabellen. Det är cirka 78 m fågelvägen mellan lägena.')}</p></>:
        <p>{tr('The 14:58 shown at Bromölla station A has already passed Axeltorp and Näsum. The 15:00 bus is a different trip. Neither verifies the printed short trip.',
          'Turen kl. 14:58 vid Bromölla station A har redan passerat Axeltorp och Näsum. Bussen kl. 15:00 är en annan tur. Ingen av dem bekräftar den tryckta kortturen.')}</p>}
      <div className="holiday-links"><a href={guide+'../remaining/'+(bay?'airport':'short')+'.md'} {...outward}>
        {tr('Compare the sources','Jämför källorna')}<ArrowUpRight size={14} aria-hidden/></a>
        <a href={guide+'../remaining/POLICY.md'} {...outward}>
          {tr('What would resolve this?','Vad kan avgöra frågan?')}<ArrowUpRight size={14} aria-hidden/></a></div>
    </div>}
  </div>
}
