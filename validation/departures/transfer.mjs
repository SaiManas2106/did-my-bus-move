// Secondary research test only. The first run always uses the unchanged checker.
// Neighbours from the previous authenticated study, without departure times.
// See ../scale/STOPS.md. Never use a partial or user-supplied comparison here.
import {normalize} from '../../src/stopIdentity.ts'
import {followUp} from '../../src/scaleStudy.ts'

const amiralen=['Amiralen','Karlskrona Amiralen','740031800']
const variants={
  '1':[
    [...amiralen,['740032193/740032169','740032169/740032193']],
    ['Kungsplan','Karlskrona Kungsplan','740020510',
     ['740000230/740031815','740031814/740000230','740000230/740023372']],
  ],
  '2':[
    [...amiralen,['740031799/740031796','740031796/740031799']],
    ['Sturkövägen','Sturkövägen vägskäl E22','740022583',
     ['740011210/740031889','740031889/740011210']],
  ],
}

function supported(report,q,[printed,canonical,id,adjacent]){
  for(const side of ['before','after']){
    let calls=0
    const seen=new Set()
    for(const row of report.rows){
      if(row.route!==q.route||row.oldDate!==q.oldDate||row.newDate!==q.newDate||
         row.reason==='coverage_gap')return false
      const t=row[side]
      if(!t)continue
      const ids=t.stopIds
      if(t.agency!==q.agency||!t.id||seen.has(t.id)||!ids||ids.length!==t.calls.length)return false
      seen.add(t.id)
      for(const [i,[name]] of t.calls.entries()){
        if(!ids[i]||normalize(name)===normalize(printed))return false
        if(ids[i]===id){
          if(name!==canonical||ids.lastIndexOf(id)!==i||
            !adjacent.includes(ids[i-1]+'/'+ids[i+1]))return false
          calls++
        }else if(normalize(name)===normalize(canonical))return false
      }
    }
    if(!calls)return false
  }
  return true
}

export function translatedStop(report,q){
  if(q.agency!=='Blekingetrafiken'||report.source!=='archive'||report.board!==null||
    report.pairs.length!==1||report.pairs[0].join('/')!==q.oldDate+'/'+q.newDate||
    report.quality?.versions.join('/')!=='2026-12-12/2026-12-14'||
    report.hashes.join('/')!=='7d306c11d31902fc4a42beff9ca1f2d2e760609dcab0cb612e263b167dcef380/7c9d5aef5a386d7c3e1aaca8949f3db51487b5aacf69b489b866d37cba4f8588'||
    !Object.hasOwn(variants,q.route))return null
  let changed=false
  const updated={...q}
  for(const key of ['from','to']){
    const rule=variants[q.route].find(([name])=>normalize(q[key])===normalize(name))
    if(!rule)continue
    if(!supported(report,q,rule))return null
    updated[key]=rule[1]
    changed=true
  }
  return changed?updated:null
}

export function compare(report,q){
  const first=followUp(report,q)
  const retry=first.answer==='held'&&first.reason==='unknown_stop'?translatedStop(report,q):null
  const second=retry?followUp(report,retry):first
  return {answer:first.answer,reason:first.reason,trial:second.answer,why:second.reason,
    translated:retry?[retry.from,retry.to]:null}
}
