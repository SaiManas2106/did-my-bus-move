import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {parseReport} from '../src/report.ts'
import {normalize,printedPair,resolveStops} from '../src/stopIdentity.ts'

const agency='Blekingetrafiken'
const json=path=>JSON.parse(readFileSync(new URL('../'+path+'.json',import.meta.url),'utf8'))
const original=json('validation/holdout26/result')
// The unit suite runs before the app build on a clean checkout. Recreate
// each dated line from both tracked extracts, including all towns.
function lineReport(days,line){
  const raw=execFileSync('python',['-X','utf8','-c',`
import json, sys
from datetime import date
from pathlib import Path
from engine.report import compare_feeds
root=Path('validation/holdout26/fixtures')
pair=tuple(date.fromisoformat(d) for d in sys.argv[1:3])
print(json.dumps(compare_feeds(root/'blekinge-20261125.zip',root/'blekinge-20261209.zip',
    [pair],routes={sys.argv[3]},agency='Blekingetrafiken')))
`,...days,line],{cwd:new URL('../',import.meta.url),encoding:'utf8',maxBuffer:8*1024*1024})
  return parseReport(JSON.parse(raw))
}
const reversed=rows=>[...rows].reverse()
const blocked={issue:'identity',ids:{originId:null,destinationId:null,mapping:null}}

// Independently transcribed stop IDs. One segment per direction, except the
// harbour return which has an exact terminal and an exact continuing variant.
const shore='001257 032712 032640 032639 032638 032617 032616'
const reverse=path=>reversed(path.split(' ')).join(' ')
const viaIstaby='010708 032613 032612 032611 032709 059489 059473'
const corridors=[
  {group:original.holdoutWeekday,line:'2',
    a:['Nogersunds hamn','740001257','Nogersund hamn'],b:['Hanöhus','740032616','Hanöhus'],
    paths:[[shore],[reverse(shore),reverse(shore)+' 032712 032640 032639 032622 032623 032624 010694']],
    counts:[[[15],[14,2]],[[15],[14,2]]],nearby:['740080021','Nogersund Brygga']},
  {group:original.holdoutEve,line:'3',
    a:['Furulundsgymnasiet','740032695','Furulundsgymnasiet'],
    b:['Norra Kämpaslätten','740078425','Norra Kämpaslätten Sölvesborg'],
    paths:[['032695 072029 000079 037259 072914 078426 078425'],
      ['078425 078426 072914 032697 037259 032646 000079 032646 072029 032695']],
    counts:[[[5],[5]],[[4],[4]]],nearby:['740078426','Södra Kämpaslätten']},
  {group:original.holdoutControl,line:'433',
    a:['Istaby','740010708','Istaby'],b:['Ljungaviken','740059489','Sölvesborg Ljungaviken'],
    paths:[[viaIstaby],[reverse(viaIstaby)]],counts:[[[3],[3]],[[3],[3]]],
    nearby:['740026078','Mjällby Ljunga vsk']},
]

// Strip all times, trip pairing, headings and destinations before testing the
// identity evidence. Preserve the published pickup, drop-off and exactness flags.
function callsFor(report,route,key){
  return report.rows.filter(row=>row.route===route && row[key]).map(row=>{
    const {agency,id,stopIds,calls}=row[key]
    return {trip:{agency,id,stopIds,calls:calls.map(([name,,,pickup,dropoff,exact])=>
      [name,null,null,pickup,dropoff,exact])}}
  })
}
const segment=(trip,i,end)=>({...trip,stopIds:trip.stopIds.slice(i,end),calls:trip.calls.slice(i,end)})
const extra=(id,name)=>({trip:{id:'other',agency,stopIds:[id],calls:[[name,null,null,true,true,true]]}})

for(const {group,line,a,b,paths,counts,nearby} of corridors){
  const questions=group.cases.filter(c=>c.reason==='unknown_stop' && c.route===line)
  const report=lineReport(group.dates,line)
  const dates=['before','after'].map(key=>callsFor(report,line,key))
  const alias=a[0]===a[2]?b:a
  const outside=line==='3'?['Hjortakrokskolan','740032694']:['Mjällby centrum','740000588']
  test(line+' restricts the printed reading to its verified counterpart',()=>{
    for(const [first,last] of [[alias,outside],[outside,alias]]){
      assert.equal(printedPair(agency,line,first[1],last[1]),undefined)
      const identity=resolveStops(...dates,agency,line,normalize(first[0]),normalize(last[0]),'current')
      assert.equal(identity.issue,'unknown_stop')
      assert.equal(identity.ids.mapping,null)
    }
  })
  for(const [direction,[start,end]] of [[a,b],[b,a]].entries()){
    const [from,originId,rawFrom]=start, [to,destinationId,rawTo]=end
    const heading=line+' · '+from+' → '+to
    const expected={issue:null,ids:{originId,destinationId,mapping:rawFrom+' → '+rawTo}}
    const canonical={issue:null,ids:{originId,destinationId,mapping:null}}
    function check(left,right,options={}){
      return resolveStops(left,right,options.agency??agency,options.line??line,
        normalize(options.from??from),normalize(options.to??to),options.policy??'current')
    }

    test(heading+' identifies every printed question and canonical query on both dates',()=>{
      const selected=questions.filter(c=>c.from===from && c.to===to)
      assert.equal(selected.length,counts[0][direction].reduce((x,y)=>x+y))
      for(const c of selected){
        assert.deepEqual(check(...dates,c),expected,c.id)
        assert.deepEqual(printedPair(agency,line,originId,destinationId),{from:c.from,to:c.to})
      }
      assert.deepEqual(check(...dates,{from:rawFrom,to:rawTo}),canonical)
      assert.deepEqual(check(...dates.map(reversed),{from:' '+from.toUpperCase().normalize('NFD')+'  ',to:to.toLowerCase()}),expected)
      for(const policy of ['original-boarding','regional-test','pre-ronneby','pre-direction','pre-west','pre-north']){
        assert.equal(check(...dates,{policy}).issue,'unknown_stop')
      }
      for(const options of [{agency:'Other'},{agency:'blekingetrafiken'},{line:'0'+line},
        {from:from+' centrum'},{to:to.slice(0,-1)}]){
        assert.equal(check(...dates,options).issue,'unknown_stop')
      }
      assert.equal(printedPair('Other',line,originId,destinationId),undefined)
      assert.equal(printedPair(agency,'0'+line,originId,destinationId),undefined)
      assert.equal(printedPair(agency,line,originId===alias[1]?nearby[0]:originId,
        destinationId===alias[1]?nearby[0]:destinationId),undefined)
    })

    for(const [variant,path] of paths[direction].entries()){
      const ids=path.split(' ').map(code=>'740'+code)
      const candidates=dates.map(records=>records.flatMap(({trip})=>{
        const i=trip.stopIds.indexOf(ids[0]),end=i+ids.length
        if(i<0 || !ids.every((id,k)=>trip.stopIds[i+k]===id))return []
        if(line==='2' && direction===1 && end!==trip.stopIds.length)return []
        return [{trip:segment(trip,i,end)}]
      }))
      const [old,updated]=candidates
      test(heading+' variant '+(variant+1)+' requires each named call, visit count and permitted direction',()=>{
        for(const [i,examples] of candidates.entries()){
          assert.equal(examples.length,counts[i][direction][variant])
          assert.deepEqual(check(examples,examples),expected)
        }
        const valid=old[0]
        const deny=rows=>{
          for(const [left,right] of [[rows,updated],[old,rows]]){
            assert.deepEqual(check(left,right),blocked)
            assert.deepEqual(check(left,right,{from:rawFrom,to:rawTo}),blocked)
          }
        }
        deny([])
        deny([valid,valid])
        for(const field of ['id','stopIds','agency']){
          const invalid=structuredClone(valid)
          delete invalid.trip[field]
          deny([invalid])
        }
        const opposite=dates[0].filter(({trip:t})=>t.stopIds.includes(originId) &&
          t.stopIds.indexOf(destinationId)<t.stopIds.indexOf(originId))
        assert.ok(opposite.length)
        deny(opposite)
        // Split between the two endpoints. Cutting at the harbour would
        // leave a completely valid ordinary return, even on the long branch.
        const cut=Math.floor((ids.indexOf(originId)+ids.indexOf(destinationId))/2)
        deny([{trip:segment(valid.trip,0,cut)},{trip:{...segment(valid.trip,cut),id:'other'}}])
        for(const [id,flag] of [[originId,3],[originId,5],[destinationId,4],[destinationId,5]]){
          const invalid=structuredClone(valid)
          invalid.trip.calls[ids.indexOf(id)][flag]=false
          deny([invalid,...opposite])
        }
        // A second good trip cannot mask a substituted stop or a competing
        // literal on a short turn. Perturb each archive independently.
        function alter(change){
          const other=structuredClone(valid)
          other.trip.id='changed'
          change(other.trip.stopIds,other.trip.calls)
          deny([valid,other])
        }
        for(const [i,id] of ids.entries()){
          const name=valid.trip.calls[i][0]
          alter((codes,calls)=>{codes.splice(i,1);calls.splice(i,1)})
          alter((codes,calls)=>{codes.splice(i,0,id);calls.splice(i,0,calls[i])})
          alter(codes=>{codes[i]='740999999'})
          alter((_,calls)=>{calls[i][0]=name.toLowerCase()})
          deny([valid,extra('740999999',name.toUpperCase())])
          deny([valid,extra(id,'Competing name')])
        }
        alter((codes,calls)=>{
          codes.splice(cut,2,codes[cut+1],codes[cut])
          calls.splice(cut,2,calls[cut+1],calls[cut])
        })
        alter((codes,calls)=>{
          const i=ids.indexOf(alias[1])
          codes[i]=nearby[0]
          calls[i][0]=nearby[1]
        })
        const collision=[valid,extra('740999999',alias[0])]
        deny(collision)
        assert.deepEqual(check(collision,collision),blocked)
        if(line!=='433'){
          const atStart=ids[0]===alias[1]
          alter((codes,calls)=>{
            const i=atStart?0:codes.length
            codes.splice(i,0,'740999999')
            calls.splice(i,0,['Unexpected continuation',null,null,true,true,true])
          })
        }
      })
    }
  }
}
