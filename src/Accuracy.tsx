import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowRight, ArrowUpRight, CalendarDays, ChartColumn, ChevronLeft, ChevronRight, Info, Link2, Search } from 'lucide-react'
import type { Language } from './schedule.ts'
import { accuracyText } from './accuracyText.ts'
import { selectedStudy, type Study } from './accuracyStudy.ts'
import { boardingExplanation } from './boardingText.ts'
import { clock } from './reviews.ts'
import { SplitEvidence, disagrees, type SplitReview } from './SplitEvidence.tsx'
import { OtherEvidence, type OtherReview } from './OtherEvidence.tsx'
import { StudyReview } from './StudyDesk.tsx'
import { needsReview } from './studyReview.ts'
import { BoardingEvidence, type BoardingProof } from './BoardingEvidence.tsx'
import { OperatorReview, OperatorSummary } from './OperatorReview.tsx'
import { StudyTargets } from './StudyTargets.tsx'
import './accuracy.css'

const MinuteEvidence=lazy(()=>import('./MinuteEvidence.tsx')
  .then(m=>({default:m.MinuteEvidence}))
  .catch(()=>({default:({lang}:{lang:Language})=><p role="alert">{accuracyText(lang).problem}</p>})))
const ConflictEvidence=lazy(()=>import('./ConflictEvidence.tsx')
  .catch(()=>({default:({lang}:{lang:Language})=><p role="alert">{accuracyText(lang).problem}</p>})))

// Load only the requested, prebuild-verified study. No data chunk on the rider page.
const search = new URLSearchParams(location.search)
const departures=search.get('method')!=='original' && (search.get('study')==='departures' ||
  (!search.has('study') && /^D\d{4}$/.test(search.get('case')??'')))
const DepartureStudy=lazy(()=>import('./DepartureStudy.tsx').catch(()=>({default:({lang}:{lang:Language})=>
  <p className="wrap acc-main" role="alert">{accuracyText(lang).problem}</p>})))
const scale=search.get('method')!=='original' && (search.get('study')==='scale' ||
  (!search.has('study') && /^S\d{4}$/.test(search.get('case')??'')))
const ScaleStudy=lazy(()=>import('./ScaleStudy.tsx').catch(()=>({default:({lang}:{lang:Language})=>
  <p className="wrap acc-main" role="alert">{accuracyText(lang).problem}</p>})))
const unseen=search.get('method')!=='original' && (search.get('study')==='unseen' ||
  (!search.has('study') && /^U\d{3}$/.test(search.get('case')??'')))
const UnseenStudy=lazy(()=>import('./UnseenStudy.tsx').catch(()=>({default:({lang}:{lang:Language})=>
  <p className="wrap acc-main" role="alert">{accuracyText(lang).problem}</p>})))
const forward=search.get('method')!=='original' && (search.get('study')==='forward' ||
  (!search.has('study') && /^Y\d{3}$/.test(search.get('case')??'')))
const ForwardStudy=lazy(()=>import('./ForwardStudy.tsx').catch(()=>({default:({lang}:{lang:Language})=>
  <p className="wrap acc-main" role="alert">{accuracyText(lang).problem}</p>})))
const holiday26=search.get('method')!=='original' && (search.get('study')==='holiday26' ||
  (!search.has('study') && /^X\d{3}$/.test(search.get('case')??'')))
const HolidayStudy=lazy(()=>import('./HolidayStudy.tsx').catch(()=>({default:({lang}:{lang:Language})=>
  <p className="wrap acc-main" role="alert">{accuracyText(lang).problem}</p>})))
const study = selectedStudy(search)
const legacy = study==='original'
const latest = study==='latest'
const ronneby = study==='ronneby'
const sunday = study==='sunday'
const west = study==='west'
const north = study==='north'
const fresh = study==='fresh'
const independent=study==='independent'
const holdout26=study==='holdout26'
const pooled=independent || holdout26
const hasControlLink = sunday || west || north || fresh || pooled
const hasRounds = north || west || fresh || pooled
const retest = hasRounds && search.get('run')==='retest'
const reviewing = hasRounds && search.get('review')==='1'
type Original = typeof import('../validation/accuracy/observed.json')
type Score = Original['transition']['scores']['all']
const groups = {
  boarding:['transition','control','holdout','verification'],
  original:['transition','control'],
  latest:['firstTown','stations','regional'],
  ronneby:['changeFirst','changeRetest','stableFirst','stableRetest','saturday','saturdayRetest'],
  sunday:['sundayChange','sundayControl'],
  west:['westChange','westControl'],
  north:['northChange','northControl'],
  fresh:['freshChange','freshControl'],
  independent:['independentChange','independentWeekend','independentHoliday','independentControl'],
  holdout26:['holdoutWeekday','holdoutEve','holdoutJanuary','holdoutControl'],
} as const
type Phase = typeof groups[Study][number]
const comparisons:Partial<Record<Phase,{study:Study,prefix:string,retest:boolean}>> = {
  firstTown:{study:'latest',prefix:'S',retest:true}, stations:{study:'latest',prefix:'K',retest:false},
  verification:{study:'latest',prefix:'R',retest:true}, regional:{study:'boarding',prefix:'V',retest:false},
  changeFirst:{study:'ronneby',prefix:'B',retest:true}, changeRetest:{study:'ronneby',prefix:'A',retest:false},
  stableFirst:{study:'ronneby',prefix:'E',retest:true}, stableRetest:{study:'ronneby',prefix:'D',retest:false},
  saturday:{study:'ronneby',prefix:'G',retest:true}, saturdayRetest:{study:'ronneby',prefix:'F',retest:false},
}
export type Entry = BoardingProof & {
  id:string, route:string, from:string, to:string, before:string, threshold:string, retained:boolean|null,
  firstAfter:string|null, first:(string|null)[], pages:number[], outcome:string, reason:string,
  anchors:number, sameMinute:number, oldId:string|null, newId:string|null,
  paired?:string|null, kind?:string|null, engineReason?:string|null, original?:string,
  originalOutcome?:string, sameSaturdayRequest?:boolean,
  sample?:string, earlier?:string|null, later?:string|null, mapping?:string|null,
  originId?:string|null, destinationId?:string|null,
  split?:{stop:string, at:string, incoming:string, outgoing:string}|null
  directions?:{towards:string, alreadyPassed:string}
  review?:{printed?:string,station?:string,code?:string,nearby?:{trip:string,at:string}[]}
  opposite?:{towards:string, alreadyPassed:string, reachesAt:number, passedAt:number}
}
type Sources = Record<string,{url:string}[]>
type Results = {cases:Entry[], scores:Record<string,Score>}
export type Group = Results & {dates:string[], snapshots:string[], recheck?:Results, originalScores?:Record<string,Score>, sources?:Sources, overlap?:number, journeys?:number}
type Conflict = typeof import('../validation/west/result.json')['conflict']
type CalendarCheck = typeof import('../validation/ronneby/result.json')['calendar']
type Report = Partial<Record<Phase,Group>> & {sources?:Sources,format?:string, review?:SplitReview,other?:OtherReview,calendar?:CalendarCheck,
  summary?:{replayed:number,journeys:number,firstDecided?:number},notices?:Record<string,{url:string}>,
  conflict?:Conflict, connections?:{cases:NonNullable<SplitReview['connections']>}}
async function loadReport():Promise<Report> {
  if (holdout26) return retest ? (await import('../validation/holdout26/retest.json')).default
    : (await import('../validation/holdout26/result.json')).default
  if (independent) return retest ? (await import('../validation/independent/retest.json')).default
    : (await import('../validation/independent/result.json')).default
  if (fresh) return retest ? (await import('../validation/fresh/retest.json')).default
    : (await import('../validation/fresh/result.json')).default
  if (north) return retest ? (await import('../validation/north/retest.json')).default
    : (await import('../validation/north/result.json')).default
  if (west) return (await import('../validation/west/result.json')).default
  if (sunday) return (await import('../validation/sunday/result.json')).default
  if (ronneby) {
    const [original,retest] = await Promise.all([import('../validation/ronneby/result.json'),
      import('../validation/ronneby/direction.json')])
    return {...original.default,saturdayRetest:retest.default}
  }
  if (latest) {
    const [frozen,retest,review,other,connections] = await Promise.all([import('../validation/extension/result.json'),
      import('../validation/extension/reconciled.json'),import('../validation/continuity/review.json'),
      import('../validation/continuity/other.json'),import('../validation/continuity/connections.json')])
    return {format:'boarding-followup/2',firstTown:frozen.default.karlshamn,stations:retest.default,
      regional:frozen.default.regional,review:review.default as SplitReview,other:other.default,
      connections:connections.default as Report['connections']}
  }
  return legacy ? (await import('../validation/accuracy/observed.json')).default
    : (await import('../validation/boarding/result.json')).default
}
type Words = ReturnType<typeof accuracyText>
const plan = 'https://github.com/SaiManas2106/did-my-bus-move/blob/606437e674d25ad254f9614925229f96aef2a533/validation/accuracy/PROTOCOL.md'
const guide = 'https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/'+(latest?'extension':study)
const schoolCalendar = 'https://www.ronneby.se/forskola--skola/grundskola-och-anpassad-grundskola/lasarstider--ledighet/lasarstider-grundskola.html'
const address = (lang:Language,method:Study)=>'/?view=accuracy&lang='+lang+
  (method==='original'?'&method=original':method==='boarding'?'':'&study='+method)
const roundUrl = (lang:Language,run:boolean,phase:Phase,caseId?:string)=>address(lang,study)+
  (run?'&run=retest':'')+(caseId?'&case='+caseId:phaseParam(phase)?'&phase='+phaseParam(phase):'')
const reviewUrl = (lang:Language,id?:string)=>address(lang,study)+(retest?'&run=retest':'')+'&review=1'+(id?'&case='+id:'')
const shortDate = (d:string,lang:Language,withYear=false) => new Intl.DateTimeFormat(lang === 'en' ? 'en-GB' : 'sv-SE',
  {day:'numeric', month:'short', year:withYear?'numeric':undefined, timeZone:'UTC'}).format(new Date(d))

function save(report: object, filename?:string) {
  const blob = new Blob([JSON.stringify(report, null, 2) + '\n'], {type:'application/json'})
  const link = document.createElement('a')
  link.download = filename ?? (ronneby ? 'ronneby.json' : latest ? 'blekinge-followup.json' : legacy ? 'karlskrona-historical-accuracy.json' : 'karlskrona-boarding-check.json')
  link.href = URL.createObjectURL(blob)
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 5000)
}

function Breakdown({t, score:s, changed}: {t:Words, score:Score, changed:boolean}) {
  const total = changed ? s.changed : s.retained
  const values = changed ? [s.hit, s.miss, s.heldChanged, s.missingChanged]
    : [s.correctQuiet, s.falseWarning, s.heldRetained, s.missingRetained]
  const labels = [changed ? t.outcomes.hit : t.outcomes.correctQuiet, changed ? t.outcomes.miss : t.falseWarnings,
    t.outcomes.held, t.outcomes.missing]
  return <section className="acc-breakdown">
    <h3>{changed ? t.changed : t.retained} <span>· {total}</span></h3>
    {total === 0 ? <p>{t.noSample}</p> : <>
      <svg aria-hidden viewBox={'0 0 '+total+' 1'} preserveAspectRatio="none">
        {values.map((n,i) => <rect key={i} x={values.slice(0,i).reduce((a,b)=>a+b,0)}
          width={n} height={1} className={'acc-color-'+i} />)}
      </svg>
      <dl>{values.map((n,i) => <div key={i}><dt><i className={'acc-color-'+i}/>{labels[i]}</dt><dd>{n}</dd></div>)}</dl>
    </>}
  </section>
}

function DirectionScores({t,prior,current}:{t:Words,prior:Score,current:Score}) {
  const changed=current.changed>0
  const ratio=(s:Score)=>changed ? s.hit+' / '+s.changed : s.correctQuiet+' / '+s.retained
  return <section className="acc-breakdown acc-direction">
    <h3>{t.directionRules}</h3>
    <p>{changed?t.detectedChanges:t.quietControls}</p>
    <dl>
      <div><dt>{t.earlierRules}</dt><dd>{ratio(prior)}</dd></div>
      <div><dt>{t.currentRules}</dt><dd>{ratio(current)}</dd></div>
    </dl>
  </section>
}

function ClockConflict({evidence,lang}:{evidence:Conflict,lang:Language}) {
  const en=lang==='en'
  const stops=['Karlshamn','Pukaviks rondell','Ysane kyrka','Sölvesborg']
  return <section className="west-conflict">
    <h4>{en?'One printed journey, three archive checks':'En tryckt tur, tre arkivkontroller'}</h4>
    <p>{en?'For 17 July, all three files list an earlier morning journey. The printed boarding cannot be confirmed.'
      :'Den 17 juli visar alla tre filerna en tidigare morgontur. Den tryckta avgångstiden kan inte bekräftas.'}</p>
    <table>
      <thead><tr><th scope="col">{en?'Stop':'Hållplats'}</th><th scope="col">{en?'Printed':'Tryckt'}</th>
        <th scope="col">{en?'All files':'Alla filer'}</th></tr></thead>
      <tbody>{stops.map((stop,i)=><tr key={stop}><th scope="row">{stop}</th>
        <td>{evidence.printed[i]}</td><td>{evidence.records[0].times[i]}</td></tr>)}</tbody>
    </table>
    <small>{en?'14, 15 and 16 July editions · Trip ':'Filer från 14, 15 och 16 juli · Tur '}{evidence.records[0].trip}</small>
  </section>
}

function Evidence({report, phase, entry:c, lang, t}: {
  report:Report, phase:Phase, entry:Entry, lang:Language, t:Words
}) {
  const data = report[phase]!
  const source = (data.sources??report.sources!)[c.route]
  const otherTest = comparisons[phase]
  const disputed = c.retained === null
  const splitReview=phase==='stations' && !!report.review?.cases[c.id]
  const cityReview=phase==='stations' && !!report.other?.city[c.id]
  const throughReview=splitReview || cityReview || !!c.throughReview
  const kept = c.outcome === 'correctQuiet' || c.outcome === 'miss'
  const options = [c.earlier,c.later].filter(Boolean).join(' · ')
  // A post-test inspection is an explicit choice, never part of the score.
  const manual = c.route==='154' && c.reason==='unknown_stop' && phase==='verification'
  const [a,b] = manual ? [c.from,c.to].map(s=>s==='Horn'?'740010554':s==='Näsvägen'?'740024855':null)
    : [c.originId,c.destinationId]
  const ride = a && b && (manual || c.anchors || c.split || c.throughReview) ? [c.route,a,b,c.before].join('-') : ''
  const extra = c.id === 'T31' ? t.earlier : disputed ? t.disputed :
    c.route === '5' && c.reason === 'no_anchor' ? c.from === 'Dalby' ? t.dalby : t.beyond : ''
  return <article className="acc-evidence" aria-labelledby="acc-journey">
    <div className="acc-tagline"><a href={roundUrl(lang,retest,phase,c.id)}
      aria-label={t.route+' '+c.route+' · '+c.id+' · '+t.permalink} title={t.permalink}>{t.route} {c.route} · {c.id}<Link2 size={15}/></a>
      <span className={'acc-chip '+c.outcome}>{t.outcomes[c.outcome]}</span></div>
    <h3 id="acc-journey">{c.from} <span>→</span> {c.to}</h3>
    <div className={throughReview?'acc-clocks split-clocks':'acc-clocks'}>
      <div>{t.old}<strong>{c.before}</strong></div><ArrowRight size={19} aria-hidden/>
      {legacy ? <div>{t.paired}<strong>{c.paired ?? '—'}</strong></div>
        : throughReview ? <div>{lang==='en'?'Through ride':'Direktresa'}<strong>{lang==='en'?'Unconfirmed':'Obekräftad'}</strong></div>
        : c.distant ? <div>{lang==='en'?'Within two hours':'Inom två timmar'}<strong>{lang==='en'?'None':'Ingen'}</strong></div>
        : <div>{kept?t.listed:t.options}<strong>{kept ? c.before : options || '—'}</strong></div>}
      <div>{t.printed}<strong>{disputed ? t.outcomes.disputed : c.retained ? t.retained : t.changed}</strong></div>
    </div>
    {!splitReview && <p>{legacy ? t.reasons[c.reason] : boardingExplanation(c.reason,lang)} {extra}</p>}
    <BoardingEvidence data={c} lang={lang}/>
    {holdout26 && retest && <OperatorReview id={c.id} lang={lang}/>}
    {independent && retest && (c.outcome==='held' || c.outcome==='missing') &&
      <Suspense fallback={<p role="status">{t.loading}</p>}>
        <ConflictEvidence key={c.id} entry={c} dates={data.dates} lang={lang} save={save}/>
      </Suspense>}
    {pooled && !retest && ride && needsReview(c) && <p className="acc-note">{lang==='en'
      ?'Rechecking uses the latest rules. The result above stays as it was in the first test.'
      :'En ny kontroll använder de senaste reglerna. Resultatet ovan är detsamma som i första testet.'}</p>}
    {sunday && c.originalOutcome && <p className="acc-note acc-previous">{t.priorDirection} · <b>{t.outcomes[c.originalOutcome]}</b>
      {c.sameSaturdayRequest && <><br/>{t.repeatedRequest}</>}</p>}
    {c.mapping && <p className="acc-note">{t.mapped} · <b>{c.mapping}</b>
      {(north || fresh || pooled) && retest && <><br/>{t.stopIds} · {c.originId} → {c.destinationId}<br/>
        <a className="acc-source" href={guide.replace('/tree/','/blob/')+'/STOPS.md'} target="_blank" rel="noopener noreferrer">
          {lang==='en'?'How we checked the stops':'Så kontrollerade vi hållplatserna'}<ArrowUpRight size={14} aria-hidden/>
        </a></>}
    </p>}
    {(north || fresh) && c.review && <section className="west-conflict north-review">
      <h4>{lang==='en'?'After scoring · Still unresolved':'Efter testet · Fortfarande oklart'}</h4>
      {c.review.station && <>
        <p>{lang==='en'?'Both archives list a possible match. The name alone cannot establish that it is the same stop.'
          :'Båda arkiven visar en möjlig träff. Namnet räcker inte för att bekräfta att det är samma hållplats.'}</p>
        <small>{t.printed} · <b>{c.review.printed}</b><br/>{t.archive} · <b>{c.review.station}</b> · {c.review.code}</small>
      </>}
      {!!c.review.nearby?.length && <>
        <p>{lang==='en'?'The original archive has a different time for this stop pair. The checker requires the exact boarding minute.'
          :'Ursprungsarkivet har en annan tid för hållplatsparet. Kontrollen kräver exakt avgångsminut.'}</p>
        {c.review.nearby.some(v=>v.at<c.threshold) && <p>{lang==='en'
          ? 'The earlier minute falls before the search below, which starts at '+c.threshold+'.'
          : 'Den tidigare tiden ligger före sökningen nedan som börjar kl. '+c.threshold+'.'}</p>}
        {c.review.nearby.map(v=><small key={v.trip}>{t.printed} · <b>{c.before}</b><br/>{t.archive} · <b>{v.at}</b> · {v.trip}</small>)}
      </>}
    </section>}
    {(north || fresh) && retest && !!c.review?.nearby?.length &&
      <Suspense fallback={<p role="status">{t.loading}</p>}><MinuteEvidence id={c.id} lang={lang} save={save}/></Suspense>}
    {west && report.conflict?.affected.includes(c.id) && <ClockConflict evidence={report.conflict} lang={lang}/>}
    {phase==='saturday' && c.directions && <section className="stop-time-note direction-review">
      <strong>{lang==='en'?'Two directions at ':'Två riktningar kl. '}{c.before}</strong>
      <p>{lang==='en'?'The first test held this departure. Rechecking uses the revised rules and detects the change. See the retest for both stop times.'
        :'I första testet fick avgången inget besked. En ny kontroll använder de ändrade reglerna och hittar ändringen. Omtestet visar båda tiderna.'}</p>
      <small>{lang==='en'?'Towards Bergåsa':'Mot Bergåsa'} · {c.directions.towards}<br/>
        {lang==='en'?'From Bergåsa':'Från Bergåsa'} · {c.directions.alreadyPassed}</small>
    </section>}
    {(phase==='saturdayRetest' || sunday) && c.opposite && <section className="stop-time-note direction-review">
      <strong>{lang==='en'?'Two directions at ':'Två riktningar kl. '}{c.before}</strong>
      <p>{lang==='en'?'Only one July trip reaches Bergåsa after Listerby. The other had already passed Bergåsa. Both stops occur once on each trip.'
        :'Bara den ena julituren når Bergåsa efter Listerby. Den andra hade redan passerat Bergåsa. Båda hållplatserna finns en gång per tur.'}</p>
      <small>{lang==='en'?'Reaches Bergåsa':'Når Bergåsa'} {clock(c.opposite.reachesAt)} · {c.opposite.towards}<br/>
        {lang==='en'?'Passed Bergåsa':'Passerade Bergåsa'} {clock(c.opposite.passedAt)} · {c.opposite.alreadyPassed}</small>
    </section>}
    {manual && <p className="acc-note">{t.horn}</p>}
    {c.split && <p className="acc-note"><b>{c.split.stop} · {c.split.at}</b><br/>{t.record} · {c.split.incoming} / {c.split.outgoing}</p>}
    {splitReview && report.review && <SplitEvidence review={report.review} connections={report.connections?.cases} id={c.id} lang={lang}/>}
    {phase==='stations' && report.other && <OtherEvidence review={report.other} connections={report.connections?.cases} id={c.id} lang={lang}/>}
    <table>
      <caption>{t.after} {c.threshold}{throughReview && <small className="split-caption">
        {lang==='en'?'The archive column below counts only trips recorded from start to destination in one record.'
          :'Arkivkolumnen nedan visar bara turer där båda hållplatserna finns i samma turpost.'}
      </small>}
      {west && report.conflict?.affected.includes(c.id) && c.from==='Pukaviks rondell' && c.first[0] &&
        <small className="split-caption">{lang==='en'
          ? `The archived bus leaves Pukavik at ${report.conflict.records[0].times[1]}, before the ${c.threshold} cutoff. The first qualifying departure is ${c.first[0]}.`
          : `Enligt arkivet går bussen från Pukavik kl. ${report.conflict.records[0].times[1]}, före söktiden ${c.threshold}. Den första avgången efter söktiden går kl. ${c.first[0]}.`}</small>}
      </caption>
      <thead><tr><th scope="col">{pooled ? (lang==='en'?'Date':'Datum') : sunday ? t.sunday : phase==='saturday' || phase==='saturdayRetest' ? t.saturdayDay : lang === 'en' ? 'Friday' : 'Fredag'}</th><th scope="col">{t.printed}</th><th scope="col">{t.archive}</th></tr></thead>
      <tbody>{data.dates.map((day,i) => {
        const printed = i ? c.firstAfter : c.before
        const date = pooled ? new Intl.DateTimeFormat(lang==='en'?'en-GB':'sv-SE',
          {weekday:'short',day:'numeric',month:'short',year:phase==='holdoutJanuary'?'numeric':undefined,
            timeZone:'UTC'}).format(new Date(day)) : shortDate(day,lang)
        const url = source[phase === 'control' ? 1 : i].url + '#page=' + c.pages[i]
        return <tr key={day}>
          <th scope="row"><time dateTime={day}>{date}</time></th>
          <td><a href={url} target="_blank" rel="noopener noreferrer"
            aria-label={t.pdf+' · '+date+' · '+(printed ?? t.unlisted)+' · '+t.page+' '+c.pages[i]}>
            {printed ?? t.unlisted} <small>{t.page} {c.pages[i]}</small><ArrowUpRight size={14} aria-hidden/></a></td>
          <td className={printed === c.first[i] ? '' : 'acc-diff'}>{c.first[i] ?? t.none}</td>
        </tr>
      })}</tbody>
    </table>
    <details className="acc-record">
      <summary>{t.detail}</summary>
      <dl>{[[t.editions,data.snapshots.join(' / ')], [t.record,[c.oldId || '—',c.newId || '—'].join(' / ')],
        [t.anchor,c.anchors], [t.count,c.sameMinute], ...(!legacy
          ? [[t.stopIds,[c.originId || '—',c.destinationId || '—'].join(' / ')], ...(c.original?[[t.pairing,t.outcomes[c.original]]]:[])]
          : [['GTFS', [c.kind,c.engineReason].filter(Boolean).join(' · ') || '—']])]
        .map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    </details>
    <div className="acc-links">
      {c.sample && <a className="acc-source" href={'/?view=compare&lang='+lang+'&sample='+c.sample+
        (ride?'&ride='+encodeURIComponent(ride):'')}>{manual?t.manual:ride?t.recheck:t.sourceReport}<ArrowRight size={15}/></a>}
      {otherTest && <a className="acc-source" href={address(lang,otherTest.study)+'&case='+otherTest.prefix+c.id.slice(1)}>
        {otherTest.retest?t.compareLater:t.compareFirst}<ArrowRight size={15}/></a>}
      {hasRounds && !reviewing && needsReview(c) && <a className="acc-source" href={reviewUrl(lang,c.id)}>
        {lang==='en'?'Review this case':'Granska detta fall'}<ArrowRight size={15} aria-hidden/></a>}
      {hasRounds && <a className="acc-source" href={roundUrl(lang,!retest,phase,c.id)}>
        {retest?t.compareFirst:t.compareLater}<ArrowRight size={15} aria-hidden/></a>}
    </div>
  </article>
}

function CalendarNote({check,t,lang}:{check:CalendarCheck,t:Words,lang:Language}) {
  return <aside className="acc-calendar" aria-labelledby="calendar-title">
    <div>
      <h2 id="calendar-title"><CalendarDays size={18} aria-hidden/>{t.calendarTitle}</h2>
      <strong>{t.route} {check.route} · {check.before} · {check.from} → {check.to}</strong>
      <p>{t.calendarNote}</p>
      <a href={schoolCalendar} target="_blank" rel="noopener noreferrer">{t.calendarLink}<ArrowUpRight size={14} aria-hidden/></a>
    </div>
    <div>
      <strong>{t.directRecords}</strong>
      <dl>
        {check.dates.map((day,i)=><div key={day}>
          <dt><time dateTime={day}>{shortDate(day,lang)}</time></dt><dd>{i===0?check.anchors:check.sameMinute}</dd>
        </div>)}
      </dl>
    </div>
  </aside>
}

function phaseParam(phase:Phase) {
  if(phase.endsWith('Control')) return 'control'
  if(phase==='holdoutWeekday') return 'weekday'
  if(phase==='holdoutEve') return 'eve'
  if(phase==='holdoutJanuary') return 'january'
  if(phase==='independentWeekend') return 'weekend'
  if(phase==='independentHoliday') return 'holiday'
  return ''
}

function Board({report,lang,t}: {report:Report, lang:Language, t:Words}) {
  const [direct] = useState(()=>new URLSearchParams(location.search).get('case') || '')
  const phases:readonly Phase[] = groups[study]
  const [phase,setPhase] = useState<Phase>(()=>phases.find(p=>report[p]?.cases.some(c=>c.id===direct)) ??
    (hasControlLink && phases.find(p=>phaseParam(p)===search.get('phase')) || phases[0]))
  const [line,setLine] = useState('all')
  const [outcome,setOutcome] = useState('')
  const [query,setQuery] = useState('')
  const [requested,setRequested] = useState(direct)
  const [selected,setSelected] = useState('')
  const evidence = useRef<HTMLDivElement>(null)
  const group = report[phase]!
  const data = retest && group.recheck ? {...group,...group.recheck} : group
  const scores:Record<string,Score> = data.scores
  const score = scores[line]
  const hints = {
    firstTown:t.firstTownHint, stations:t.stationsHint, regional:t.regionalHint,
    control:t.controlHint, holdout:t.retestHint, verification:t.verificationHint,
    changeFirst:t.changeFirstHint, changeRetest:t.changeRetestHint,
    stableFirst:t.stableFirstHint, stableRetest:t.stableRetestHint,
    saturday:t.saturdayHint, saturdayRetest:t.saturdayRetestHint,
    sundayChange:t.sundayChangeHint, sundayControl:t.sundayControlHint,
    northChange:retest?t.northHint:t.northChangeHint, northControl:retest?t.northHint:t.northControlHint,
    freshChange:retest?t.tvingHint:t.freshChangeHint, freshControl:t.freshControlHint,
    independentChange:t.independentChangeHint, independentWeekend:t.independentWeekendHint,
    independentHoliday:t.independentHolidayHint, independentControl:t.independentControlHint,
    holdoutWeekday:t.holdoutWeekdayHint, holdoutEve:t.holdoutEveHint,
    holdoutJanuary:t.holdoutJanuaryHint, holdoutControl:t.holdoutControlHint,
    westChange:t.westChangeHint, westControl:t.westControlHint,
  }
  function period(id:Phase) {
    if (pooled) return report[id]!.dates.map(d=>shortDate(d,lang,id==='holdoutJanuary')).join(' – ')
    if (id==='northChange'||id==='northControl'||id==='freshChange'||id==='freshControl') return t.northDates[id.endsWith('Change')?0:1]
    if (id==='westChange'||id==='westControl') return t.westDates[id==='westChange'?0:1]
    if (id==='sundayChange'||id==='sundayControl') return t.sundayDates[id==='sundayChange'?0:1]
    if (id==='saturday'||id==='saturdayRetest') return t.saturdayDates
    if (id==='changeFirst'||id==='changeRetest') return t.ronnebyChange
    if (id==='stableFirst'||id==='stableRetest') return t.ronnebyStable
    if (id==='firstTown'||id==='stations') return t.winter
    return t.dates[id==='control'?1:0]
  }
  const notice=report.notices?.[holdout26?phaseParam(phase):phase==='independentChange'?'weekday':
    phase==='independentHoliday'?'holiday':phase==='independentWeekend'?'weekend':'']
  const prior = data.originalScores?.[line]
  const scoped = data.cases.filter(c => line === 'all' || c.route === line)
  const directionExample = sunday && scoped.find(c=>c.opposite)
  const {review,other,connections,conflict,saturdayRetest,...studies}=report
  const weekend=phase==='saturday' || phase==='saturdayRetest'
  const splits=phase==='stations' && review ? scoped.filter(c=>review.cases[c.id]) : []
  const differences=splits.filter(c=>review!.cases[c.id].entries.some(disagrees))
  const missing=splits.filter(c=>review!.cases[c.id].stopTime.status==='absent')
  const filtered=outcome==='split'?splits:outcome==='clocks'?differences:scoped.filter(c=>!outcome || c.outcome===outcome)
  const term = query.trim().normalize('NFC').toLowerCase()
  const matches = filtered.filter(c => (!requested || c.id === requested) &&
    [c.id,c.from,c.to,c.before,c.firstAfter,c.paired,c.mapping,c.originId,c.destinationId,c.review?.station,c.review?.code,c.earlier,c.later,c.split?.stop,c.split?.at,
      other?.city[c.id]?'City Gross':null,other?.city[c.id]?.junction]
      .some(v=>v?.toLowerCase().includes(term)))
  const index = Math.max(0, matches.findIndex(c=>c.id === selected))
  const entry = matches[index]
  const pageSize = 5
  const offset = index - index % pageSize
  useEffect(()=>{
    if (direct) evidence.current?.scrollIntoView({block:'start'})
  },[direct])
  function clearRequest(nextPhase=phase) {
    if (!requested && (!hasControlLink || nextPhase===phase)) return
    const url = new URL(location.href)
    url.searchParams.delete('case')
    if (latest || ronneby || hasControlLink) url.searchParams.set('study',study)
    if (hasControlLink) {
      if (phaseParam(nextPhase)) url.searchParams.set('phase',phaseParam(nextPhase))
      else url.searchParams.delete('phase')
    }
    history.replaceState(null,'',url)
    setRequested('')
  }
  function reset(nextLine='all',nextPhase=phase) {
    clearRequest(nextPhase)
    setPhase(nextPhase)
    setLine(nextLine)
    setQuery('')
    setOutcome('')
    setSelected('')
  }
  function showGaps() {
    reset('5')
    setOutcome(legacy?'missing':'held')
    evidence.current?.focus()
    evidence.current?.scrollIntoView({block:'start'})
  }
  const rounds=hasRounds && <div className="west-rounds">
      <nav aria-label={lang==='en'?'Test round':'Testomgång'}>
        {[false,true].map(round=><a key={Number(round)} aria-current={round===retest?'page':undefined}
            href={roundUrl(lang,round,phase,requested)}>
          {round?(holdout26?t.holdoutRetest:independent?t.independentRetest:west?t.westRetest:t.northRetest):t.westFirst}
        </a>)}
      </nav>
      <p>{pooled?(retest?(holdout26?t.holdoutRevised:t.independentRevised):t.independentLocked):retest?(north?t.northRevised:fresh?t.freshRevised:t.westRevised):t.westLocked}</p>
    </div>
  return <div className="wrap acc-main">
    {pooled && rounds}
    {pooled && report.summary && <StudyTargets {...report.summary} study={study} retest={retest} groups={phases.map(p=>report[p]!)} lang={lang}/>}
    <div className="acc-picker">
      <div className={'acc-switch'+(phases.length===2?'':latest?' acc-three':ronneby?' acc-six':' acc-four')} role="group" aria-label={t.sample}>
        {phases.map(id=>
          <button key={id} aria-pressed={phase===id} onClick={()=>reset('all',id)}>
            {t[id]}<small>{period(id)}</small>
          </button>)}
      </div>
      <div className="acc-routes" role="group" aria-label={t.route}>
        {['all',...Object.keys(scores).filter(r=>r!=='all')].map(r=><button key={r} aria-pressed={line===r}
          onClick={()=>reset(r)} aria-label={r==='all'?t.all:t.route+' '+r}>{r==='all'?t.all:r}</button>)}
      </div>
    </div>
    {!pooled && rounds}
    <section className="acc-panel" aria-label={t[phase]}>
      <div className="acc-scores">
        <div className="acc-total"><h2>{t.coverage}</h2><strong>{score.decided} <span>/ {score.labelled}</span></strong>
          <p>{score.changed ? t.found(score.hit,score.changed,score.heldChanged+score.missingChanged)
            : t.quiet(score.correctQuiet,score.retained)}</p>
          {!sunday && prior && score.changed>0 && <small>{t.prior(prior.hit,score.changed)}</small>}
          {score.disputed > 0 && <small>{t.excluded} · {score.disputed}</small>}
        </div>
        {sunday && prior && (!score.changed || !score.retained) ? <>
          <Breakdown t={t} score={score} changed={score.changed>0}/>
          <DirectionScores t={t} prior={prior} current={score}/>
        </> : <>
          <Breakdown t={t} score={score} changed/>
          <Breakdown t={t} score={score} changed={false}/>
        </>}
      </div>
      {phase !== 'transition' ? <div className="acc-callout"><Info size={17} aria-hidden/>
        <span>{hints[phase]} {sunday && data.journeys!==undefined && t.journeyCount(data.cases.length,data.journeys)}{' '}
          {sunday && data.overlap!==undefined && t.overlap(data.overlap,data.cases.length)}
          {notice && <a className="acc-direction-link" href={notice.url} target="_blank" rel="noopener noreferrer">
            {lang==='en'?'Operator announcement':'Trafikföretagets besked'}<ArrowUpRight size={14} aria-hidden/></a>}
          {fresh && phase==='freshChange' &&
            <a className="acc-direction-link" href={roundUrl(lang,retest,phase,'P19')}>
              {lang==='en'?'Compare 17:38 and 17:37':'Jämför 17:38 och 17:37'} · P19 <ArrowRight size={15}/></a>}
          {north && phase==='northChange' && line!=='120' &&
            <a className="acc-direction-link" href={roundUrl(lang,retest,phase,'N13')}>
              {lang==='en'?'Compare 08:25 and 08:26':'Jämför 08:25 och 08:26'} · N13 <ArrowRight size={15}/></a>}
          {west && phase==='westChange' && line!=='370' && conflict &&
            <a className="acc-direction-link" href={roundUrl(lang,retest,phase,'W25')}>
              {lang==='en'?'Compare the 06:42':'Jämför 06:42'} · W25<ArrowRight size={14} aria-hidden/></a>}
          {directionExample && <a className="acc-direction-link" href={address(lang,'sunday')+'&case='+directionExample.id}>
            {t.inspectDirections} · {directionExample.id}<ArrowRight size={14} aria-hidden/></a>}
        </span></div>
        : (line === 'all' || line === '5') && <div className="acc-callout acc-gap"><Info size={17} aria-hidden/>
          <span>{legacy?t.routeGap:t.heldGap}</span><button onClick={showGaps}>{t.seeGaps}<ArrowRight size={15}/></button></div>}
    </section>
    <div className="acc-explain">
      <details><summary>{t.method}</summary>
        <p>{holdout26?(retest?t.methodHoldoutRetest:t.methodHoldout):independent?(retest?t.methodRevised:t.methodIndependent):fresh?t.methodFresh:north?t.methodNorth:west?t.methodWest:sunday?t.methodSunday:weekend?t.methodSaturday:ronneby?t.methodRonneby:t.methodDetails}</p>
        {sunday && <p>{t.sundaySelection}</p>}
        {latest && <p>{t.methodNew}</p>}
        {!legacy && !(pooled && retest) && <p>{t.approach}</p>}
        <p><strong>{score.firstMatches} / {score.firstTotal}</strong> {t.firstMatches}</p>
        <p>{t.caveat}</p>
        <a href={legacy?plan:pooled && retest?guide.replace('/tree/','/blob/')+'/RETEST.md':guide} target="_blank" rel="noopener noreferrer">{legacy?t.plan:t.methodGuide}<ArrowUpRight size={15}/></a>
      </details>
      {hasRounds && <a className="acc-source study-work" href={reviewUrl(lang)}>{lang==='en'?'Review discrepancies':'Granska avvikelser'}<ArrowRight size={16} aria-hidden/></a>}
      {hasControlLink ? <button onClick={()=>save(report,study+(!west && retest?'-retest':'')+'.json')}><ArrowDownToLine size={16}/>{pooled?(retest?(holdout26?t.saveHoldoutRetest:t.saveRevised):t.saveIndependent):fresh||north?t.saveNorth:west?t.saveWest:t.saveSunday} · JSON</button>
        : phase==='saturdayRetest' && saturdayRetest
        ? <button onClick={()=>save(saturdayRetest,'ronneby-direction.json')}><ArrowDownToLine size={16}/>{t.saveRetest} · JSON</button>
        : <button onClick={()=>save(studies)}><ArrowDownToLine size={16}/>{ronneby?t.saveRonneby:latest?t.saveNew:legacy?t.save:t.saveAll} · JSON</button>}
    </div>
    {ronneby && !weekend && report.calendar && (line==='all' || line===report.calendar.route) &&
      <CalendarNote check={report.calendar} t={t} lang={lang}/>}
    {!!splits.length && review && <section className="split-filter" aria-label={t.splitFilter}>
      <p>{t.stopSummary(splits.length,missing.length,differences.length)}</p>
      <button onClick={()=>{reset(line); setOutcome('split'); evidence.current?.focus()}}>
        {t.splitFilter}<ArrowRight size={15} aria-hidden/>
      </button>
      <button onClick={()=>save(review,'blekinge-split-journeys.json')}>
        <ArrowDownToLine size={15} aria-hidden/>{t.exportSplits} · JSON
      </button>
      {connections && <button onClick={()=>save(connections,'ordinary-connections.json')}>
        <ArrowDownToLine size={15} aria-hidden/>{lang==='en'?'Ordinary transfers':'Vanliga byten'} · JSON
      </button>}
    </section>}
    <div className="acc-inspect" ref={evidence} tabIndex={-1}>
      <div className="acc-tools">
        <h2>{t.inspect} <small role="status">{matches.length} / {scoped.length}</small></h2>
        <select aria-label={t.result} value={outcome} onChange={e=>{clearRequest();setOutcome(e.target.value);setSelected('')}}>
          <option value="">{t.any}</option>
          {!!splits.length && <option value="split">{t.splitFilter} ({splits.length})</option>}
          {!!differences.length && <option value="clocks">{t.clockDifferences} ({differences.length})</option>}
          {Object.keys(t.outcomes).map(k=><option key={k} value={k}>
            {t.outcomes[k]} ({scoped.filter(c=>c.outcome===k).length})
          </option>)}
        </select>
        <label><Search size={16} aria-hidden/><input aria-label={t.query} type="search" value={requested || query} maxLength={100}
          placeholder={t.query} onChange={e=>{clearRequest();setQuery(e.target.value);setSelected('')}}/></label>
      </div>
      {entry ? <div className="acc-grid">
        <div className="acc-list">
          {matches.slice(offset,offset+pageSize).map(c=><button key={c.id} aria-pressed={entry.id===c.id} onClick={()=>setSelected(c.id)}>
            <b>{c.route}</b><span>{c.from}<small>{c.before} · {c.id}</small></span>
            <span className={'acc-chip '+c.outcome}>{t.outcomes[c.outcome]}</span>
          </button>)}
          <div className="acc-step">
            <button disabled={!index} aria-label={t.previous} onClick={()=>setSelected(matches[index-1].id)}><ChevronLeft size={18}/></button>
            <span aria-live="polite">{index+1} / {matches.length}<span className="sr"> · {entry.id} · {entry.from} · {t.outcomes[entry.outcome]}</span></span>
            <button disabled={index+1>=matches.length} aria-label={t.next} onClick={()=>setSelected(matches[index+1].id)}><ChevronRight size={18}/></button>
          </div>
        </div>
        <Evidence key={entry.id} report={report} phase={phase} entry={entry} lang={lang} t={t}/>
      </div> : <div className="acc-empty"><p>{t.empty}</p><button onClick={()=>reset(line)}>{t.clear}</button></div>}
    </div>
  </div>
}

export function Accuracy({lang}:{lang:Language}) {
  const t = accuracyText(lang)
  const [report,setReport] = useState<Report|null>(null)
  const [failed,setFailed] = useState(false)
  useEffect(()=>{
    let active = true
    if (departures||scale||holiday26||forward||unseen) return
    loadReport().then(data=>{if(active)setReport(data)}).catch(()=>{if(active)setFailed(true)})
    return ()=>{active=false}
  },[])
  return <main className="accuracy" id="departures" tabIndex={-1}>
    <div className="review-head"><div className="wrap">
      <div className="region"><ChartColumn size={17} aria-hidden/> {ronneby || sunday?'Ronneby':latest || west || north || fresh || pooled || forward || unseen || scale || departures || holiday26?'Blekinge':'Karlskrona'} · {holdout26||forward||unseen||scale||departures?'2026–2027':'2026'}</div>
      <h1>{pooled || forward || unseen || scale || departures || holiday26?t.independentTitle:t.title}</h1><p>{departures?(lang==='en'?'Find the warning that failed the test and see how the checker handles it now.':
        'Se vilken varning som blev fel i testet och hur kontrollen hanterar den nu.'):scale?(lang==='en'?'See where the timetable check works, where it stays silent and what a second review adds.':
        'Se när tidtabellskontrollen ger svar, när den avstår och vad en ny granskning tillför.'):unseen?(lang==='en'?'Compare the first answers with the published timetables, then check the separate control journeys.':'Jämför de första svaren med tidtabellerna och granska sedan de separata kontrollresorna.'):forward?(lang==='en'?'Four lines, new stop pairs and a separate retest. Compare the same departure before and after the name check.':
        'Fyra linjer, nya hållplatspar och ett separat omtest. Jämför samma avgång före och efter namnkontrollen.'):holiday26?(lang==='en'
        ?'Would you get a warning if your usual bus still leaves at the same time over Christmas? We checked the timetables for 25 and 26 December.'
        :'Skulle du få en varning om din vanliga buss fortfarande går samma tid i jul? Vi jämförde tidtabellerna för den 25 och 26 december.'):holdout26?(retest?t.independentRetestIntro:t.holdoutIntro):independent?(retest?t.independentRetestIntro:t.independentIntro):t.intro}</p>
      <nav className="acc-method" aria-label={t.methods}>
        <a aria-current={!departures && !scale && !holiday26 && !forward && !unseen && study==='boarding'?'page':undefined} href={address(lang,'boarding')}>{t.boarding}</a>
        <a aria-current={departures?'page':undefined} href={'/?view=accuracy&lang='+lang+'&study=departures'}>{lang==='en'?'New Year test':'Nyårstest'}</a>
        <a aria-current={scale?'page':undefined} href={'/?view=accuracy&lang='+lang+'&study=scale'}>{lang==='en'?'12 timetables':'12 tidtabeller'}</a>
        <a aria-current={unseen?'page':undefined} href={'/?view=accuracy&lang='+lang+'&study=unseen'}>{lang==='en'?'Lines 3 and 6':'Linje 3 och 6'}</a>
        <a aria-current={forward?'page':undefined} href={'/?view=accuracy&lang='+lang+'&study=forward'}>{lang==='en'?'Four-line test':'Test på fyra linjer'}</a>
        <a aria-current={holiday26?'page':undefined} href={'/?view=accuracy&lang='+lang+'&study=holiday26'}>{lang==='en'?'Christmas service':'Jultrafik'}</a>
        <a aria-current={holdout26?'page':undefined} href={address(lang,'holdout26')}>{t.holdout26}</a>
        <a aria-current={independent?'page':undefined} href={address(lang,'independent')}>{t.independent}</a>
        <a aria-current={latest?'page':undefined} href={address(lang,'latest')}>{t.latest}</a>
        <a aria-current={ronneby?'page':undefined} href={address(lang,'ronneby')}>Ronneby</a>
        <a aria-current={sunday?'page':undefined} href={address(lang,'sunday')}>{t.sunday}</a>
        <a aria-current={north?'page':undefined} href={address(lang,'north')}>120 &amp; 172</a>
        <a aria-current={fresh?'page':undefined} href={address(lang,'fresh')}>173, 255 &amp; 256</a>
        <a aria-current={west?'page':undefined} href={address(lang,'west')}>350 &amp; 370</a>
        <a aria-current={legacy?'page':undefined} href={address(lang,'original')}>{t.pairing}</a>
      </nav>
    </div></div>
    {holdout26 && retest && report && <OperatorSummary lang={lang}/>}
    {departures ? <Suspense fallback={<p className="wrap acc-main" role="status">{t.loading}</p>}>
      <DepartureStudy lang={lang} save={save}/>
    </Suspense> : scale ? <Suspense fallback={<p className="wrap acc-main" role="status">{t.loading}</p>}>
      <ScaleStudy lang={lang} save={save}/>
    </Suspense> : unseen ? <Suspense fallback={<p className="wrap acc-main" role="status">{t.loading}</p>}>
      <UnseenStudy lang={lang} save={save}/>
    </Suspense> : forward ? <Suspense fallback={<p className="wrap acc-main" role="status">{t.loading}</p>}>
      <ForwardStudy lang={lang} save={save}/>
    </Suspense> : holiday26 ? <Suspense fallback={<p className="wrap acc-main" role="status">{t.loading}</p>}>
      <HolidayStudy lang={lang} save={save}/>
    </Suspense> : report ? reviewing ? <StudyReview lang={lang} study={study} retest={retest} report={report}
        groups={groups[study].map(phase=>report[phase]!)} url={reviewUrl(lang)} requested={search.get('case')??''}
        back={address(lang,study)+(retest?'&run=retest':'')}
        render={(entry,i)=><Evidence key={entry.id} report={report} phase={groups[study][i]} entry={entry} lang={lang} t={t}/>}/>
      : <Board report={report} lang={lang} t={t}/> :
      <p className="wrap acc-main" role={failed?'alert':'status'}>{failed?t.problem:t.loading}</p>}
  </main>
}
