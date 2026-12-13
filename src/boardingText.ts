import type { Language } from './schedule.ts'
import type { BoardingReason } from './boarding.ts'

const copy:Record<BoardingReason,[string,string]> = {
  school:['The 07:24 is marked for school days. Ronneby lists 27 November 2026 as a teacher training day. Confirm this departure with the operator.',
    'Avgången 07:24 är markerad för skoldagar. Den 27 november 2026 är studiedag i Ronneby. Kontrollera avgången med trafikföretaget.'],
  scope:['Choose one operator, line, pair of dates and two different stops.',
    'Välj en operatör, en linje, två datum och två olika hållplatser.'],
  incomplete:['Use a complete, unfiltered comparison with source stop IDs and quality checks.',
    'Använd en fullständig jämförelse med hållplats-ID och kvalitetskontroller, utan hållplatsfilter.'],
  coverage:['One file lacks reliable service coverage on this line. No change can be inferred.',
    'Ett underlag saknar tillförlitliga uppgifter om trafiken på linjen. Ingen ändring kan bekräftas.'],
  identity:['The stop names and IDs do not identify the same two places unambiguously on both dates.',
    'Hållplatsnamn och ID pekar inte entydigt på samma två platser båda datumen.'],
  unknown_stop:['At least one stop could not be located on this line on both dates.',
    'Minst en hållplats kunde inte hittas på linjen båda datumen.'],
  unavailable:['No direct journey in the earlier file supports this stop pair and departure time.',
    'Ingen direktresa i den tidigare filen stämmer med hållplatserna och avgångstiden.'],
  multiple:['Several records at this time need review before we can identify the departure.',
    'Flera turer vid den här tiden behöver granskas innan avgången kan identifieras.'],
  repeated:['A journey visits one of these stops more than once. The relevant visit is unclear.',
    'En tur passerar någon av hållplatserna flera gånger. Det är oklart vilket stopp som gäller.'],
  access:['The times or conditions for boarding and alighting need verification.',
    'Tider eller villkor för påstigning och avstigning behöver kontrolleras.'],
  uncertain:['A timing issue or conflicting records could affect this departure. Check the original timetable.',
    'En osäker tid eller motstridiga uppgifter kan påverka avgången. Kontrollera originaltidtabellen.'],
  partial:['One trip at this time does not show both stops in order. The checker withheld the comparison.',
    'En tur vid den här tiden visar inte båda hållplatserna i rätt ordning. Kontrollen kunde inte ge besked.'],
  split:['Two trips meet at the same stop and time. The records do not confirm whether you can stay aboard.',
    'Två turer möts på samma hållplats vid samma tid. Underlaget visar inte om du kan sitta kvar.'],
  no_nearby:['The later file has no clear direct option within two hours. Check the line and service date.',
    'Den senare filen saknar en tydlig direktresa inom två timmar. Kontrollera linjen och trafikdagen.'],
  publication:['The weekday timetable lists this departure. An archive file does not confirm it. Check with the operator before relying on either time.',
    'Vardagstidtabellen visar avgången. En arkivfil bekräftar den inte. Kontrollera tiden med trafikföretaget.'],
  distant:['The old minute is absent from the verified holiday schedule. There is no direct departure within two hours either side.',
    'Den tidigare tiden saknas i den kontrollerade helgtidtabellen. Det finns ingen direktavgång inom två timmar före eller efter den tiden.'],
  retained:['Both files list a direct journey from this stop at the same time. Other stops and arrival times can still differ.',
    'Båda filerna visar en direktresa härifrån vid samma tid. Övriga hållplatser och ankomsttider kan ändå skilja sig.'],
  absent:['The old time is absent for this stop pair in the later file. Nearby departures are separate options, with no confirmed replacement.',
    'Den gamla tiden saknas mellan hållplatserna i den senare filen. Närliggande avgångar är andra alternativ. Ingen ersättningstur är bekräftad.'],
}

export function boardingExplanation(reason:string,lang:Language) {
  return (Object.hasOwn(copy,reason) ? copy[reason as BoardingReason] : copy.uncertain)[lang==='en'?0:1]
}
