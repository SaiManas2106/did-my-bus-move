// A positive dated journey with zero changes can corroborate an otherwise
// inconclusive trip boundary. This offline reader never synthesizes a transfer.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'

const sha=data=>createHash('sha256').update(data).digest('hex')
const raw=readFileSync(new URL('./dalby.json', import.meta.url))
const observations=sha(raw)==='db4e2d16821112a63baeb9559ef080a58e3d161fe6143c30981027c749144877'
  ? JSON.parse(raw) : null
const dates=['2026-12-18','2027-01-01']
const files=['7d306c11d31902fc4a42beff9ca1f2d2e760609dcab0cb612e263b167dcef380',
  '7c9d5aef5a386d7c3e1aaca8949f3db51487b5aacf69b489b866d37cba4f8588']
const inventories=['d5cdf039cfc0cf013f15a9b2a165d6aff19606f0419ccce369603943110b3c8d',
  'f26a7341754b0d914976466a8ea235405db2f5ddf42d33ba66a9cd82c3a8a75b']
const agency='Blekingetrafiken'
const path=('740001537 740031796 740031783 740031784 740024915 740032091 740032092 740032087 740032108 '+
  '740032192 740032149 740032074 740032095 740032096 740011165 740025541 740024966 740032099 740032098 '+
  '740011166 740000564').split(' ')
const names=['Bergåsa station','NKT Arena Karlskrona','Nättraby Dalby','Roslundavägen','Nättraby hörnet']
const labels=['Bergåsa station','NKT Arena Karlskrona','Dalby']
const positions=[0,9,14,17,20]
const boundary=path[14]
const disputed=[22*3600+32*60,22*3600+41*60,22*3600+48*60]
const stamp=t=>Number(t.slice(0,2))*3600+Number(t.slice(3))*60
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)

function inventory(trips){
  const entries = trips.map(t=>JSON.stringify([t.id,t.agency,t.direction,t.headsign,t.from,t.to,
    t.time,t.arrival,t.stopIds,t.calls]))
  return sha(entries.sort().join('\n'))
}

function eligible(trip){
  return trip.agency===agency && trip.stopIds.length===trip.calls.length &&
    trip.time===trip.calls[0][2] && trip.arrival===trip.calls.at(-1)[1] &&
    trip.calls.every(([name,a,d,pickup,drop,exact],i)=>exact && a!==null && a===d && a%60===0 &&
      (i===0 || a>=trip.calls[i-1][2]) && pickup===(i<trip.calls.length-1) && drop===(i!==0) &&
      positions.every((p,k)=>(trip.stopIds[i]===path[p])===(name===names[k])))
}

// Check the entire time and stop sequence in both national records. The
// stop in the middle must be a unique, simultaneous end and start. Only
// the five non-estimated landmarks are compared with the public planner.
function reconstruct(trips,datesIndex){
  const original=datesIndex===0
  if(inventory(trips)!==inventories[datesIndex])return null
  const windows=observations.searches.filter(w=>w.day===dates[datesIndex])
  const routes=[]
  for(const window of windows){
    for(const [,clocks] of window.journeys){
      const early=window.origin==='D'
      const times=clocks.map(stamp)
      const at=times.at(-3)
      if(!at || (original && at===disputed[2]))return null
      const next=trips.filter(t=>t.stopIds.includes(boundary) &&
        t.calls[t.stopIds.indexOf(boundary)][2]===at && t.calls[t.stopIds.indexOf(boundary)][3])
      if(next.length!==1 || !eligible(next[0]))return null
      const onward=next[0], k=onward.stopIds.indexOf(boundary)
      if(!same(onward.stopIds.slice(k,k+7),path.slice(14)) || onward.stopIds.lastIndexOf(boundary)!==k)return null
      const incoming=trips.filter(t=>t.stopIds.at(-1)===boundary && t.arrival===at)
      if(early){
        if(incoming.length || k!==1 || onward.stopIds[0]!==path[13])return null
      }else{
        if(incoming.length!==1 || k!==0 || !eligible(incoming[0]) || incoming[0].id===onward.id ||
           !same(incoming[0].stopIds.slice(-15),path.slice(0,15)))return null
        if(original && incoming[0].time===22*3600+25*60)return null
      }
      const calls=early ? onward.calls.slice(k,k+7) :
        [...incoming[0].calls.slice(-15,-1),...onward.calls.slice(0,7)]
      const selected=early ? [0,3,6] : positions
      if(!same(selected.map(i=>calls[i][2]),times) || !calls.at(-1)[4] ||
         selected.slice(0,-1).some(i=>!calls[i][3]))return null
      routes.push({trip:early?null:incoming[0],onward,times:early?[null,null,...times]:times})
    }
  }
  const split=routes.filter(r=>r.trip)
  if(routes.length!==(original?47:15) || split.length!==(original?45:14) ||
     new Set(routes.map(r=>r.onward.id)).size!==routes.length ||
     new Set(split.map(r=>r.trip.id)).size!==split.length)return null
  return routes
}

function project(report,slot,q){
  const trips=report.rows.map(r=>slot?r.after:r.before).filter(Boolean)
  const routes=reconstruct(trips,slot)
  if(!routes)return null
  const start=labels.indexOf(q.from), end=start===1?3:4
  const origin=path[positions[start]], destination=path[positions[end]]
  const matched=routes.filter(r=>r.times[start]===q.at)
  if(matched.length>1)return null
  // The target archive must be exhausted in the requested direction.
  // A return trip already past the destination is no direct option.
  for(const t of trips){
    for(const [i,s] of t.stopIds.entries()){
      if(s!==origin || !t.calls[i][3])continue
      const minute=t.calls[i][2]
      if(minute<18000 || minute>=82800 || (slot===0 && minute!==q.at))continue
      const candidate=routes.find(r=>r.times[start]===minute)
      if(candidate && (start===2?candidate.onward:candidate.trip)?.id===t.id)continue
      const j=t.stopIds.indexOf(destination)
      if(j<0 || j>=i || j!==t.stopIds.lastIndexOf(destination) || t.calls[j][2]>=minute ||
         t.stopIds.lastIndexOf(origin)!==i)return null
    }
  }
  return matched.length
}

// This gate is restricted to the archived comparison. No matching answer
// can be inferred from a missing search result, a route number or an alias.
export function passDalby(report,q){
  const start=labels.indexOf(q.from)
  if(!observations || start<0 || q.to!==names[start===1?3:4] ||
     !Number.isInteger(q.at) || q.at%60!==0 || q.at<18000 || q.at>=82800 || q.at===disputed[start] ||
     q.route!=='5' || q.agency!==agency || q.oldDate!==dates[0] || q.newDate!==dates[1] ||
     report.format!=='did-my-bus-move/1' || report.source!=='archive' || report.board!==null ||
     !same(report.pairs,[dates]) || !same(report.hashes,files) || report.through?.length ||
     !same(report.quality?.versions,['2026-12-12','2026-12-14']) ||
     !same(report.quality.coverage,[[null,null],[null,null]]) ||
     !same(report.quality.cases.map(c=>c.kind).sort(),['ambiguous','ambiguous','ambiguous','duplicate']) ||
     report.rows.length!==147 || report.rows.some(r=>r.route!==q.route || r.oldDate!==q.oldDate ||
       r.newDate!==q.newDate))return null
  if(project(report,0,q)!==1)return null
  const count=project(report,1,q)
  return count===null?null:count===1?'same':'changed'
}
