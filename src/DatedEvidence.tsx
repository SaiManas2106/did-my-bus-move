import {ArrowUpRight, Check, ChevronLeft, ChevronRight, MapPin} from 'lucide-react'
import type { Language } from './schedule.ts'
import { planner } from './schedule.ts'
import review from '../validation/holiday26/decisions.json'
import hashes from '../validation/readiness/public.sha256.json'
import {readHolidayReport} from './holidayStudy.ts'
import './datedEvidence.css'

// Use one owner for the pinned file list in both views. The local monitor
// only serves build assets with a single extension.
export function readDatedReport(response:Response,group:'ronneby'|'karlshamn'|'regional'){
  return readHolidayReport(response,hashes[('comparisons/holiday'+group+'.json') as keyof typeof hashes])
}

export const decisions=review.cases
export const decisionById=new Map(decisions.map(row=>[row.id,row]))
type Entry=typeof decisions[number]
const guide='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/holiday26/'
export const demoURL=(lang:Language,step='story',id='')=>
  '/?view=demo&lang='+lang+'&step='+step+(id?'&case='+encodeURIComponent(id):'')
const studyURL=(lang:Language,id:string)=>'/?view=accuracy&lang='+lang+'&study=holiday26&case='+id
const external={target:'_blank', rel:'noopener noreferrer'}

export function DatedEvidence({entry:r,lang,compact=false}:{entry:Entry,lang:Language,compact?:boolean}){
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const airport=r.group==='airport', split=r.group==='karlshamn'
  const platform=r.oldEnd!==r.end && r.same
  const changed=r.same?tr('Same boarding minute','Samma avgångstid'):tr('Boarding minute changed','Ändrad avgångstid')
  const dates=[r.oldDate,r.date].map(d=>new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',
    {day:'numeric',month:'short',timeZone:'UTC'}).format(new Date(d)))
  return <section className="dated-evidence" data-review={r.id} data-minute={r.same?'retained':'changed'}>
    <div className="dated-cap"><span><Check size={16} aria-hidden/>{tr('Planner review · 14 Dec 2026','Reseplaneraren · 14 dec 2026')}</span>
      <b>{r.id}</b></div>
    {!compact&&<h2>{r.from} → {r.to}</h2>}
    <strong>{changed}{platform&&tr(' · Different arrival platform',' · Nytt ankomstläge')}</strong>
    <div className="dated-list">
      {[false,true].map((later,i)=>{
        const dep=later?r.time:r.oldTime
        const destination=later?r.arrival:r.oldArrival
        return <div key={i}>
          <div className="dated-label">{dates[i]}{later&&!r.same&&tr(' · Next shown',' · Nästa visade')}</div>
          {dep?<><span>{tr('Board','Påstigning')} · {tr('Bay','Läge')} {later?r.board:r.oldBoard}</span>
            <b>{dep}</b>
            {split&&<span className="dated-middle">Stora vägen · {later?r.boundary:r.oldBoundary}</span>}
            <span>{tr('Arrive','Ankomst')} · {tr('Bay','Läge')} {later?r.end:r.oldEnd}</span>
            <b>{destination}</b></>:<p>{tr('No later departure in the study window.','Ingen senare avgång inom urvalet.')}</p>}
        </div>
      })}
    </div>
    <p>{airport?tr(
      'The Sunday grid leaves this stop blank. The planner shows a direct bus towards Ronneby Airport and an arrival at bay C. The original printed reading counted this as a change.',
      'I söndagstabellen är raden tom. Reseplaneraren visar en direktresa mot Ronneby Airport med ankomst till läge C. I första testet räknades detta som en ändring.'):
      split?tr('The planner shows zero transfers on both journeys. The archive splits the trip at Stora vägen. Use the first call at Svängsta centrum, before the return loop.',
        'Reseplaneraren visar noll byten för båda resorna. Arkivet delar turen vid Stora vägen. Första ankomsten till Svängsta centrum gäller, före returen.'):
      tr('The dated planner and the archive agree on the boarding minute comparison. The regional file distinguishes the physical stops.',
        'Reseplaneraren och arkivet ger samma besked om avgångstiden. Regionfilen skiljer på hållplatslägena.')}</p>
    {r.priorOption&&<p>{tr('The planner brackets the old time with','Reseplaneraren visar tiderna före och efter den gamla tiden')} <b>{r.priorOption} / {r.time}</b>.</p>}
    {r.platformNote&&<p>{tr('The archive no longer lists bay A alongside D. The planner uses D on both dates.',
      'Arkivet visar inte längre läge A tillsammans med D. Reseplaneraren visar D båda dagarna.')}</p>}
    {r.time>'22:59'&&<p>{tr('This later option is outside the original study window.','Den senare avgången ligger utanför testets tidsintervall.')}</p>}
    <p className="dated-limit">{tr('Approximate times · Schedule review only. No passenger alert.','Cirkatider · Endast tidtabellsgranskning. Ingen varning till resenärer.')}</p>
    <div className="dated-links">
      <a href={planner} {...external}>{tr('Open planner','Öppna reseplaneraren')}<ArrowUpRight aria-hidden size={14}/></a>
      <a href={r.pdf+'#page='+r.page} {...external}>{tr('26 Dec · p. ','26 dec · s. ')}{r.page}<ArrowUpRight aria-hidden size={14}/></a>
      <a href={guide+(split?'SPLIT.md':'AIRPORT.md')} {...external}>{tr('Compare sources','Jämför källor')}<ArrowUpRight aria-hidden size={14}/></a>
      <a href={compact?demoURL(lang,'review',r.id):studyURL(lang,r.id)}>{compact?tr('All dated checks','Alla datumkontroller'):tr('Original test','Första testet')}</a>
    </div>
  </section>
}

export function ReviewChooser({lang}:{lang:Language}){
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const params=new URLSearchParams(location.search)
  const id=params.get('case')??'X126'
  const r=decisionById.get(id)
  if(!r||params.getAll('case').length>1)return <div role="alert">
    <p>{tr('No single journey matches this link.','Länken pekar inte på en enskild resa.')}</p>
    <a href={demoURL(lang,'review')}>{tr('Open the first example','Öppna första exemplet')}</a>
  </div>
  const group=decisions.filter(c=>c.group===r.group)
  const index=group.indexOf(r)
  return <>
    <div className="show-filter">
      {(['airport','karlshamn','ronneby'] as const).map(key=>{
        const entries=decisions.filter(c=>c.group===key)
        return <a key={key} href={demoURL(lang,'review',entries[0].id)}
          aria-current={key===r.group?'true':undefined}>
          {key==='airport'?tr('Airport','Flygplats'):key==='karlshamn'?tr('Split trips','Delade turer'):tr('Other Ronneby','Övriga Ronneby')} · {entries.length}
        </a>
      })}
    </div>
    <div className="show-chooser">
      <label><MapPin size={16} aria-hidden/>{tr('Line 1','Linje 1')}
        <select aria-label={tr('Reviewed departure','Granskad avgång')} value={id}
          onChange={event=>location.assign(demoURL(lang,'review',event.target.value))}>
          {group.map(row=><option key={row.id} value={row.id}>{row.id} · {row.oldTime} · {row.from}</option>)}
        </select>
      </label>
      <div>
        {index>0&&<a href={demoURL(lang,'review',group[index-1].id)} aria-label={tr('Previous case','Föregående fall')}><ChevronLeft size={18}/></a>}
        <span>{index+1} / {group.length}</span>
        {index<group.length-1&&<a href={demoURL(lang,'review',group[index+1].id)} aria-label={tr('Next case','Nästa fall')}><ChevronRight size={18}/></a>}
      </div>
    </div>
    <DatedEvidence entry={r} lang={lang}/>
  </>
}
