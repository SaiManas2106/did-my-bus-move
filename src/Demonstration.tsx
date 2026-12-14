import {useEffect,useMemo,useState} from 'react'
import {ArrowRight,ArrowUpRight,BusFront,CalendarCheck2,ChevronLeft,Clock3,Download,FileSearch,ShieldCheck} from 'lucide-react'
import {changes, notice, planner, lastDay, type Language} from './schedule.ts'
import {parseMonitor} from './monitor.ts'
import {labels} from './monitorText.ts'
import {useFile} from './Monitor.tsx'
import {checkedPilotWeek} from './Transition.ts'
import {checkedAssessment} from './TransitionAssessment.ts'
import {useReviewTime} from './TransitionReview.tsx'
import {clockReview} from './TransitionClock.ts'
import {useVerification,VerificationPanel} from './VerificationPanel.tsx'
import {verificationState} from './TransitionVerification.ts'
import {ReviewChooser,demoURL,readDatedReport} from './DatedEvidence.tsx'
import {reproduce} from './holidayStudy.ts'
import study from '../validation/holiday26/result.json'
import regional from '../validation/holiday26/regional.json'
import {regionalById} from './ReviewedJourney.tsx'
import decisions from '../validation/holiday26/decisions.json'
import './demonstration.css'

type Props={lang:Language,local:boolean}
const example=changes.find(c=>c.id==='150-kallinge')!
const copy=(lang:Language)=>(en:string,sv:string)=>lang==='en'?en:sv
const ext={target:'_blank',rel:'noopener noreferrer'}
const source='https://github.com/SaiManas2106/did-my-bus-move/blob/main/'
const order=['story','test','review','pilot']
const initial=new URLSearchParams(location.search)
const step=order.indexOf(initial.get('step')??'story')

function Story({lang}:{lang:Language}){
  const tr=copy(lang)
  const [day,changeDay]=useState(19)
  const valid=example.verifiedDates.some(date=>date==='2026-12-'+day)
  const earlier=example.previous!
  return <div className="show-stage">
    <article className="show-paper">
      <div className="show-line"><b><BusFront size={18} aria-hidden/>150</b> {example.from} → {example.to}</div>
      <h2>{tr('Which morning matters?','Vilken morgon gäller det?')}</h2>
      <div role="group" aria-label={tr('Travel date','Resdag')} className="show-options">
        {[[14,tr('Mon','Mån')],[19,tr('Sat','Lör')],[20,tr('Sun','Sön')]].map(([n,label])=>
          <button key={n} aria-pressed={day===n} onClick={()=>changeDay(Number(n))}>{label} {n} {tr('Dec','dec')}</button>)}
      </div>
      <div aria-live="polite" aria-atomic="true" data-date={day}>
        {valid?<><div className="show-clocks">
          <div>{tr('Previous','Tidigare')}<b>{earlier}</b></div><ArrowRight aria-hidden/>
          <div>{tr('New departure','Ny avgång')}<b>{example.time}</b></div></div>
          <p><Clock3 size={16} aria-hidden/>{tr('Eight minutes earlier','Åtta minuter tidigare')} · {tr('Arrival','Ankomst')} {example.arrival}</p>
          <a className="show-more" href={'/?lang='+lang+'&date=2026-12-'+day+'#150-kallinge'}>
            {tr('See the passenger view','Visa resenärsvyn')}<ArrowRight size={16} aria-hidden/></a></>:
          <p className="show-note">{tr('The timetable changes on Monday. This weekend example cannot tell us when to leave on Monday. No warning.',
            'Tidtabellen ändras på måndagen. Helgexemplet ger ingen avgångstid för måndagen. Ingen varning.')}</p>}
      </div>
    </article>
    <aside className="show-copy">
      <CalendarCheck2 aria-hidden/><h2>{tr('The timetable changes on 14 December.','Tidtabellen ändras den 14 december.')}</h2>
      <p>{tr('Someone who catches this bus on Saturdays first needs the new time on 19 December. Arriving at 06:08 could mean missing it.',
        'Den som tar bussen på lördagar behöver den nya tiden först den 19 december. Den som kommer kl. 06:08 kan missa bussen.')}</p>
      <p>{tr('Try Monday to see how the date prevents a misleading warning.','Välj måndag för att se hur datumet förhindrar en missvisande varning.')}</p>
      <a href={notice} {...ext}>{tr('Operator notice','Trafikmeddelande')}<ArrowUpRight size={15} aria-hidden/></a>
      <a href={planner} {...ext}>{tr('Plan a journey','Sök resa')}<ArrowUpRight size={15} aria-hidden/></a>
    </aside>
  </div>
}

function TryChecker({lang}:{lang:Language}){
  const tr=copy(lang)
  const [attempt,run]=useState({id:'X025',count:0})
  const [last,save]=useState<{attempt:typeof attempt,decision:string}>()
  const group=study.groups.ronneby
  const c=group.cases.find(entry=>entry.id===attempt.id)!
  const decision=attempt===last?.attempt?last.decision:'checking'
  useEffect(()=>{
    const request=new AbortController()
    const timeout=setTimeout(()=>request.abort(),15000)
    let active=true
    async function check(){
      const path='comparisons/holidayronneby.json'
      let answer='failed'
      try{
        const res=await fetch('/'+path,{mode:'same-origin',cache:'no-store',redirect:'error',signal:request.signal})
        const report=await readDatedReport(res,'ronneby')
        const result=reproduce(report,group,c)
        if(!request.signal.aborted)answer=result.decision
      }catch{ /* Keep the answer unknown on a failed or stale replay. */ }
      finally{clearTimeout(timeout)}
      if(active)save({attempt,decision:answer})
    }
    void check()
    return ()=>{active=false;clearTimeout(timeout);request.abort()}
  },[attempt,c,group])
  return <div className="show-stage">
    <article className="show-paper">
      <div className="show-line"><b><BusFront size={18} aria-hidden/>1</b>{c.from} → {c.to}</div>
      <h2>{tr('Which bus do you usually take?','Vilken buss brukar du ta?')}</h2>
      <p>{tr('12 December → 26 December 2026','12 december → 26 december 2026')}</p>
      <div className="show-options" role="group" aria-label={tr('Usual boarding time','Vanlig avgångstid')}>
        {group.cases.filter(row=>['X025','X026'].includes(row.id)).map(row=>
          <button key={row.id} aria-pressed={row.id===c.id} onClick={()=>run({id:row.id,count:attempt.count+1})}>{row.before}</button>)}
      </div>
      <div className="show-note" data-decision={decision} role="status">
        {decision==='warn'?tr('Warning in this replay. The 06:51 is missing. The next printed departure in this comparison is 07:51. No replacement is confirmed.',
          'Varning i testet. Avgången 06:51 saknas. Nästa avgång i tidtabellen är 07:51. Ingen ersättningstur är bekräftad.'):
          decision==='quiet'?tr('No warning. Both schedules include the 07:51 to the selected destination.',
            'Ingen varning. Avgången 07:51 finns till vald destination i båda tidtabellerna.'):
          decision==='checking'?tr('Checking the dated file…','Kontrollerar underlaget…'):
          tr('Could not verify this file. No decision.','Underlaget kunde inte verifieras. Inget besked.')}
      </div>
      {decision==='failed'&&<button onClick={()=>run({...attempt,count:attempt.count+1})}>{tr('Try again','Försök igen')}</button>}
      <a className="show-more" href={'/?view=accuracy&lang='+lang+'&study=holiday26&case='+c.id}>
        {tr('Examine','Granska')} {c.id}<ArrowRight size={16} aria-hidden/></a>
    </article>
    <aside className="show-copy"><ShieldCheck aria-hidden/>
      <h2>{tr('Two departures, one route','Två avgångar, en linje')}</h2>
      <p>{tr('Each choice checks both stops, the line, the operator and the travel dates against the archived file. The result appears only if the file and the original decision match.',
        'Varje val kontrollerar hållplatser, linje, trafikföretag och resdagar mot arkivfilen. Resultatet visas bara om filen och det ursprungliga beskedet stämmer.')}</p>
      <p>{tr('This is a replay. No notification is sent.','Det här är ett test. Ingen avisering skickas.')}</p>
    </aside>
  </div>
}

function TravelChecks({lang,local}:Props){
  const tr=copy(lang)
  const {file,retry}=useFile(local?'/monitor/current.json':null,4*1024*1024,true)
  const data=useMemo(()=>{
    if(!file||file.error)return null
    try{return parseMonitor(file.value,'local')}catch{return null}
  },[file])
  const assessment=useMemo(()=>{
    if(!data)return null
    const week=checkedPilotWeek(data)
    return week&&checkedAssessment(week,data.pilotAssessment)
  },[data])
  const now=useReviewTime(assessment,data?.nextCheck??null)
  if(!local)return <p>{tr('The archive example cannot show real travel-day checks. Start the local monitor to see them.',
    'Arkivexemplet visar inga verkliga kontroller på resdagen. Starta lokal bevakning för att se dem.')}</p>
  if(!file)return <p role="status">{tr('Reading local checks…','Läser lokala kontroller…')}</p>
  if(!data||!assessment)return <div role="alert">
    <p>{tr('The local check history could not be verified.','Kontrollhistoriken kunde inte verifieras.')}</p>
    <button onClick={retry}>{tr('Retry','Försök igen')}</button>
  </div>
  const windows=clockReview(assessment,data.events.at(-1)?.checked??null,now,data.intervalMinutes,data.nextCheck)
  if(!windows)return <p role="alert">{tr('The local clock and recorded checks disagree. Check your device time.',
    'Klockan stämmer inte med de sparade kontrollerna. Kontrollera enhetens tid.')}</p>
  return <TravelCounts {...{lang,windows,data}}/>
}

function TravelCounts({lang,data,windows}:{lang:Language,data:ReturnType<typeof parseMonitor>,windows:NonNullable<ReturnType<typeof clockReview>>}){
  const reading=useVerification(data,true)
  const tr=copy(lang)
  const states=reading&&reading!=='checking'?reading.rows.map((r,i)=>verificationState(r,windows[i].window)):[]
  const last=data.events[0]
  return <div className="show-history">
    <VerificationPanel reading={reading} windows={windows} lang={lang}/>
    {reading===undefined&&<p role="status">{tr('No second reading is available.','Den andra kontrollen saknas.')}</p>}
    {reading&&reading!=='checking'&&reading.baseline&&<p>
      {tr('Stored file edition','Sparad version')} · <b>{reading.baseline.version}</b>
    </p>}
    {states.length>0&&<p data-checks="summary">
      {tr('Missed','Missade')} <b>{states.filter(v=>v==='missed').length}</b> · {tr('Pending','Väntar')} <b>{states.filter(v=>v==='pending').length}</b>
      {' · '}{tr('Other outcomes','Övriga utfall')} <b>{states.filter(v=>!['missed','pending','verified'].includes(v)).length}</b>
    </p>}
    {last&&<p>{tr('Latest check','Senaste kontroll')} · {new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',
      {timeZone:'Europe/Stockholm',dateStyle:'medium',timeStyle:'short'}).format(new Date(last.checked))} · Stockholm<br/>
      <b>{labels[lang].tags[last.status]}</b> · {tr('Checked edition','Kontrollerad version')} {last.version??'—'} · {tr('Advertised','Aviserad')} {last.published??'—'}
      {last.issue&&<><br/>{labels[lang].problems[last.issue]}</>}
      {last.version&&last.published&&last.version<last.published&&<><br/>{tr('The archive is behind the advertised edition.','Arkivet ligger efter den aviserade versionen.')}</>}</p>}
    <a className="show-more" href={'/?view=monitor&mode=local&lang='+lang+'#transition'}>{tr('Review each window','Granska varje kontrollperiod')}<ArrowRight size={16} aria-hidden/></a>
  </div>
}

function downloadReview(isRegional:boolean){
  const link=document.createElement('a')
  link.download=isRegional?'line-561-2026-12-14.json':'dated-journeys-2026-12-14.json'
  link.href=URL.createObjectURL(new Blob([JSON.stringify(isRegional?regional:decisions,null,2)+'\n'],{type:'application/json'}))
  link.click()
  window.setTimeout(()=>URL.revokeObjectURL(link.href),10000)
}

function PilotRequest({lang,local}:Props){
  const tr=copy(lang)
  return <div className="show-stage">
    <article className="show-paper">
      <div className="show-line"><Clock3 size={18} aria-hidden/>14–20 {tr('Dec','dec')} 2026</div>
      <h2>{tr('Did we check in time?','Kontrollerade vi i tid?')}</h2>
      <TravelChecks {...{lang,local}}/>
      <p>{tr('Two readers can agree on a timetable without proving that the bus ran.',
        'Två läsningar kan stämma överens utan att visa om bussen gick.')}</p>
    </article>
    <aside className="show-copy"><FileSearch aria-hidden/>
      <h2>{tr('A proposed review with Blekingetrafiken','Förslag till granskning med Blekingetrafiken')}</h2>
      <ol>
        <li>{tr('Confirm how a changed arrival bay should appear when the boarding minute stays the same.',
          'Bekräfta hur ett nytt ankomstläge ska visas när avgångstiden är oförändrad.')}</li>
        <li>{tr('Identify the official data field for a through journey split across trip records.',
          'Ange vilket fält som visar att en uppdelad resa går utan byte.')}</li>
        <li>{tr('Compare one new timetable release in parallel, with no passenger messages. Count missed changes and incorrect warnings separately.',
          'Jämför ett nytt tidtabellssläpp parallellt utan att meddela resenärer. Redovisa missade ändringar och falsklarm var för sig.')}</li>
      </ol>
      <a href={source+'PROPOSAL.md'} {...ext}>{tr('Pilot proposal','Pilotförslag')}<ArrowUpRight size={15} aria-hidden/></a>
    </aside>
  </div>
}

export default function Demonstration({lang,local,today}:Props&{today:string}){
  const tr=copy(lang)
  const line561=initial.getAll('case').length===1&&regionalById.has(initial.get('case')??'')
  const stages=[tr('A usual bus','Vanlig resa'),tr('Try the check','Testa'),tr('Review the evidence','Granska underlag'),tr('Pilot proposal','Pilotförslag')]
  const titles=[tr('Would you miss your bus?','Skulle du missa bussen?'),
    tr('When should the checker stay quiet?','När ska en varning utebli?'),
    tr('What does the planner show?','Vad visar reseplaneraren?'),
    tr('What would make this reliable?','Vad krävs för ett tillförlitligt besked?')]
  const totals=study.originalScope.scores
  return <main className="showcase" id="departures" tabIndex={-1}>
    <div className="show-heading"><div className="wrap">
      <span>{today>lastDay?tr('Archived demo','Arkiverad demo'):tr('Independent demo','Fristående demo')} · {tr('December 2026','december 2026')} · Sai Manas Masetty</span>
      <h1>{titles[step]??tr('Unknown step','Okänt steg')}</h1>
      <nav aria-label={tr('Demo steps','Demosteg')}>
        {order.map((stepName,i)=><a key={stepName} href={demoURL(lang,stepName)} aria-current={step===i?'step':undefined}>
          <b>{i+1}</b>{stages[i]}</a>)}
      </nav>
    </div></div>
    <div className="wrap show-content">
      {step===0?<Story lang={lang}/>:step===1?<TryChecker lang={lang}/>:step===2?
        <div className="show-stage"><article className="show-paper"><ReviewChooser lang={lang}/></article>
          <aside className="show-copy">
            <FileSearch aria-hidden/>
            {line561?<><h2>{tr('Why two checks stay open','Varför två frågor är öppna')}</h2>
              <p>{tr('The retest answered 147 of 149 questions. It found 143 changed boarding times and four unchanged ones. The planner did not show one short trip to Näsum listed in the archives.',
                'Omtestet gav svar på 147 av 149 frågor. 143 avgångstider ändrades och fyra var oförändrade. Reseplaneraren visade inte en korttur till Näsum som finns i arkiven.')}</p>
              <div className="show-samples">{['X372','X397','X356'].map(id=><a key={id} href={demoURL(lang,'review',id)}>{id} · {id==='X356'?tr('Arrival moves','Ny ankomsttid'):tr('Needs review','Behöver granskas')}</a>)}</div>
            </>:<>
              <h2>{tr('What the dated planner added','Vad reseplaneraren tillförde')}</h2>
              <p>{tr('We checked 70 previously unanswered city journeys. The planner shows 45 unchanged boarding minutes and 25 changes. Seven of the retained minutes conflict with our original reading of the printed grid.',
                'Vi granskade 70 tidigare obesvarade stadsresor. Reseplaneraren visar 45 oförändrade avgångstider och 25 ändringar. Sju av de oförändrade tiderna avviker från vår första läsning av tidtabellen.')}</p>
            </>}
            <p>{tr('This follow-up was done after scoring. It adds no automatic warnings and leaves the original test intact.',
              'Uppföljningen gjordes efter testet. Den ger inga automatiska varningar och påverkar inte första resultatet.')}</p>
            <a href={source+'validation/holiday26/'+(line561?'REGIONAL.md':'REVIEW.md')} {...ext}>{tr('Methods and limits','Metod och begränsningar')}<ArrowUpRight size={15} aria-hidden/></a>
            <button onClick={()=>downloadReview(line561)}><Download size={15} aria-hidden/>{line561?tr('Download all 149','Hämta alla 149'):tr('Download all 70','Hämta alla 70')}</button>
          </aside></div>:step===3?<PilotRequest {...{lang,local}}/>:
        <p role="alert">{tr('Select a step above.','Välj ett steg ovan.')}</p>}
      <section className="show-summary">
        <h2>{tr('Original Christmas test','Ursprungligt jultest')}</h2>
        <dl>{[
          [tr('Answered · all routes','Besvarade · alla linjer'),totals.decided+' / '+totals.labelled],
          [tr('Changes found','Hittade ändringar'),totals.hit+' / '+totals.changed],
          [tr('Unchanged confirmed','Bekräftat oförändrade'),totals.correctQuiet+' / '+totals.retained],
          [tr('False warnings observed','Observerade falsklarm'),String(totals.falseWarning)],
        ].map(([label,n])=><div key={label}><dt>{label}</dt><dd>{n}</dd></div>)}</dl>
        <p>{tr('Below the 95% coverage goal. 70 city and 149 regional questions were unanswered. An unanswered question is never counted as a correct decision.',
          'Under täckningsmålet på 95 %. Svar saknades på 70 stadsfrågor och 149 regionala frågor. En obesvarad fråga räknas aldrig som ett korrekt besked.')}</p>
        <a href={'/?view=accuracy&lang='+lang+'&study=holiday26'}>{tr('Inspect all 430 questions','Granska alla 430 frågor')}<ArrowRight size={16} aria-hidden/></a>
      </section>
      <div className="show-bottom">
        {step>0&&<a href={demoURL(lang,order[step-1])}><ChevronLeft size={17} aria-hidden/>{tr('Back','Tillbaka')}</a>}
        <a className="show-next" href={demoURL(lang,order[step+1]??order[0])}>
          {step<0||step===3?tr('Start demo','Starta demo'):stages[step+1]}<ArrowRight size={17} aria-hidden/>
        </a>
      </div>
    </div>
  </main>
}
