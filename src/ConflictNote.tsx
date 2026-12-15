import type {Dispute} from './sourceAgreement.ts'
import type {Language} from './schedule.ts'

export function ConflictNote({issue,lang}:{issue:Dispute,lang:Language}){
  const en=lang==='en'
  const air=issue.kind==='airport'
  if(issue.kind==='clock'||issue.kind==='endpoint'){
    const endpoint=issue.kind==='endpoint'
    return <aside className="boarding-proof" data-dispute={issue.id}>
      <strong>{en?'Conflicting sources':'Motstridiga uppgifter'} · {issue.day} · {issue.minute}</strong>
      <p>{endpoint?(en?'The planner shows a direct journey to Rödebyholm. A timetable record ends at Rödeby centrum. Confirm the destination with the operator.':
        'Reseplaneraren visar en direktresa till Rödebyholm. En tur i trafikfilen slutar vid Rödeby centrum. Kontrollera målet med trafikföretaget.'):
        (en?'The printed and archived times differ by one minute. Confirm the boarding time with the operator.':
          'Den tryckta tiden och arkivtiden skiljer sig med en minut. Kontrollera avgångstiden med trafikföretaget.')}</p>
      <a href={'/?view=accuracy&lang='+lang+'&study=departures&case='+issue.id}>
        {en?'See the evidence':'Se underlaget'} · {issue.id}</a>
    </aside>
  }
  if(issue.kind==='evening'||issue.kind==='restricted'||issue.kind==='minute'){
    const evening=issue.kind==='evening'
    return <aside className="boarding-proof" data-dispute={issue.id}>
      <strong>{en?'Conflicting sources':'Motstridiga uppgifter'} · {issue.day} · {issue.minute}</strong>
      <p>{evening?(en?'The Sunday timetable lists the 22:25 from Karlskrona centrum. The dated planner and timetable files disagree. Check this journey with the operator.':
        'Söndagstabellen visar 22:25 från Karlskrona centrum. Reseplaneraren och trafikfilerna för resdagen ger ett annat besked. Kontrollera resan med trafikföretaget.'):
        issue.kind==='restricted'?(en?'The timetable files do not allow boarding at this stop on this trip. Check with the operator.':
          'Trafikfilerna tillåter inte påstigning vid hållplatsen på den här turen. Kontrollera med trafikföretaget.'):
        (en?'The printed and dated departure times at Tingsryd differ. Confirm the time before travelling.':
          'Den tryckta tiden i Tingsryd skiljer sig från tiden för resdagen. Kontrollera tiden före resan.')}</p>
      <a href={'/?view=accuracy&lang='+lang+'&study='+(evening?'departures':'scale')+'&case='+issue.id}>
        {en?'See the evidence':'Se underlaget'} · {issue.id}</a>
    </aside>
  }
  if(issue.kind==='gap')return <aside className="boarding-proof" data-dispute="gap">
    <strong>{en?'Line 8 · incomplete timetable':'Linje 8 · ofullständig tidtabell'} · {issue.day}</strong>
    <p>{en?'The files omit daytime service, but the planner shows departures. Check your journey with the operator.':
      'Filerna saknar dagtrafik men reseplaneraren visar avgångar. Kontrollera din resa med trafikföretaget.'}</p>
    <a href={'/?view=accuracy&lang='+lang+'&study=scale&case=S1576'}>{en?'See the 19 December example':'Se exemplet för den 19 december'}</a>
  </aside>
  const late=issue.kind==='late'
  return <aside className="boarding-proof" data-dispute={issue.id}>
    <strong>{en?'Conflicting sources':'Motstridiga uppgifter'} · {issue.day} · {issue.minute}</strong>
    <p>{late?(en?'The holiday note for the 22:15 from Karlskrona is ambiguous. Check this dated trip in the operator’s planner.':
      'Helgdagsnoten för turen kl. 22:15 från Karlskrona är oklar. Kontrollera resan för rätt datum i reseplaneraren.'):air?(en?'The planner lists Fanjunkarevägen C with an estimated time. The printed airport column omits the stop. Confirm the stop and bay before travelling.':
      'Reseplaneraren visar Fanjunkarevägen C med cirkatid. Hållplatsen saknas i den tryckta flygplatskolumnen. Kontrollera hållplats och läge före resan.'):
      (en?'The planner does not verify the short trip to Näsum. Its 14:58 from Bromölla goes the other way. Confirm the direction and boarding time before travelling.':
      'Reseplaneraren bekräftar inte kortturen till Näsum. Avgången kl. 14:58 från Bromölla går åt andra hållet. Kontrollera riktning och avgångstid före resan.')}</p>
    <a href={late?'/?view=accuracy&lang='+lang+'&study=scale&case=S2304':'/?view=demo&lang='+lang+'&step=review&case='+issue.id}>{en?'See the evidence':'Se underlaget'} · {issue.id}</a>
  </aside>
}
