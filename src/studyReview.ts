import type { Language } from './schedule.ts'
import { accuracyText } from './accuracyText.ts'
import { boardingExplanation } from './boardingText.ts'
import type { BoardingProof } from './BoardingEvidence.tsx'
import { clock, reportDigest, status, type Journal } from './reviews.ts'

export type ReviewEntry = BoardingProof & {
  id:string, route:string, from:string, to:string, before:string, threshold:string, firstAfter:string|null,
  first:(string|null)[], outcome:string, reason:string, pages:number[],
  originId?:string|null, destinationId?:string|null, oldId?:string|null, newId?:string|null,
  review?:{printed?:string,station?:string,code?:string,nearby?:{trip:string,at:string}[]}
}
type Source = {url:string,sha256?:string}
type ReviewGroup = {cases:ReviewEntry[], recheck?:{cases:ReviewEntry[]}, dates:string[], snapshots:string[], sources?:Record<string,Source[]>}
export type Issue = {entry:ReviewEntry,index:number,group:ReviewGroup}
export const needsReview = (c:ReviewEntry) => c.outcome!=='hit' && c.outcome!=='correctQuiet'
export function reviewQueue(groups:ReviewGroup[], retest:boolean) {
  return groups.flatMap((group,index)=>(retest && group.recheck ? group.recheck : group).cases
    .filter(needsReview).map(entry=>({entry,index,group})))
}

export function cause(c:ReviewEntry) {
  if(c.outcome==='miss'||c.outcome==='falseWarning')return 'error'
  if(c.reason==='unknown_stop'||c.reason==='identity')return 'stop'
  if(c.reason==='repeated')return 'loop'
  if(c.reason==='no_nearby')return 'distant'
  if(c.reason==='publication')return 'publication'
  if(c.reason==='unavailable')return 'minute'
  if(c.review?.nearby?.length || (c.first[0] && c.first[0]!==c.before))return 'minute'
  return 'trip'
}

export function issueText(lang:Language) {
  const en=lang==='en'
  return {
    title: en?'Review discrepancies':'Granska avvikelser',
    labels: en?{publication:'Timetable conflict',loop:'Repeated stop',distant:'No nearby option',error:'Incorrect decision',stop:'Stop identity',minute:'Boarding minute',trip:'Trip evidence'}
      :{publication:'Motstridiga tider',loop:'Upprepad hållplats',distant:'Ingen närliggande avgång',error:'Felaktigt besked',stop:'Hållplatsens identitet',minute:'Avgångstid',trip:'Turunderlag'},
    prompts: en?{
      publication:'Which weekday column applies on this date? Both times appear without separate dates. Check the operator’s dated service rules.',
      loop:'Which visit to the stop permits boarding? Check stop order, pickup and drop-off on both dates.',
      distant:'Does the later schedule offer an eligible direct trip within two hours? Check the holiday rules before comparing.',
      error:'Which source supports the correct decision? Check the day, direction and boarding rule before recording the error.',
      stop:'Do both names identify the same stop on this line? Check the stop ID and the order of neighbouring stops in both editions.',
      minute:'Which minute can a passenger board? Compare departures with arrivals, pickup rules and any change of line number.',
      trip:'Does one eligible journey serve both stops in order? Check the service day, direction and any required transfer.'
    }:{
      publication:'Vilken vardagskolumn gäller detta datum? Båda tiderna anges utan separata datum. Kontrollera trafikföretagets regler för dagen.',
      loop:'Vid vilket besök går det att stiga på? Kontrollera ordning, påstigning och avstigning båda dagarna.',
      distant:'Finns det en direktresa inom två timmar i den senare tidtabellen? Kontrollera helgreglerna först.',
      error:'Vilken källa stöder rätt besked? Kontrollera dag, riktning och påstigningsregel innan du registrerar felet.',
      stop:'Avser namnen samma hållplats på linjen? Kontrollera hållplats-id och ordningen på intilliggande hållplatser i båda versionerna.',
      minute:'Vilken tid kan resenären stiga på? Jämför avgång och ankomst, villkor för påstigning och eventuellt byte av linjenummer.',
      trip:'Trafikerar en och samma tur hållplatserna i rätt ordning? Kontrollera trafikdag, riktning och eventuella byten.'
    },
    states:en?{open:'Open',confirmed:'Discrepancy confirmed',dismissed:'Difference explained',reopened:'Reopened'}
      :{open:'Öppen',confirmed:'Avvikelse bekräftad',dismissed:'Skillnad förklarad',reopened:'Öppnad igen'},
    local:en?'Local review only. Decisions leave the scores and passenger advice unchanged.'
      :'Endast lokal granskning. Besluten påverkar varken resultat eller reseråd.',
    all:en?'All cases':'Alla fall', back:en?'Back to results':'Tillbaka till resultat',
    round:en?'Retest':'Omtest', first:en?'First test':'Första testet'
  }
}

export function latestFor(journal:Journal, id:string) {
  return journal.entries.filter(d=>d.caseId===id).at(-1)
}

// The digest covers all questions, even those which no longer need review.
// Round identity is explicit because a single western report contains two rounds.
export async function reviewSource(report:object, study:string, retest:boolean, issues:Issue[]) {
  const hashes:[string,string]=await Promise.all([
    reportDigest(report),reportDigest(issues.map(({entry,index})=>[index,entry]))
  ])
  return {digest:await reportDigest({purpose:'boarding-review/1',study,retest,hashes}),
    hashes,quality:{cases:issues.map(i=>({id:i.entry.id}))}}
}

export function reviewBrief(issues:Issue[],journal:Journal,study:string,retest:boolean,lang:Language) {
  const t=issueText(lang), a=accuracyText(lang)
  const lines=[t.title+' · '+study+' · '+(retest?t.round:t.first),t.local,'SHA-256 · '+journal.digest,
    'https://github.com/SaiManas2106/did-my-bus-move/tree/main/validation/'+study]
  for(const {entry:c,group:g} of issues){
    const evidence=c.review
    const sources=g.sources![c.route]
    lines.push('',c.id+' · '+a.route+' '+c.route+' · '+c.from+' → '+c.to+' · '+c.before,
      a.stopIds+' · '+[c.originId,c.destinationId].map(v=>v??'—').join(' → '),
      a.record+' · '+[c.oldId,c.newId].map(v=>v??'—').join(' / '),
      a.outcomes[c.outcome]+' · '+boardingExplanation(c.reason,lang),
      t.labels[cause(c)]+' · '+t.prompts[cause(c)])
    if(c.publication)lines.push(a.printed+' · '+c.publication.minutes.map(clock).join(' / '),
      (lang==='en'?'Missing from archive':'Saknas i arkivet')+' · '+c.publication.missingOn.join(', '),c.publication.grid)
    if(c.throughReview) {
      const t=c.throughReview
      lines.push(lang==='en'?'Stay aboard unconfirmed':'Det är oklart om du kan sitta kvar',
        t.incoming+' / '+t.outgoing+' · '+t.stop+' ('+t.stopId+') · '+clock(t.at),
        [c.to,clock(t.arrival),t.stop,clock(t.revisitedAt),c.from,clock(t.returnsAt)].join(' · '))
    }
    if(c.monday) {
      lines.push(c.monday.grid,lang==='en'?'Other archived trips within two hours':'Andra arkiverade turer inom två timmar')
      for(const [i,entries] of [c.monday.before,c.monday.after].entries()){
        for(const trip of entries) lines.push(g.dates[i]+' · '+clock(trip.at)+' → '+clock(trip.arrival)+' · '+trip.id)
      }
    }
    if(evidence?.station)lines.push([evidence.printed,evidence.station,evidence.code].join(' · '))
    for(const n of evidence?.nearby??[])lines.push('GTFS · '+n.at+' · '+n.trip)
    for(const i of [0,1]){
      const doc=sources[i]
      lines.push(g.dates[i]+' · '+a.printed+' '+((i?c.firstAfter:c.before)??'—')+
        ' · '+a.archive+' '+(c.first[i]??'—')+' · '+a.after+' '+c.threshold+' · GTFS '+g.snapshots[i],
        doc.url+'#page='+c.pages[i])
      if(doc.sha256)lines.push('SHA-256 · '+doc.sha256)
    }
    lines.push(t.states[status(latestFor(journal,c.id))])
    for(const d of journal.entries.filter(e=>e.caseId===c.id)) {
      lines.push(d.at+' · '+t.states[d.outcome],...d.evidence.split(/\r?\n/).map(s=>'  | '+s))
    }
  }
  return lines.join('\n')+'\n'
}
