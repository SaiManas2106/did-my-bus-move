import type {BoardingQuery} from './boarding.ts'
import type {ScheduleReport} from './report.ts'
import {normalize} from './stopIdentity.ts'

// Only for the new-year archive retest. See validation/forward/README.md.
// Do not use archive metadata alone as authentication of an uploaded report.
const names:Record<string,string>={
  '740031800':'Karlskrona Amiralen', '740031799':'Stationsvägen Slottsbacken',
  '740031865':'Lallerstedts gata', '740031796':'Annebo',
  '740072447':'Gullberna', '740000663':'Lyckeby centrum',
  '740032134':'Gillabro', '740032133':'Målatorps vsk',
  '740032136':'Björkeryd', '740032132':'Bränteknuva vsk',
}
const ids=new Map(Object.entries(names).map(([id,name])=>[normalize(name),id]))
const city={printed:'amiralen',id:'740031800',dates:['2026-12-19','2026-12-26']}
const rules=[
  {...city,route:'3',near:['740031799','740031865'],pairs:['740000663','740072447'],counts:[[32,33],[17,18]]},
  {...city,route:'6',near:['740031799','740031796'],pairs:['740000663'],counts:[[27,30],[15,16]]},
  {printed:'gillabro karlskrona',id:'740032134',dates:['2026-12-15','2027-01-12'],route:'153',
    near:['740032136','740032133'],pairs:['740032136','740032132'],counts:[[1,1],[1,1]]},
]

/** Resolve one printed endpoint using both full, independently authenticated files.
 * Call checkBoarding again for the mapped query. This lookup never decides an outcome.
 */
export function resolveForward(report:ScheduleReport,q:BoardingQuery):BoardingQuery|null{
  const rule=rules.find(r=>r.route===q.route&&r.dates[0]===q.oldDate&&r.dates[1]===q.newDate)
  if(!rule||q.agency!=='Blekingetrafiken'||report.source!=='archive'||report.board!==null||
    !Number.isInteger(q.at)||q.at%60!==0||q.at<5*3600||q.at>=23*3600||
    report.pairs.length!==1||report.pairs[0].join('/')!==rule.dates.join('/')||
    report.quality?.versions.join('/')!=='2026-12-03/2026-12-10'||
    report.hashes[0]!=='24dc4e5b0adbdc85fae5c258dd3ffb9c00eef4af3ab8c06d51158f5aa7f02b80'||
    report.hashes[1]!=='e7d0338da0e45364337fbc829cda5a0c097556d75b109a454669ec8edc12ab34')return null
  const from=normalize(q.from),to=normalize(q.to)
  const origin=from===rule.printed
  if(!origin&&to!==rule.printed)return null
  const peer=ids.get(origin?to:from)
  if(!peer||!rule.pairs.includes(peer))return null
  let anchors=0
  for(const [index,side] of (['before','after'] as const).entries()){
    const counts=[0,0],seen=new Set<string>()
    for(const row of report.rows){
      if(row.route!==q.route)continue
      const t=row[side]
      if(!t)continue
      const stops=t.stopIds
      if(row.oldDate!==q.oldDate||row.newDate!==q.newDate||t.agency!==q.agency||!stops||
        stops.length!==t.calls.length||seen.has(t.id)||row.reason==='coverage_gap')return null
      seen.add(t.id)
      for(const [i,id] of stops.entries()){
        const name=normalize(t.calls[i][0])
        if(name===rule.printed||(ids.has(name)&&ids.get(name)!==id)||
          (Object.hasOwn(names,id)&&normalize(names[id])!==name))return null
      }
      const at=stops.indexOf(rule.id)
      if(at<0)continue
      if(stops.lastIndexOf(rule.id)!==at)return null
      const direction=stops[at-1]===rule.near[0]?0:1
      if(stops[at-1]!==rule.near[direction]||stops[at+1]!==rule.near[1-direction])return null
      for(const [position,id] of rule.pairs.entries()){
        const call=stops.indexOf(id)
        if(call<0||call!==stops.lastIndexOf(id)||(position===direction)!==(call<at))return null
      }
      const peerAt=stops.indexOf(peer)
      const [a,b]=origin?[at,peerAt]:[peerAt,at]
      if(side==='before'&&a<b&&t.calls[a][2]===q.at){
        if(!t.calls[a][3]||!t.calls[b][4]||!t.calls[a][5]||!t.calls[b][5])return null
        anchors++
      }
      counts[direction]++
    }
    if(counts.some((v,i)=>v!==rule.counts[index][i]))return null
  }
  if(anchors!==1)return null
  return origin?{...q,from:names[rule.id]}:{...q,to:names[rule.id]}
}
