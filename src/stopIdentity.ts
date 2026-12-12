import type { Side } from './report.ts'

type RecordSide = { trip:Side }
type Endpoint = {id:string, name:string, printed:string, variants?:string[]}
type Evidence = {
  route:string, reverse:boolean, from:Endpoint, to:Endpoint,
  confirm:(trips:RecordSide[],reverse:boolean)=>boolean
}
export type IdentityPolicy = 'original-boarding' | 'current'

export const normalize = (s:string) => s.normalize('NFC').trim().replace(/\s+/gu,' ').toLowerCase()


// Publication-specific names require corroborating IDs and ordered calls in
// each source, independent of any departure time. See LINE5.md and LINE123.md.
function dalby(trips:RecordSide[]) {
  return trips.some(({trip:t})=>t.calls.some(([name],i)=>
    normalize(name)==='nättraby dalby' && t.stopIds?.[i]==='740011165' &&
    t.stopIds[i+1]==='740025541' && normalize(t.calls[i+1][0])==='nättraby kyrka' &&
    t.stopIds.indexOf('740023372',i+2)>=0))
}

function kvarnen(trips:RecordSide[], reverse:boolean) {
  // Orient the evidence in the Sanda to Kvarnen direction. Some journeys
  // continue round a loop via Sturkö skola and some skip Bredavik brygga.
  return trips.some(({trip})=>{
    const ids=trip.stopIds!
    const step=reverse?-1:1
    const i=sole(trip,'740031984'), j=sole(trip,'740000469')
    if (i<0 || j<0 || (j-i)*step<4) return false
    const matches=(k:number,id:string,name:string)=>ids[k]===id && normalize(trip.calls[k][0])===name
    const direct=(j-i)*step===4
    return matches(i,'740031984','sanda') &&
      matches(i+step,'740031983','tockatorp') &&
      matches(i+2*step,'740031982','sturköhallen') &&
      matches(i+3*step,'740031977','hålan') &&
      (direct || matches(j-step,'740031978','sturkö skola')) &&
      matches(j,'740000469','sturkö kvarnen') &&
      (matches(j+step,'740031976','bredavik') || matches(j+step,'740072446','bredavik brygga'))
  })
}

// A public name must map to one raw stop identifier in each file and back again.
function identity(trips:RecordSide[], name:string) {
  let id:string|null=null
  for (const {trip} of trips) {
    for (const [i,c] of trip.calls.entries()) {
      if (normalize(c[0])!==name) continue
      const next = trip.stopIds?.[i]
      if (!next || (id && next!==id)) return false
      id = next
    }
  }
  if (id && trips.some(({trip:t})=>t.calls.some(([n],i)=>t.stopIds?.[i]===id && normalize(n)!==name))) return false
  return id
}

export const sole = (trip:Side,id:string) => {
  const pos = trip.stopIds!.indexOf(id)
  return pos===trip.stopIds!.lastIndexOf(id) ? pos : -2
}

// The ferry stop Hasslö Horn (740072529) is a different place. Require
// the whole church-to-Näsvägen bus sequence on a single journey on each date.
const hasslo = [
  ['740010554','Hasslö Horn kyrka'], ['740023345','Hasslö'],
  ['740000017','Hasslö Fabian Månsons väg'], ['740032116','Tångenvägen'],
  ['740010555','Hasslö Hallarna'], ['740024855','Hasslö Näsvägen']
]
function horn(trips:RecordSide[],reverse:boolean) {
  const step = reverse ? -1 : 1
  return trips.some(({trip})=>{
    const start = sole(trip,hasslo[0][0])
    return start>=0 && hasslo.every(([id,name],i)=>{
      const k=start+i*step
      return k>=0 && trip.stopIds![k]===id && sole(trip,id)===k && normalize(trip.calls[k][0])===normalize(name)
    })
  })
}

// No missing name is inferred by suffix, nearest point or matching time.
// Each shorthand has a precise operator, line, ordered counterpart and witness.
const registry:Evidence[] = [
  {route:'5',reverse:false,confirm:dalby,
    from:{id:'740011165',name:'Nättraby Dalby',printed:'Dalby'},
    to:{id:'740023372',name:'Karlskrona centrum',printed:'Karlskrona centrum'}},
  {route:'123',reverse:true,confirm:kvarnen,
    from:{id:'740031984',name:'Sanda',printed:'Sanda'},
    to:{id:'740000469',name:'Sturkö Kvarnen',printed:'Kvarnen'}},
  {route:'154',reverse:true,confirm:horn,
    from:{id:hasslo[0][0],name:hasslo[0][1],printed:'Horn',variants:['Horn (Kyrkan)']},
    to:{id:hasslo[5][0],name:hasslo[5][1],printed:'Näsvägen'}},
]

function pairs(agency:string,route:string,policy:IdentityPolicy) {
  if (agency!=='Blekingetrafiken') return []
  return registry.filter(r=>r.route===route && (policy==='current'||r.route!=='154')).flatMap(rule=>
    (rule.reverse?[false,true]:[false]).map(reverse=>({
      from:reverse?rule.to:rule.from, to:reverse?rule.from:rule.to, reverse, confirm:rule.confirm
    })))
}

export function printedPair(agency:string, route:string, a:string|null, b:string|null) {
  const match=pairs(agency,route,'current').find(p=>p.from.id===a && p.to.id===b)
  return match && {from:match.from.printed,to:match.to.printed}
}

function accepts(stop:Endpoint, name:string) {
  return [stop.printed,stop.name,...(stop.variants??[])].some(label=>normalize(label)===name)
}

export function resolveStops(before:RecordSide[],after:RecordSide[],agency:string,route:string,
  from:string,to:string,policy:IdentityPolicy) {
  const ids:{originId:string|null,destinationId:string|null,mapping:string|null} =
    {originId:null,destinationId:null,mapping:null}
  const target=pairs(agency,route,policy).find(rule=>{
    if (!accepts(rule.from,from) || !accepts(rule.to,to)) return false
    const short = [rule.from,rule.to].filter((s,i)=>normalize(s.name)!==[from,to][i])
    return short.length>0 && [before,after].every(trips=>
      short.every(stop=>[stop.printed,...(stop.variants??[])].every(label=>identity(trips,normalize(label))===null)) &&
      rule.confirm(trips,rule.reverse))
  })
  if (target) {
    ids.mapping=[target.from,target.to].filter((s,i)=>normalize(s.name)!==[from,to][i]).map(s=>s.name).join(' → ')
    from=normalize(target.from.name)
    to=normalize(target.to.name)
  }
  for (const field of ['originId','destinationId'] as const) {
    const name=field==='originId'?from:to
    const left=identity(before,name), right=identity(after,name)
    if (left===null || right===null) return {ids,issue:'unknown_stop' as const}
    if (!left || left!==right) return {ids,issue:'identity' as const}
    ids[field]=left
  }
  if (ids.originId===ids.destinationId ||
      (target && (target.from.id!==ids.originId || target.to.id!==ids.destinationId))) {
    return {ids,issue:'identity' as const}
  }
  return {ids,issue:null}
}
