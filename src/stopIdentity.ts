import type { Side } from './report.ts'

type RecordSide = { trip:Side }
type Endpoint = {id:string, name:string, printed:string, variants?:string[]}
type Evidence = {
  route:string, reverse:boolean, from:Endpoint, to:Endpoint,
  confirm:(trips:RecordSide[],reverse:boolean)=>boolean
}
export type IdentityPolicy = 'original-boarding' | 'regional-test' | 'pre-ronneby' | 'pre-direction' | 'pre-west' | 'pre-north' | 'current'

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
    // The local loop calls at the school twice. Do not accept an arbitrary
    // detour just because the last stop before Kvarnen happens to match.
    if (!direct) {
      const school=['740031978','740023356','740031979','740031980','740031981','740004348','740023364']
      const loop=school.concat(school.slice(0,-1).reverse())
      const length=(j-i)*step-4
      if (!matches(i+4*step,'740031978','sturkö skola') ||
          (length!==1 && (length!==loop.length || loop.some((id,k)=>ids[i+(k+4)*step]!==id)))) return false
    }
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
  return registry.filter(r=>r.route===route && (policy!=='original-boarding'||r.route!=='154')).flatMap(rule=>
    (rule.reverse?[false,true]:[false]).map(reverse=>({
      from:reverse?rule.to:rule.from, to:reverse?rule.from:rule.to, reverse, confirm:rule.confirm
    })))
}

export function printedPair(agency:string, route:string, a:string|null, b:string|null) {
  const reviewed=reviewedPairs(agency,route).find(p=>p.from.id===a && p.to.id===b)
  if (reviewed) return {from:reviewed.from.printed,to:reviewed.to.printed}
  const match=[...pairs(agency,route,'current'),...stationPairs(agency,route)].find(p=>p.from.id===a && p.to.id===b)
  return match && {from:match.from.printed,to:match.to.printed}
}

function accepts(stop:Endpoint, name:string) {
  return [stop.printed,stop.name,...(stop.variants??[])].some(label=>normalize(label)===name)
}

// Independently checked stop areas. Do not equate every station with a
// similarly named travel centre. See validation/extension/STOPS.md.
type Station = {id:string, printed:string, names:string[]}
const karlshamn:Station={id:'740000073',printed:'Karlshamns resecentrum',names:['Karlshamn station','Karlshamn Resecentrum']}
const ronneby:Station={id:'740000069',printed:'Ronneby resecentrum',names:['Ronneby station','Ronneby Resecentrum']}
const solvesborg:Station={id:'740000079',printed:'Sölvesborgs resecentrum',names:['Sölvesborg station','Sölvesborg Resecentrum']}
const tingsryd:Station={id:'740000385',printed:'Tingsryd terminal',names:['Tingsryd busstation']}
const pukavik:Station={id:'740032600',printed:'Pukaviks rondell',names:['Pukaviks rondell']}
const bromsebro:Station={id:'740000597',printed:'Brömsebro',names:['Brömsebro E22']}
const holmsjo:Station={id:'740000771',printed:'Holmsjö',names:['Holmsjö station']}
const bygatan:Station={id:'740024914',printed:'Bygatan Tving',names:['Tving Bygatan']}
const stations:{route:string,from:Station,to:Station,reverse:boolean}[]=[
  {route:'120',reverse:false,from:{id:'740000932',printed:'Torsås torg',names:['Torsås torg']},to:bromsebro},
  {route:'120',reverse:false,from:bromsebro,to:{id:'740010723',printed:'Jämjö Parkvägen',names:['Jämjö Parkvägen']}},
  {route:'172',reverse:true,from:holmsjo,to:{id:'740011462',printed:'Spjutsbygd',names:['Spjutsbygd']}},
  {route:'173',reverse:true,from:bygatan,to:{id:'740010377',printed:'Fridlevstad',names:['Fridlevstad']}},
  {route:'350',reverse:true,from:pukavik,to:solvesborg},
  {route:'350',reverse:true,from:karlshamn,to:solvesborg},
  {route:'370',reverse:true,from:tingsryd,to:karlshamn},
  {route:'1',reverse:true,to:karlshamn,
    from:{id:'740000197',printed:'Svängsta centrum',names:['Svängsta centrum']}},
  {route:'2',reverse:true,to:karlshamn,
    from:{id:'740011108',printed:'Mörrum Stationsvägen',names:['Mörrum Stationsvägen']}},
  {route:'600',reverse:false,from:ronneby,
    to:{id:'740020510',printed:'Kungsplan',names:['Karlskrona Kungsplan']}},
  {route:'150',reverse:true,from:ronneby,
    to:{id:'740023372',printed:'Karlskrona centrum',names:['Karlskrona centrum']}},
  {route:'250',reverse:true,from:ronneby,
    to:{id:'740000368',printed:'Bräkne Hoby',names:['Bräkne-Hoby station']}}
]
function stationPairs(agency:string,route:string) {
  if (agency!=='Blekingetrafiken') return []
  return stations.filter(s=>s.route===route).flatMap(s=>s.reverse
    ? [s,{...s,from:s.to,to:s.from,reverse:false}] : [s])
}

// The line 250 school and station have different IDs. Verify every intermediate
// landmark by name and ID on this line and require a single ordered segment.
// Check the editions separately. Departure times never select an identity.
const landmarks:Record<string,Station[]> = {
  '350':[
    {id:'740072712',printed:'Norje Bro',names:['Norje Bro']},
    {id:'740011865',printed:'Ysane kyrka',names:['Ysane kyrka']},
  ],
  '370':[
    {id:'740023564',printed:'Plogvägen',names:['Tingsryd Plogvägen','Plogvägen Tingsryd']},
    {id:'740016971',printed:'Gäddeviksås vägskäl',names:['Gäddeviksås vägskäl']},
    {id:'740000583',printed:'Asarum Storgatan',names:['Asarum Storgatan']},
  ],
  '150':[
    {id:'740024393',printed:'Listerby E22',names:['Listerby E22']},
    {id:'740023351',printed:'Nättraby E22',names:['Nättraby E22']},
    {id:'740001537',printed:'Bergåsa station',names:['Bergåsa station']},
  ],
  '250':[
    {id:'740032212',printed:'Sörby',names:['Sörby']},
    {id:'740032360',printed:'Trofta',names:['Trofta']},
    {id:'740011360',printed:'Sjöarps vsk',names:['Sjöarp vägskäl','Sjöarps vsk']},
  ]
}

// The line 120 shorthand needs the entire southbound through segment, including
// both neighbours of Brömsebro. On 172 the junction is not Spjutsbygd. Its ID
// stayed fixed when its name changed. See validation/north/STOPS.md.
const northernCalls:Record<string,[string,string,...string[]][]> = {
  '120':[
    ['740000932','Torsås torg'], ['740051719','Allfargatan'], ['740051720','Österbrogatan'],
    ['740051769','Lilla Målen'], ['740000572','Bergkvara busstation'], ['740051725','Kärrabo'],
    ['740051726','Skeppevik'], ['740051727','Järnsida'], ['740051728','Södra Kärr'],
    ['740051729','Bröms'], ['740031545','Björkelycke'], [bromsebro.id,bromsebro.names[0]],
    ['740031907','Björkedal'], ['740031906','Milastensvägen'], ['740001062','Fågelmara'],
    ['740031901','Enkullen'], ['740031900','Törnåkra'], ['740031899','Käxelåkra'],
    ['740031898','N Binga'], ['740031897','Ekerydsvägen'], ['740010723','Jämjö Parkvägen'],
  ],
  '172':[
    [holmsjo.id,holmsjo.names[0]], ['740032048','Brödlösevägen'], ['740032047','Sillhövda kyrka'],
    ['740032045','Sillhövda'], ['740032044','Nävrasjö'], ['740032043','Staffansbygd'],
    ['740011168','Nävragöl'], ['740032039','Strandvägen'], ['740032038','Kvarnagårdsvägen'],
    ['740032037','Strandhem'], ['740032036','Kuleryd'], ['740032035','Tvingelshed'],
    ['740032034','Rydsvägen'], ['740023361','Spjutsbygd väg 28','Spjutsbygds vsk'],
    ['740032033','Skogsvägen'], ['740011462','Spjutsbygd'],
  ],
  // Line 173 has a separate Tving stop next to Tving Bygatan. The variant
  // via Tving skola cannot establish the pair. See validation/fresh/STOPS.md.
  '173':[
    [bygatan.id,bygatan.names[0]], ['740011676','Tving'], ['740032070','Byasjövägen'],
    ['740032069','Berg'], ['740032068','Bråstorp'], ['740032067','Bröstorp'],
    ['740032066','Höryda'], ['740032065','Smedjetorpsvägen'], ['740010377','Fridlevstad'],
  ],
}

function northernWitness(trips:RecordSide[],route:string,from:string) {
  const calls=northernCalls[route]
  if (!calls.every(([id,...names])=>stationName(trips,{id,printed:names[0],names}))) return false
  const step=route!=='120' && from!==calls[0][0] ? -1 : 1
  return trips.some(({trip})=>{
    const start=sole(trip,calls[0][0])
    return start>=0 && calls.every(([id],i)=>{
      const position=start+i*step
      return position>=0 && sole(trip,id)===position
    })
  })
}

function stationWitness(trips:RecordSide[],route:string,from:string,to:string) {
  if (Object.hasOwn(northernCalls,route)) return northernWitness(trips,route,from)
  const via=route==='350' && (from===karlshamn.id || to===karlshamn.id)
    ? [pukavik,...landmarks[route]] : landmarks[route]
  if (via && !via.every(s=>stationName(trips,s))) return false
  return trips.some(({trip})=>{
    const a=sole(trip,from), b=sole(trip,to)
    if (a<0 || b<=a) return false
    if (via) {
      const positions=via.map(s=>sole(trip,s.id))
      const reverse=route==='350'?from===solvesborg.id:route==='370'?from!==tingsryd.id:from!==ronneby.id
      if (reverse) positions.reverse()
      return positions.every((i,k)=>i>(k ? positions[k-1] : a) && i<b)
    }
    const ids=trip.stopIds!.slice(a,b+1)
    if (from===karlshamn.id) ids.reverse()
    const tail=(chain:string[])=>chain.length<=ids.length &&
      chain.every((id,i)=>ids[ids.length-chain.length+i]===id && sole(trip,id)>=0)
    if (route==='1') return ids.indexOf('740000583')>0 && ids.indexOf('740000583')<ids.length-5 &&
      tail(['740010755','740032452','740032451','740032590','740000073'])
    if (route==='2') return (from===karlshamn.id
      ? ids[1]==='740011107' && ids[2]==='740017979' && ids[3]==='740011106'
      : ids[1]==='740011106') &&
      (tail(['740032590','740000073']) ||
        tail(['740032450','740032449','740040991','740032587','740032547','740032558','740040918','740000073']))
    return route==='600' && ids.length===8 && tail(['740000069','740032277','740024393','740023351','740032087',
      '740024915','740001537','740020510'])
  })
}

function stationName(trips:RecordSide[],s:Station) {
  const names = s.names.filter(name=>identity(trips,normalize(name))!==null)
  if (names.length!==1 || identity(trips,normalize(names[0]))!==s.id) return
  const literal=identity(trips,normalize(s.printed))
  if (literal===null || literal===s.id) return names[0]
}

// Only these ordered pairs from the seven-line test use the new readings.
// The reverse school service on 320 is asymmetric. On 630 the two consecutive
// Kylinge calls have separate IDs, even when their clocks agree. Evidence and
// operator references are in validation/independent/STOPS.md.
const stop=(id:string,name:string,printed=name):Endpoint=>({id,name,printed})
const vilboken=stop('740032879','Norra Vilboken')
const jamshog=stop('740000488','Jämshög Bygatan','Jämshög')
const kylinge=stop('740010864','Kylinge väg 121','Kylinge')
const roundabout=stop(pukavik.id,pukavik.printed)
const olofstromToPukavik=[
  stop('740011176','Olofström Resecentrum'),stop('740032789','Läkarstationen Olofström'),
  stop('740032788','Ekhagsvägen'),stop('740032787','Hantverkshuset'),stop('740032786','Oredslund östra'),
  stop('740032785','Agrasjö'),stop('740032880','Traktorvägen'),stop('740032882','Kyrkovägen'),
  jamshog,stop('740032779','Höjdaliden'),stop('740032780','Skrivarehagen'),stop('740011290','Röan'),
  stop('740032781','S Röan'),stop('740010468','Gränum Stationsvägen'),stop('740010130','Boa'),
  stop('740032688','Värhult'),kylinge,stop('740032687','S Kylinge'),stop('740032686','Målen'),
  stop('740032685','V Sandbäck'),stop('740032684','Ö Sandbäck'),roundabout,
]
const vilbokenToPukavik=[
  vilboken,stop('740032874','IUC'),stop('740032790','V Storgatan'),stop('740032875','Volvo huvudkontoret'),
  stop('740032772','Gamla torg'),stop('740032771','Aniara'),...olofstromToPukavik,
]
const skogsborg=stop('740032561','Skogsborg')
const skogsborgToKopprarp=[
  skogsborg,stop('740032562','Kolleviksvägen'),stop('740032563','Stockholmsledet'),
  stop('740032564','Västra Dala'),stop('740032565','Östra Dala'),stop('740032566','Tokaryd'),
  stop('740032567','Aplakärr'),stop('740032568','Kopprarp'),
]
const school=stop('740010648','Hällaryd skola')
const junction=stop('740010649','Hällaryd vägskäl','Hällaryd vsk')
const careHome=stop('740032569','Åldersdomshemmet')
const church=stop('740011894','Åryd kyrka','Åryds kyrka')
const trensumToSportsGround=[
  stop('740011658','Trensum'),stop('740032570','Galgabacken'),stop('740032571','Korsliden'),
  stop('740032572','Genvägen'),church,stop('740032573','Idrottsplatsen'),
]
const towardsChurch=[junction,school,careHome,junction,...trensumToSportsGround]
const towardsSchool=[...trensumToSportsGround].reverse().concat(school,careHome,junction)

type Segment = {calls:Endpoint[], initial?:boolean, final?:boolean}
function variants(route:string,from:Endpoint,to:Endpoint,forward:Segment[],backward:Segment[]) {
  return [{route,from,to,forward,backward},{route,from:to,to:from,forward:backward,backward:forward}]
}
function directions(route:string,from:Endpoint,to:Endpoint,forward:Endpoint[],backward=[...forward].reverse()) {
  return variants(route,from,to,[{calls:forward}],[{calls:backward}])
}

// Sölvesborg. These three printed names are specific to their line and
// counterpart. See validation/holdout26/STOPS.md for both operator directions
// and the separate stop IDs at the pier, the southern stop and the junction.
const harbour=stop('740001257','Nogersund hamn','Nogersunds hamn')
const hanohus=stop('740032616','Hanöhus')
const shore=[stop('740032712','Rökerivägen'),stop('740032640','Bygdegården'),stop('740032639','Strandvallen')]
const fromHarbour=[harbour,...shore,stop('740032638','Skogshagen'),stop('740032617','Havsbadet'),hanohus]
const toHarbour=[...fromHarbour].reverse()
// The two continuing trips turn at the harbour. Only the three intervening
// calls recur, and only in this order on the onward branch to Hörvik.
const toHorvik=[...toHarbour,...shore,stop('740032622','Listershuvud'),stop('740032623','Markasträtet'),
  stop('740032624','Hörviks skola'),stop('740010694','Hörvik hamn')]
const furulund=stop('740032695','Furulundsgymnasiet')
const nicolaigatan=stop('740072029','Nicolaigatan')
const centre=stop(solvesborg.id,'Sölvesborg Resecentrum',solvesborg.printed)
const hasttorget=stop('740032646','Hästtorget')
const cirkus=stop('740037259','Cirkusplatsen')
const skanevagen=stop('740072914','Skånevägen')
const south=stop('740078426','Södra Kämpaslätten')
const north=stop('740078425','Norra Kämpaslätten Sölvesborg','Norra Kämpaslätten')
const istaby=stop('740010708','Istaby')
const ljungaviken=stop('740059489','Sölvesborg Ljungaviken','Ljungaviken')
const viaLjungaviken=[istaby,stop('740032613','Hjärthalla'),stop('740032612','Mörby'),stop('740032611','Mörby Backe'),
  stop('740032709','Siretorp'),ljungaviken,stop('740059473','Sölve')]
const solvesborgPairs=[
  ...variants('2',harbour,hanohus,[{calls:fromHarbour,initial:true}],
    [{calls:toHarbour,final:true},{calls:toHorvik,final:true}]),
  ...variants('3',furulund,north,
    [{calls:[furulund,nicolaigatan,centre,cirkus,skanevagen,south,north],final:true}],
    [{calls:[north,south,skanevagen,stop('740032697','Bokelundskolan'),cirkus,hasttorget,
      centre,hasttorget,nicolaigatan,furulund],initial:true}]),
  ...directions('433',istaby,ljungaviken,viaLjungaviken),
]
const reviewed=[
  ...directions('630',vilboken,jamshog,vilbokenToPukavik),
  ...directions('630',vilboken,kylinge,vilbokenToPukavik),
  ...directions('630',jamshog,kylinge,olofstromToPukavik),
  ...directions('630',kylinge,roundabout,olofstromToPukavik),
  ...directions('630',jamshog,roundabout,olofstromToPukavik),
  ...directions('320',school,church,towardsChurch,towardsSchool),
  ...directions('320',skogsborg,church,[...skogsborgToKopprarp,...towardsChurch],
    [...towardsSchool,...[...skogsborgToKopprarp].reverse()]),
  ...solvesborgPairs,
]
function reviewedPairs(agency:string,route:string) {
  return agency==='Blekingetrafiken'?reviewed.filter(p=>p.route===route):[]
}

function reviewedWitness(trips:RecordSide[],pair:typeof reviewed[number]) {
  const labels=new Map<string,string>()
  const names=new Map<string,string>()
  // An intermediate call may appear on just one direction or one branch.
  // Guard its name and ID even on trips that cannot serve as witnesses.
  for (const path of [...pair.forward,...pair.backward]) for (const s of path.calls) {
    labels.set(normalize(s.printed),s.id)
    labels.set(normalize(s.name),s.id)
    names.set(s.id,s.name)
  }
  const seen=new Set<string>()
  // On these three corridors every dated trip serving either endpoint
  // serves both. A substituted nearby stop must invalidate the mapping
  // even when a different trip still carries the original pair.
  const requireBoth=solvesborgPairs.includes(pair)
  let eligible=false
  for (const {trip} of trips) {
    const ids=trip.stopIds
    if (!ids || ids.length!==trip.calls.length || trip.agency!=='Blekingetrafiken' ||
        !trip.id || seen.has(trip.id)) return false
    seen.add(trip.id)
    // A competing printed or canonical name on any trip invalidates this
    // reading, including calls on short turns and in the opposite direction.
    for (const [i,[name]] of trip.calls.entries()) {
      const expected=labels.get(normalize(name))
      if (expected && expected!==ids[i]) return false
      if (names.has(ids[i]) && names.get(ids[i])!==name) return false
    }
    const a=sole(trip,pair.from.id), b=sole(trip,pair.to.id)
    if (a===-2 || b===-2 || (requireBoth && (a<0)!==(b<0))) return false
    if (a<0 || b<0) continue
    // No joining partial trips. Require every trip carrying both endpoints
    // to show the full segment, including the exact visit count at the junction.
    const paths=a<b?pair.forward:pair.backward
    if (!paths.some(({calls,initial,final})=>{
      const start=ids.indexOf(calls[0].id)
      const end=start+calls.length
      return start>=0 && (!initial || start===0) && (!final || end===ids.length) &&
        calls.every((s,i)=>ids[start+i]===s.id) &&
        !ids.some((id,i)=>names.has(id) && (i<start || i>=end))
    })) return false
    const origin=trip.calls[a], destination=trip.calls[b]
    if (a<b && origin[3] && origin[5] && destination[4] && destination[5]) eligible=true
  }
  return eligible
}

export function resolveStops(before:RecordSide[],after:RecordSide[],agency:string,route:string,
  from:string,to:string,policy:IdentityPolicy) {
  const ids:{originId:string|null,destinationId:string|null,mapping:string|null} =
    {originId:null,destinationId:null,mapping:null}
  if (policy==='current') {
    const pair=reviewedPairs(agency,route).find(p=>accepts(p.from,from) && accepts(p.to,to))
    if (pair) {
      if (!reviewedWitness(before,pair) || !reviewedWitness(after,pair))
        return {ids,issue:'identity' as const}
      const literal=from===normalize(pair.from.name) && to===normalize(pair.to.name)
      return {ids:{originId:pair.from.id,destinationId:pair.to.id,
        mapping:literal?null:pair.from.name+' → '+pair.to.name},issue:null}
    }
  }
  const northern=Object.hasOwn(northernCalls,route)
  const newRoutes=northern || route==='350' || route==='370'
  if (policy==='current' || (!northern && policy==='pre-north') ||
      (!newRoutes && (policy==='pre-direction' || policy==='pre-west' ||
      (policy==='pre-ronneby' && !landmarks[route])))) {
    const acceptsStation=(s:Station,n:string)=>[s.printed,...s.names].some(label=>normalize(label)===n)
    const pair=stationPairs(agency,route).find(p=>acceptsStation(p.from,from) && acceptsStation(p.to,to))
    // A literal copy of the printed shorthand may be a competing stop in
    // both editions. It cannot displace the documented station identifier.
    // A competing station name or a reused platform ID invalidates a proposed
    // alias, even if a different spelling happens to match the printed label.
    if (pair && newRoutes && [before,after].some(trips=>[pair.from,pair.to].some(s=>
      [s.printed,...s.names].some(label=>{
        const found=identity(trips,normalize(label))
        return found!==null && found!==s.id
      })))) return {ids,issue:'identity' as const}
    if (pair && landmarks[route] && [before,after].some(trips=>
      [pair.from,pair.to].some((s,i)=>{
        const found=identity(trips,i?to:from)
        return found!==null && found!==s.id
      }))) return {ids,issue:'identity' as const}
    if (pair && [before,after].some(trips=>!identity(trips,from)||!identity(trips,to))) {
      const groups=[before,after]
      const mapped=groups.map(trips=>[stationName(trips,pair.from),stationName(trips,pair.to)])
      if (mapped.every(names=>names.every(Boolean)) &&
          groups.every(trips=>stationWitness(trips,route,pair.from.id,pair.to.id))) {
        const describe=(index:number)=>[...new Set(mapped.map(row=>row[index]))].join(' / ')
        return {ids:{originId:pair.from.id,destinationId:pair.to.id,
          mapping:describe(0)+' → '+describe(1)},issue:null}
      }
      return {ids,issue:'identity' as const}
    }
  }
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
