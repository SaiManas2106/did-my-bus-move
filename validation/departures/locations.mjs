// Retrospective stop identification for the three archived whole-line reports.
// The caller authenticates the ZIPs before parsing the comparison. A report's
// metadata cannot establish provenance. See LOCATIONS.md for the station proof.
import {normalize} from '../../src/stopIdentity.ts'

const hashes=[
  '7d306c11d31902fc4a42beff9ca1f2d2e760609dcab0cb612e263b167dcef380',
  '7c9d5aef5a386d7c3e1aaca8949f3db51487b5aacf69b489b866d37cba4f8588',
]
// Public label, national label and permanent stop ID. Never derive an ID
// from a similar name, a close departure minute or a neighbouring stop.
const stations=[
  ['Jämjö Parkvägen','740010723'],
  ['Sturkövägen','740022583','Sturkövägen vägskäl E22'],
  ['Amiralen','740031800','Karlskrona Amiralen'],
  ['Karlskrona centrum','740023372'],
  ['Rödebyholm','740023537'],
  ['Rödeby centrum','740000521'],
  ['Uranvägen','740031859','Uranvägen Torskors'],
  ['Torskors','740011646'],
  ['Bergåsa station','740001537'],
  ['Eringsboda','740010297'],
  ['Holmsjö','740000771','Holmsjö station'],
]
const national=new Map(stations.map(([name,id,full])=>[id,full??name]))
const printed=new Map(stations.map(([name,id])=>[normalize(name),id]))
const known=new Set([...printed.keys(),...[...national.values()].map(normalize)])
const ids=s=>s.split(' ').map(id=>'740'+id)
function line(dates,totals,pairs,paths){
  const allowed=pairs.map(ids)
  return {dates,totals,pairs:allowed,selected:new Set(allowed.flat()),
    paths:new Map(paths.map(([stops,...counts])=>[ids(stops).join('/'),counts]))}
}

// Complete stop order, counts by service date. The short and express trips
// have different paths. In particular Varvet is not a reversed centre trip.
const rules=new Map([
  ['2',line(['2026-12-17','2026-12-31'],[306,145],
    ['010723 022583','022583 031800','031800 023372'],[
      ['010723 031896 000333 031895 031894 031893 031892 011210 022583 031889 031795 031794 031793 000663 031799 031800 031796 001537 031888 031887 037242 000230 020510 023372',45,29],
      ['023372 000230 037242 031887 031888 001537 031796 031800 031799 000663 031793 031794 031795 031889 022583 011210 031892 031893 031894 031895 000333 031896 010723',47,30],
      ['010723 031896 000333 031895 011210 022583 031793 000663 031800 020510 031814 031815 031816 031817 040917 031821',6,0],
      ['031821 040917 031817 031816 031815 031814 020510 023372 031800 000663 031793 022583 011210 031895 000333 031896 010723',9,0],
    ])],
  ['4',line(['2026-12-18','2027-01-01'],[116,33],
    ['023537 031859','031859 001537','000521 031800','031800 023372'],[
      ['023537 032013 000521 032016 032017 032018 011293 032010 031859 011646 032009 031792 032169 031800 031796 001537 031888 031887 037242 000230 020510 023372',1,0],
      ['023372 000230 037242 031887 031888 001537 031796 031783 031784 031823 031789 031790 031791 032009 011646 031859 032010 011293 032018 032017 032016 000521 032013 023537',45,16],
      ['000521 032016 032017 032018 011293 032010 031859 011646 032009 031791 031790 031789 031823 031784 031783 031796 001537 031888 031887 037242 000230 020510 023372',4,0],
      ['000521 032016 032017 032018 011293 031886 032169 031800 020510 031814 031815 031816 031817 040917 031821',6,0],
      ['023537 032013 000521 032016 032017 032018 011293 032010 031859 011646 032009 031791 031790 031789 031823 031784 031783 031796 001537 031888 031887 037242 000230 020510 023372',41,17],
      ['023372 000230 037242 031887 031888 001537 031796 031783 031784 031823 031789 031790 031791 032009 011646 031859 032010 011293 032018 032017 032016 000521',5,0],
      ['031821 040917 031817 031816 031815 031814 020510 023372 031800 032169 031886 011293 032018 032017 032016 000521',8,0],
    ])],
  ['175',line(['2026-12-16','2027-01-13'],[2,2],['010297 000771'],[
    ['010297 032342 074582 074579 000771',1,1],
    ['000771 074579 074582 032342 010297',1,1],
  ])],
])

function regular(calls){
  let latest=0
  for(const [i,[,arr,dep,pickup,dropoff,exact]] of calls.entries()){
    if(!Number.isInteger(arr)||!Number.isInteger(dep)||arr%60||dep%60||arr<latest||dep<arr||
      exact!==true||pickup!==(i<calls.length-1)||dropoff!==(i>0))return false
    latest=dep
  }
  return true
}

function witnessed(report,q,rule,from,to,index){
  const remaining=new Map([...rule.paths].map(([path,counts])=>[path,counts[index]]))
  const seen=new Set(),otherLabels=new Set()
  let matches=0
  for(const row of report.rows){
    if(row.route!==q.route||row.oldDate!==q.oldDate||row.newDate!==q.newDate||
      row.reason==='coverage_gap'||(!row.before&&!row.after))return false
    const trip=index===0?row.before:row.after
    if(!trip)continue
    const stops=trip.stopIds
    if(trip.agency!==q.agency||!trip.id||seen.has(trip.id)||!stops?.length||stops.length!==trip.calls.length)return false
    seen.add(trip.id)
    let relevant=false
    for(const [i,id] of stops.entries()){
      if(!id)return false
      const label=trip.calls[i][0]
      if(national.has(id)){
        if(national.get(id)!==label)return false
        if(rule.selected.has(id))relevant=true
      }else if(!otherLabels.has(label)){
        if(known.has(normalize(label)))return false
        otherLabels.add(label)
      }
    }
    if(!relevant)continue
    const key=stops.join('/')
    if(!remaining.get(key)||!regular(trip.calls))return false
    remaining.set(key,remaining.get(key)-1)
    const a=stops.indexOf(from),b=stops.indexOf(to)
    if(a<0||b<=a)continue
    const at=trip.calls[a][2]
    if(at<18000||at>=82800)continue
    if(trip.calls[b][1]<=at)return false
    if(index===1||at===q.at)matches++
  }
  return seen.size===rule.totals[index] && ![...remaining.values()].some(Boolean) &&
    (index===0?matches===1:matches>0)
}

const same=(list,expected)=>Array.isArray(list)&&list.length===expected.length&&expected.every((v,i)=>list[i]===v)

/** Translate only. The caller must rerun the boarding and conflict checks. */
export function remap(report,q){
  const rule=rules.get(q?.route)
  if(!rule||q.agency!=='Blekingetrafiken'||q.oldDate!==rule.dates[0]||q.newDate!==rule.dates[1]||
     typeof q.from!=='string'||typeof q.to!=='string'||!Number.isInteger(q.at)||q.at%60||q.at<18000||q.at>=82800||
     report?.format!=='did-my-bus-move/1'||report.source!=='archive'||report.board!==null||
     !same(report.hashes,hashes)||!same(report.quality?.versions,['2026-12-12','2026-12-14'])||
     report.pairs?.length!==1||!same(report.pairs[0],rule.dates)||!Array.isArray(report.rows))return null
  const from=printed.get(normalize(q.from)),to=printed.get(normalize(q.to))
  if(!rule.pairs.some(([a,b])=>(a===from&&b===to)||(a===to&&b===from)))return null
  if(!witnessed(report,q,rule,from,to,0)||!witnessed(report,q,rule,from,to,1))return null
  return {...q,from:national.get(from),to:national.get(to)}
}
