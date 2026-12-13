import { ArrowUpRight, Check, CircleAlert } from 'lucide-react'
import type { Language } from './schedule.ts'
import type { Group } from './Accuracy.tsx'
import { cause, issueText, reviewQueue } from './studyReview.ts'
import { studyTargets } from './studyTargets.ts'
import './studyTargets.css'

export function StudyTargets({study,groups,lang,replayed,journeys,firstDecided,retest}:{
  study:'independent'|'holdout26'
  groups:Group[],lang:Language,replayed:number,journeys:number,firstDecided?:number,retest:boolean
}) {
  const tr=(en:string,sv:string)=>lang==='en'?en:sv
  const holdout=study==='holdout26'
  const documents=holdout ? [
    ['b1c688adbb99c1034878d44a852df525eb47ec6f','PLAN.md',tr('Original test plan','Ursprunglig testplan')],
    ['b30e2deeea8a71a65eec900bd07d1abb92fcc9a4','READINGS.md',tr('Timetable readings','Tidtabellsunderlag')],
    ['a85cf2d803f60c40ded9f4a74cd5f1dd6138d9a6','first.json',tr('Answers before scoring','Svar före utvärderingen')],
  ] : [
    ['e8086ba5a149efb41224f6907e39517ed85d91b0','PLAN.md',tr('Original test plan','Ursprunglig testplan')],
    ['2b3fe5c0933b2a465955892f3953a292ab2a642a','AMENDMENT.md',tr('Weekend date change','Ändrat helgdatum')],
  ]
  const s=studyTargets(groups.map(g=>g.scores.all))
  const retainedDecisions=s.correct-s.detected
  const openChanges=s.changed-s.detected-s.misses
  const openRetained=s.retained-retainedDecisions-s.falseWarnings
  const fmt=new Intl.NumberFormat(lang==='en'?'en-GB':'sv-SE',{style:'percent',maximumFractionDigits:2})
  const rate=(n:number,d:number)=>d ? fmt.format(n/d) : '—'
  const issues=reviewQueue(groups,retest)
  const categories=[...new Set(issues.map(i=>cause(i.entry)))]
  const {labels}=issueText(lang)
  const metrics=[
    {label:tr('Questions','Frågor'),value:s.total,goal:'≥ 200',passed:s.sample&&(!holdout||s.retained>0&&s.changed>0)},
    {label:tr('With a decision','Med besked'),value:rate(s.decided,s.total),goal:'≥ 95%',passed:s.coverage,detail:s.decided+' / '+s.total},
    {label:tr('Correct decisions','Rätt besked'),value:rate(s.correct,s.decided),goal:'≥ 99%',passed:s.accuracy,detail:s.correct+' / '+s.decided},
    {label:tr('False warnings','Falsklarm'),value:s.falseWarnings,goal:'0',passed:s.quiet,
      detail:holdout?tr('of '+s.retained+' retained','av '+s.retained+' oförändrade'):undefined},
    {label:tr('Reproduced','Återskapade'),value:rate(replayed,s.total),goal:'100%',passed:replayed===s.total,detail:replayed+' / '+s.total}
  ]
  return <section className="study-targets" aria-labelledby="sample-title">
    <div><h2 id="sample-title">{holdout&&retest?tr('Retest on the same eight corridors','Omtest på samma åtta sträckor'):
      holdout?tr('First test across eight corridors','Första testet på åtta sträckor'):
      retest?tr('Retest on the same seven lines','Omtest på samma sju linjer'):tr('First test across seven lines','Första testet på sju linjer')}</h2>
      <div className="study-plan">{documents.map(([commit,file,label])=>
        <a key={file} href={'https://github.com/SaiManas2106/did-my-bus-move/blob/'+commit+'/validation/'+study+'/'+file}
          target="_blank" rel="noopener noreferrer">{label}<ArrowUpRight size={14} aria-hidden/></a>)}</div>
    </div>
    <dl>{metrics.map(m=><div key={m.label}>
      <dt>{m.label}</dt><dd>{m.value} {m.detail && <small>{m.detail}</small>}</dd>
      <dd className={m.passed?'met':'below'}>{m.passed?<Check size={14} aria-hidden/>:<CircleAlert size={14} aria-hidden/>}
        {m.passed?tr('Target met','Mål uppnått'):tr('Target missed','Mål ej uppnått')} · {m.goal}</dd>
    </div>)}</dl>
    {retest && firstDecided!==undefined && <p><b>{tr(
      `First test · ${firstDecided} decisions. Retest · ${s.decided-firstDecided} additional decisions.`,
      `Första testet · ${firstDecided} besked. Omtest · ${s.decided-firstDecided} fler besked.`)}</b></p>}
    {holdout && <p><b>{tr(
      `Of ${s.changed} changed times, ${s.detected} were detected and ${openChanges} were unresolved. Of ${s.retained} unchanged times, ${retainedDecisions} were confirmed and ${openRetained} were unresolved.`,
      `Av ${s.changed} ändrade tider upptäcktes ${s.detected} och ${openChanges} saknade besked. Av ${s.retained} oförändrade tider bekräftades ${retainedDecisions} och ${openRetained} saknade besked.`)}</b></p>}
    <p>{holdout?tr(
      `${s.total-s.decided} questions had no decision. The sample covers ${journeys} dated timetable columns. Several questions can refer to one bus.`,
      `${s.total-s.decided} frågor saknade besked. Urvalet omfattar ${journeys} daterade tidtabellskolumner. Flera frågor kan gälla samma buss.`):
      tr(`Detected ${s.detected} of ${s.changed} changes across four comparisons. ${s.total-s.decided} questions had no decision. The sample covers ${journeys} dated timetable columns. Several questions can refer to one bus.`,
      `Upptäckte ${s.detected} av ${s.changed} ändringar i fyra jämförelser. ${s.total-s.decided} frågor saknade besked. Urvalet omfattar ${journeys} daterade tidtabellskolumner. Flera frågor kan gälla samma buss.`)}</p>
    <nav aria-label={tr('Review by reason','Granska efter orsak')}>{categories.map(key=>{
      const group=issues.filter(i=>cause(i.entry)===key)
      return <a key={key} href={'/?view=accuracy&lang='+lang+'&study='+study+(retest?'&run=retest':'')+'&review=1&case='+group[0].entry.id}>
        {labels[key]} · {group.length}</a>
    })}</nav>
  </section>
}
