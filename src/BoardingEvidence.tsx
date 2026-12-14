import type { BoardingResult } from './boarding.ts'
import type { Language } from './schedule.ts'
import { clock } from './reviews.ts'
import './boardingEvidence.css'

// Imported JSON widens literal strings. Use the exact service code below
// before describing a Saturday exception.
export type BoardingProof=Pick<BoardingResult,'loop'|'publication'|'throughReview'|'competingDirection'|'monday'> & {
  distant?:Omit<NonNullable<BoardingResult['distant']>,'service'> & {service?:string}
}

export function BoardingEvidence({data,lang}:{data:BoardingProof,lang:Language}) {
  const {loop,publication,distant}=data
  const en=lang==='en'
  const tr=(english:string,swedish:string)=>en?english:swedish
  const guide='https://github.com/SaiManas2106/did-my-bus-move/blob/main/validation/holdout26/'
  const journey=data.throughReview, direction=data.competingDirection, monday=data.monday
  if(journey) return <aside className="boarding-proof" data-proof="continuation">
    <strong>{tr('Can I stay aboard at ','Kan jag sitta kvar vid ')}{journey.stop}?</strong>
    <p>{tr('Two records meet at the same minute. No link confirms that you can stay aboard. Check with the operator.',
      'Två turer möts samma minut. Det saknas en bekräftad koppling som visar att du kan sitta kvar. Kontrollera med trafikföretaget.')}</p>
    <ol className="boarding-path">
      <li><b>{clock(journey.at)}</b>{journey.stop} · {tr('one trip ends, another starts','en tur slutar, en annan börjar')}</li>
      <li><b>{clock(journey.arrival)}</b>Mörrum Stationsvägen</li>
      <li><b>{clock(journey.revisitedAt)}</b>{journey.stop} · {tr('second visit','andra besöket')}</li>
      <li><b>{clock(journey.returnsAt)}</b>Asarum kyrka · {tr('return','återresa')}</li>
    </ol>
    {journey.arrival===journey.revisitedAt && <p>{tr(
      'The two calls in the same minute are listed in stop order. The elapsed time is unknown.',
      'De två stoppen inom samma minut visas i hållplatsordning. Tiden mellan dem är okänd.')}</p>}
    <small>{tr('Trip IDs','Tur-ID')} · {journey.incoming} / {journey.outgoing}</small><br/>
    <a target="_blank" rel="noopener noreferrer" href={guide+'THROUGH.md'}>{tr('How we checked the connection','Så granskade vi kopplingen')}</a>
  </aside>
  if(direction) return <aside className="boarding-proof" data-proof="competing">
    <strong>{tr('Two buses at City Gross','Två bussar vid City Gross')}</strong>
    <p>{tr('Only one goes on to Sjukhuset Länsmansvägen at ','Bara en fortsätter till Sjukhuset Länsmansvägen kl. ')}{clock(direction.reachesAt)}.</p>
    <p>{tr('The other bus already passed a different stop','Den andra bussen har redan passerat en annan hållplats')}, {direction.via} ({clock(direction.viaAt)}).
      {' '}{tr('It follows the same','Den passerar samma')} {direction.sharedStops} {tr('stops in reverse order towards','hållplatser i omvänd ordning mot')} {direction.terminal} ({clock(direction.terminalAt)}).</p>
    <small>{tr('Trip IDs','Tur-ID')} · {direction.towards} / {direction.competing}</small><br/>
    <a target="_blank" rel="noopener noreferrer" href={guide+'THROUGH.md'}>{tr('How we checked the directions','Så granskade vi riktningarna')}</a>
  </aside>
  if(monday) return <aside className="boarding-proof" data-proof="monday">
    <strong>{tr('Monday departure absent from archives','Måndagsavgång saknas i arkiven')}</strong>
    <p>{tr('Neither archive lists this exact departure. These direct trips within two hours are for comparison only.',
      'Ingen av arkivfilerna visar den exakta avgången. Direktresorna inom två timmar visas bara för jämförelse.')}</p>
    {(['before','after'] as const).map((side,i)=><div key={side}>
      <b>{i?tr('14 December','14 december'):tr('7 December','7 december')}</b>
      <ul>{monday[side].map(t=><li key={t.id}>{clock(t.at)} → {clock(t.arrival)}</li>)}</ul>
    </div>)}
    <a target="_blank" rel="noopener noreferrer" href={monday.grid}>{tr('Monday timetable','Måndagstidtabell')}</a>
    <a target="_blank" rel="noopener noreferrer" href={guide+'GAPS.md'}>{tr('Archive checks','Arkivkontroller')}</a>
  </aside>
  const eve=distant?.service==='saturdayNoNight'
  if(loop) return <aside className="boarding-proof" data-proof="loop">
    <strong>{en?'Same loop on both dates':'Samma slinga båda dagarna'}</strong>
    <p>{en?'The first visit to the terminal allows boarding only. The last allows people to get off only.'
      :'Vid första besöket på ändhållplatsen tillåts bara påstigning. Vid det sista tillåts bara avstigning.'}</p>
    <b>{en?'Board at stop ':'Stig på vid stopp '}{loop.pickup+1} → {en?'get off at ':'stig av vid stopp '}{loop.dropoff+1}
      {en?' of ':' av '}{loop.total} · {en?'Arrival ':'Ankomst '}{clock(loop.arrival)}</b>
  </aside>
  if(publication) return <aside className="boarding-proof" data-proof="publication">
    <strong>{en?'Two weekday departures in print':'Två tryckta vardagsavgångar'} · {publication.minutes.map(clock).join(' / ')}</strong>
    <p>{en?'The grid gives no separate dates for these times. The selected minute is missing from the archive for '
      :'Tidtabellen anger inga separata datum för tiderna. Den valda minuten saknas i arkivet för '}{publication.missingOn.join(', ')}.</p>
    <a target="_blank" rel="noopener noreferrer" href={publication.grid}>{en?'Weekday timetable, page 3':'Vardagstidtabell, sida 3'}</a>
  </aside>
  if(distant) return <aside className="boarding-proof" data-proof="distant">
    <strong>{eve?tr('Christmas Eve · Direct daytime departures','Julafton · Direktavgångar dagtid'):en?'Christmas Day · Direct daytime departures':'Juldagen · Direktavgångar dagtid'}</strong>
    <ul>{distant.departures.map(d=><li key={d.id}>{clock(d.at)}</li>)}</ul>
    <p>{eve?tr('The operator specifies Saturday service without night buses. No replacement is suggested.',
      'Enligt trafikföretaget gäller lördagstrafik utan nattbussar. Ingen ersättningsavgång föreslås.'):en?'The operator specifies Sunday service with night buses. These times show the daytime service only. No replacement is suggested.'
      :'Enligt trafikföretaget gäller söndagstrafik med nattbussar. Tiderna visar bara dagtrafik. Ingen ersättningsavgång föreslås.'}</p>
    <a target="_blank" rel="noopener noreferrer" href={distant.grid}>{eve?tr('Saturday timetable','Lördagstidtabell'):en?'Sunday timetable':'Söndagstidtabell'}</a>
    <a target="_blank" rel="noopener noreferrer" href={distant.notice}>{en?'Christmas service notice':'Jultrafik'}</a>
  </aside>
  return null
}
