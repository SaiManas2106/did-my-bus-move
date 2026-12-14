import type {BoardingQuery} from './boarding.ts'
import type {ScheduleReport,Side} from './report.ts'
import {normalize} from './stopIdentity.ts'

// For the post-score scale study only. See validation/scale/STOPS.md.
// The caller authenticates the two national extracts before constructing the
// complete report. A user-supplied report cannot establish its own provenance.
const files=[
  '3bc9bf5a83616e561fd9889eb67fb337fd60fb1f7e7a50a68cba763ba3dac8f6',
  '3211b8ec43041b3df397a44c22500cd7b17f5c39a3d100d49410a5dd3be17141',
]

const names:Record<string,string>={
  '740032193':'Lyckeby Slottsbacken','740031800':'Karlskrona Amiralen','740032169':'Järavägen',
  '740031825':'Kungsmarken B-huset','740031781':'Bergåsa centrum','740000230':'Karlskrona Centralstation',
  '740020510':'Karlskrona Kungsplan','740031815':'Karlskrona Drottninggatan','740031821':'Varvet',
  '740031814':'Af Chapmangymnasiet','740023372':'Karlskrona centrum','740001537':'Bergåsa station',
  '740031796':'Annebo','740031799':'Stationsvägen Slottsbacken','740000663':'Lyckeby centrum',
  '740031889':'Lösen','740022583':'Sturkövägen vägskäl E22','740011210':'Ramdala','740000333':'Jämjö centrum',
  '740078830':'Östersjövägen','740032514':'Färjeterminal Karlshamn','740040991':'Karlshamn centrum väst',
  '740032587':'Campus Östra Piren','740000073':'Karlshamn Resecentrum','740040918':'Centrum öst',
  '740010755':'Sjukhuset','740010042':'Asarum kyrka','740000583':'Asarum Storgatan',
  '740036657':'Storgatan','740000385':'Tingsryd busstation','740000069':'Ronneby Resecentrum',
  '740024393':'Listerby E22','740023351':'Nättraby E22','740032091':'Skönstavik',
  '740024915':'Karlskrona Mariedal Motellet','740031784':'Sunnadal',
}
const labels:Record<string,string>={
  '740031800':'Amiralen','740020510':'Kungsplan','740022583':'Sturkövägen',
  '740000073':'Karlshamns resecentrum','740000385':'Tingsryd terminal','740024915':'Motellet',
}
const friday=['2026-12-18','2026-12-25']
const saturday=['2026-12-19','2026-12-26']
const ids=(text:string)=>text.split(' ').map(value=>'740'+value)
type Pattern={path:string[],totals:[number,number]}
function path(text:string,before:number,after:number):Pattern{
  return {path:ids(text),totals:[before,after]}
}
function both(text:string,a:number,b:number,c:number,d:number):Pattern[]{
  return [path(text,a,b),{path:ids(text).reverse(),totals:[c,d]}]
}

// Ordered landmarks, not a timetable. Require the actual immediate neighbours
// of each alias, including the end of the trip for a terminal. All other calls
// may have intervening stops. Counts cover both directions and the whole day.
function rule(dates:string[],trips:number[],patterns:Pattern[],pairs:string[]){
  const landmarks=new Set(patterns.flatMap(p=>p.path))
  const aliases=[...landmarks].filter(id=>Object.hasOwn(labels,id))
  const byName=new Map([...landmarks].map(id=>[normalize(names[id]),id]))
  const printed=new Map([...landmarks].map(id=>[normalize(labels[id]??names[id]),id]))
  return {dates,trips,patterns,pairs:pairs.map(ids),landmarks,aliases,byName,printed}
}
const rules=new Map([
  ['1',rule(friday,[423,192],[
    path('032193 031800 032169 031825 031781 000230 020510 031815 031821',91,53),
    path('031821 031815 031814 020510 000230 031781 031825 032169 031800 032193',90,50),
    path('031825 031781 000230 020510 023372',3,3),
  ],['032193 031800','031800 031825','031781 020510','020510 031821'])],
  ['2',rule(saturday,[145,95],both('000333 011210 022583 031889 000663 031799 031800 031796 001537',
    29,17,30,16),['000333 022583','022583 000663','000663 031800','031800 001537'])],
  ['5',rule(['2026-12-19','2027-01-02'],[60,60],both('000073 032587 040991 032514 078830',1,1,2,2),
    ['000073 032514'])],
  ['370',rule(friday,[4,2],both('000385 036657 000583 010042 010755 040918 000073',2,1,2,1),
    ['000385 000583','000385 010755','000583 000073','010755 000073'])],
  ['150',rule(friday,[38,37],both('000069 024393 023351 032091 024915 031784 001537 023372',18,16,20,21),
    ['000069 024915','024393 024915','023351 024915','024915 001537','024915 023372'])],
])

function patternOf(stops:string[],r:ReturnType<typeof rule>){
  const chain=stops.filter(id=>r.landmarks.has(id))
  const index=r.patterns.findIndex(({path})=>path.length===chain.length && path.every((id,i)=>chain[i]===id))
  if(index<0)return -1
  for(const id of r.aliases){
    const j=chain.indexOf(id)
    if(j===-1)continue
    const k=stops.indexOf(id)
    if(stops[k-1]!==chain[j-1] || stops[k+1]!==chain[j+1])return -1
  }
  return index
}

function identified(t:Side,r:ReturnType<typeof rule>,unrelated:Set<string>){
  const stops=t.stopIds
  if(!stops?.length || stops.length!==t.calls.length)return false
  for(const [i,id] of stops.entries()){
    if(!id)return false
    const label=t.calls[i][0]
    if(r.landmarks.has(id)){
      if(names[id]!==label)return false
    }else if(!unrelated.has(label)){
      const normalized=normalize(label)
      if(r.byName.has(normalized)||r.printed.has(normalized))return false
      unrelated.add(label)
    }
  }
  return true
}

/** Translate only. The caller must pass the returned query through checkBoarding.
 * A missing earlier endpoint, a repeated stop or an unverified day cannot be repaired here.
 */
export function resolvedQuery(report:ScheduleReport,q:BoardingQuery):BoardingQuery|null{
  const r=rules.get(q.route)
  if(!r || q.agency!=='Blekingetrafiken' || q.oldDate!==r.dates[0] || q.newDate!==r.dates[1] ||
     !Number.isInteger(q.at)||q.at%60!==0||q.at<18000||q.at>=82800||
     report.source!=='archive'||report.board!==null||report.pairs.length!==1||
     report.pairs[0].join('/')!==r.dates.join('/')||report.hashes.join('/')!==files.join('/')||
     report.quality?.versions.join('/')!=='2026-12-06/2026-12-09')return null
  const from=r.printed.get(normalize(q.from)), to=r.printed.get(normalize(q.to))
  if(!from||!to||!r.pairs.some(([a,b])=>(from===a&&to===b)||(q.route!=='5'&&from===b&&to===a)))return null
  const unrelated=new Set<string>()
  let anchors=0
  for(const [index,side] of (['before','after'] as const).entries()){
    const counts=r.patterns.map(()=>0)
    const seen=new Set<string>()
    let witnessed=false
    for(const row of report.rows){
      if(row.route!==q.route||row.oldDate!==q.oldDate||row.newDate!==q.newDate||
         row.reason==='coverage_gap'||(!row.before&&!row.after))return null
      const t=row[side]
      if(!t)continue
      if(t.agency!==q.agency||!t.id||seen.has(t.id)||!identified(t,r,unrelated))return null
      seen.add(t.id)
      const stops=t.stopIds!
      if(!r.aliases.some(id=>stops.includes(id)))continue
      const pattern=patternOf(stops,r)
      if(pattern<0)return null
      counts[pattern]++
      const a=stops.indexOf(from), b=stops.indexOf(to)
      if(a<0||b<=a)continue
      const start=t.calls[a], end=t.calls[b]
      if(!start[3]||!end[4]||!start[5]||!end[5]||start[2]===null||end[1]===null||
         !Number.isInteger(start[2])||!Number.isInteger(end[1])||end[1]<start[2])return null
      // Some post-midnight calls share a minute. Their stop order still
      // counts towards the route pattern, but cannot witness a daytime trip.
      if(start[2]<18000||start[2]>=82800)continue
      if(end[1]===start[2])return null
      witnessed=true
      if(side==='before'&&start[2]===q.at)anchors++
    }
    if(!witnessed||seen.size!==r.trips[index]||counts.some((n,k)=>n!==r.patterns[k].totals[index]))return null
  }
  if(anchors!==1)return null
  return {...q,from:names[from],to:names[to]}
}
