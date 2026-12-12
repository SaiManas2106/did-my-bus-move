import type { Language } from './schedule.ts'
import { OrdinaryConnections, type Connections } from './OrdinaryConnections.tsx'
import './stopTime.css'

type CityRecord = { departure:string, junction:string, arrival:string, incoming:string, outgoing:string }
export type OtherReview = {
  city:Record<string,CityRecord>
  festival:{ id:string, departure:string, arrival:string, trip:string, pickupType:number }
}

// Historical source notes only. None of these records authorises a trip link.
export function OtherEvidence({review,id,lang,connections}:{
  review:OtherReview,id:string,lang:Language,connections?:Connections
}) {
  const en=lang==='en'
  const f=review.festival
  if (id===f.id) return <section className="other-evidence restricted">
    <strong>{en?'17 July · Boarding conflict at Ronneby':'17 juli · Motstridiga uppgifter om påstigning i Ronneby'}</strong>
    <p>{en
      ? 'The festival timetable lists '+f.departure+' at Ronneby and arrival at Kungsplan at '+f.arrival+' the next day. The July archive permits passengers to get off at Ronneby, but rules out boarding there.'
      : 'Festivaltidtabellen visar '+f.departure+' i Ronneby och ankomst till Kungsplan '+f.arrival+' nästa dag. Enligt juliarkivet får resenärer stiga av i Ronneby men inte stiga på.'}</p>
    <small>{en?'Line 600':'Linje 600'} · {f.trip} · pickup_type={f.pickupType}</small>
  </section>
  const c=review.city[id]
  if (!c) return null
  return <section className="other-evidence">
    <strong>{en?'11 December · Two lines meet at City Gross':'11 december · Två linjer möts vid City Gross'}</strong>
    <p>{en
      ? 'The timetable shows one journey on line 2. In the archive, line 2 ends at City Gross just as line 1 starts there.'
      : 'Tidtabellen visar en resa på linje 2. I arkivet slutar linje 2 vid City Gross precis när linje 1 börjar där.'}</p>
    <ol className="city-calls">
      <li><b>{c.departure}</b> Mörrum Stationsvägen</li>
      <li><b>{c.junction}</b> City Gross · {en?'lines 2 and 1':'linje 2 och 1'}</li>
      <li><b>{c.arrival}</b> Karlshamns resecentrum</li>
    </ol>
    <p>{en
      ? 'A regular transfer requires five minutes. There is no gap here, and the files do not say whether you can stay aboard.'
      : 'Ett vanligt byte kräver fem minuter. Här finns ingen bytestid och det framgår inte om du får sitta kvar.'}</p>
    <small>{en?'Regional times are approximate.':'Tiderna i regionalfilen är ungefärliga.'}</small>
    <small>{en?'Line 2':'Linje 2'} · {c.incoming}<br/>{en?'Line 1':'Linje 1'} · {c.outgoing}</small>
    <OrdinaryConnections items={connections?.[id]} lang={lang}/>
  </section>
}
