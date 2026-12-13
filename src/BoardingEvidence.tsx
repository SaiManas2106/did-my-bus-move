import type { BoardingResult } from './boarding.ts'
import type { Language } from './schedule.ts'
import { clock } from './reviews.ts'
import './boardingEvidence.css'

export type BoardingProof=Pick<BoardingResult,'loop'|'publication'|'distant'>

export function BoardingEvidence({data,lang}:{data:BoardingProof,lang:Language}) {
  const {loop,publication,distant}=data
  const en=lang==='en'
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
    <strong>{en?'Christmas Day · Direct daytime departures':'Juldagen · Direktavgångar dagtid'}</strong>
    <ul>{distant.departures.map(d=><li key={d.id}>{clock(d.at)}</li>)}</ul>
    <p>{en?'The operator specifies Sunday service with night buses. These times show the daytime service only. No replacement is suggested.'
      :'Enligt trafikföretaget gäller söndagstrafik med nattbussar. Tiderna visar bara dagtrafik. Ingen ersättningsavgång föreslås.'}</p>
    <a target="_blank" rel="noopener noreferrer" href={distant.grid}>{en?'Sunday timetable':'Söndagstidtabell'}</a>
    <a target="_blank" rel="noopener noreferrer" href={distant.notice}>{en?'Christmas service notice':'Jultrafik'}</a>
  </aside>
  return null
}
