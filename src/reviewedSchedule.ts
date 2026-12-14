import type {BoardingQuery} from './boarding.ts'
import type {Side, ScheduleReport} from './report.ts'
import {normalize,sole} from './stopIdentity.ts'
import {readHolidayReport} from './holidayStudy.ts'
import hashes from '../validation/readiness/public.sha256.json' with {type:'json'}
import direct from '../validation/holiday26/directCalls.json' with {type:'json'}

// This separate, read-only timetable check cannot make a saved journey quiet,
// suggest a replacement or create a passenger warning. Only the exact reviewed
// report bytes can be used, never a caller's claim about a report's hashes.
export type Corridor='regional'|'ronneby'|'karlshamn'
export type ForwardGroup='weekend'|'holiday'|'control'
export function comparison(route:string){
  const files={'3':'forwardweekend','6':'forwardholiday','630':'unseen630'}
  if(!Object.hasOwn(files,route))throw Error('Unknown route')
  return 'comparisons/'+files[route as keyof typeof files]+'.json'
}
export async function readUnseen(response:Response,route:string){
  return readHolidayReport(response,hashes[comparison(route) as keyof typeof hashes])
}
export async function readForwardReport(response:Response,group:ForwardGroup){
  if(!['weekend','holiday','control'].includes(group))throw Error('Unknown group')
  const name=('comparisons/forward'+group+'.json') as keyof typeof hashes
  return readHolidayReport(response,hashes[name])
}
export async function readDatedReport(response:Response,group:Corridor) {
  const name=('comparisons/holiday'+group+'.json') as keyof typeof hashes
  if(!Object.hasOwn(hashes,name))throw Error('Unknown archive')
  return readHolidayReport(response,hashes[name])
}

type Point=readonly [id:string,name:string,alias?:string]
const regional:Point[]=[
  ['740000488','Jämshög Bygatan','Jämshög'],['740023393','Näsum Genvägen'],
  ['740014612','Bromölla Axeltorp','Axeltorp'],['740000141','Bromölla station'],
]
const ronneby:Point[]=[
  ['740032204','Ronneby Fanjunkarevägen','Fanjunkarevägen'],['740000104','Kallinge torg'],
]
const karlshamn:Point[]=[['740000583','Asarum Storgatan'],['740000197','Svängsta centrum']]
const scopes={
  regional:{stops:regional,agency:'Skånetrafiken',route:'561',oldDate:'2026-12-18',newDate:'2026-12-25'},
  ronneby:{stops:ronneby,agency:'Blekingetrafiken',route:'1',oldDate:'2026-12-12',newDate:'2026-12-26'},
  karlshamn:{stops:karlshamn,agency:'Blekingetrafiken',route:'1',oldDate:'2026-12-19',newDate:'2026-12-26'},
}

type Ride={departure:number,arrival:number,trip:string,start:string,end:string,continuation?:string,via?:number}
type Evidence='signal'|'estimated'|'zeroTransfers'|'airportConflict'|'shortTurn'
export type ScheduleFinding={
  status:'same'|'changed'|'disputed', evidence:Evidence, originId:string,destinationId:string,
  old:Ride,match:Ride|null,passengerAlert:false
}
const minute=(value:number|null):value is number=>value!==null&&Number.isInteger(value)&&value>=0&&value%60===0
const seconds=(s:string)=>Number(s.slice(0,2))*3600+Number(s.slice(3))*60
function position(stops:Point[],s:string){
  return stops.findIndex(([,name,alias])=>[normalize(name),normalize(alias??name)].includes(normalize(s)))
}

function records(file:ScheduleReport,group:Corridor,side:'before'|'after'){
  const scope=scopes[group]
  const trips:Side[]=[]
  for(const row of file.rows){
    const t=row[side]
    if(!t||row.route!==scope.route||t.agency!==scope.agency)continue
    if(!t.stopIds||row.oldDate!==scope.oldDate||row.newDate!==scope.newDate)throw Error('Incomplete route')
    let relevant=false
    for(const [i,call] of t.calls.entries()){
      const id=t.stopIds[i], name=call[0]
      const byId=scope.stops.findIndex(([key])=>key===id)
      if(byId!==position(scope.stops,name)||byId>=0&&name!==scope.stops[byId][1])throw Error('Unstable stop')
      if(byId>=0)relevant=true
    }
    if(relevant)trips.push(t)
  }
  if(new Set(trips.map(t=>t.id)).size!==trips.length)throw Error('Duplicate trip')
  return trips
}

// Count each scheduled minute over the whole day, in one direction only.
// A trip already past the destination (including a simultaneous opposite
// departure) cannot establish that the directed journey remains available.
function departures(trips:Side[],from:string,to:string){
  const found=new Map<number,Ride>()
  for(const t of trips){
    const i=sole(t,from),j=sole(t,to)
    if(i===-2||j===-2)throw Error('Repeated call')
    if(i<0||j<=i)continue
    const a=t.calls[i],b=t.calls[j],dep=a[2],arr=b[1]
    if(!a[3]||!b[4]||!a[5]||!b[5]||!minute(dep)||!minute(arr)||dep>=arr||found.has(dep))
      throw Error('Ambiguous segment')
    found.set(dep,{departure:dep,arrival:arr,trip:t.id,start:t.stopIds![0],end:t.stopIds!.at(-1)!})
  }
  return found
}

// Timed endpoints come from individual zero-transfer itineraries, never a
// printed answer or a target case ID. The source observations have overlaps.
// Each distinct itinerary needs one matching chain of complete stop records.
const path=['740000583','740032455','740032456','740011313','740032457','740032458',
  '740010486','740032459','740032460','740032461','740032468']
function joined(trips:Side[],date:keyof typeof direct){
  const found=new Map<number,Ride>()
  const used=new Set<string>()
  for(const [departure,[boundary,arrival]] of Object.entries(direct[date])){
    const dep=seconds(departure),via=seconds(boundary),arr=seconds(arrival)
    const ends=trips.filter(t=>t.stopIds!.at(-1)===path.at(-1)&&t.arrival===via)
    const starts=trips.filter(t=>t.stopIds![0]===path.at(-1)&&t.time===via)
    if(ends.length!==1||starts.length!==1)throw Error('Boundary not unique')
    const a=ends[0],b=starts[0],i=sole(a,path[0]),j=sole(b,'740000197')
    if(i<0||a.stopIds!.slice(i).join()!==path.join()||sole(a,'740000197')!==-1||
       b.stopIds![1]!=='740032471'||j!==2||sole(b,path[0])<=j||
       a.id===b.id||used.has(a.id)||used.has(b.id)||a.calls[i][2]!==dep||b.calls[j][1]!==arr||
       a.calls.at(-1)![1]!==via||b.calls[0][2]!==via||dep>=via||via>=arr||
       !a.calls[i][3]||!b.calls[j][4]||
       [...a.calls.slice(i),...b.calls.slice(0,j+1)].some(c=>!c[5]||!minute(c[1])||!minute(c[2])))
      throw Error('Unverified zero-transfer path')
    used.add(a.id);used.add(b.id)
    found.set(dep,{departure:dep,arrival:arr,trip:a.id,start:a.stopIds![0],continuation:b.id,via,end:'740000197'})
  }
  // An unaccounted outgoing service in the study window invalidates absence.
  for(const t of trips){
    if(t.stopIds!.at(-1)!==path.at(-1))continue
    const i=sole(t,path[0])
    if(i<0)throw Error('Unverified origin')
    const at=t.calls[i][2]
    if(!minute(at)||at>=5*3600&&at<23*3600&&!used.has(t.id))throw Error('Incomplete planner coverage')
  }
  return found
}

function index(file:ScheduleReport,group:Corridor,side:'before'|'after'){
  const trips=records(file,group,side)
  const {stops,oldDate,newDate}=scopes[group]
  const table=new Map<string,Map<number,Ride>>()
  if(group==='karlshamn'){
    table.set('0/1',joined(trips,side==='before'?'2026-12-19':'2026-12-26'))
  }else{
    for(let i=1;i<stops.length;i++)for(const [a,b] of [[i-1,i],[i,i-1]]){
      const rides=departures(trips,stops[a][0],stops[b][0])
      if(!rides.size)throw Error('Missing direction')
      table.set(a+'/'+b,rides)
    }
  }
  if(file.source!=='archive'||file.board!==null||!file.quality||file.pairs.length!==1||
    file.pairs[0][0]!==oldDate||file.pairs[0][1]!==newDate||
    file.quality.cases.some(c=>c.kind!=='ambiguous'))throw Error('Unreviewed comparison')
  return table
}

export async function openSchedule(response:Response,group:Corridor) {
  const file=await readDatedReport(response,group)
  const old=index(file,group,'before'),current=index(file,group,'after')
  const s=scopes[group]
  function compare(q:BoardingQuery):ScheduleFinding|null{
    if(q.agency!==s.agency||q.route!==s.route||q.oldDate!==s.oldDate||q.newDate!==s.newDate||
      !minute(q.at)||q.at<5*3600||q.at>=23*3600)return null
    const a=position(s.stops,q.from),b=position(s.stops,q.to)
    const key=a+'/'+b
    const anchor=old.get(key)?.get(q.at),target=current.get(key)
    if(!anchor||!target)return null
    const match=target.get(q.at)
    // The airport branch drops the passenger at a different bay, with a
    // blank printed cell. Keep a same-minute conflict out of the decisions.
    const conflict=group==='ronneby'&&b===0&&match?.end==='740026045'
    // The operator search did not corroborate the short turns starting
    // or ending at Näsum. Never infer boarding from the through pattern.
    const short=group==='regional'&&[anchor.start,anchor.end,match?.start,match?.end].includes('740023393')
    return {originId:s.stops[a][0],destinationId:s.stops[b][0],
      status:conflict||short?'disputed':match?'same':'changed',
      evidence:short?'shortTurn':conflict?'airportConflict':group==='regional'?'signal':group==='karlshamn'?'zeroTransfers':'estimated',
      old:{...anchor},match:match?{...match}:null,passengerAlert:false}
  }
  return {compare,file}
}

export function scalePath(group:number){
  const path='comparisons/scale'+group+'.json'
  if(!Number.isInteger(group)||!Object.hasOwn(hashes,path))throw Error('Missing scale comparison')
  return path as keyof typeof hashes
}

export function readScale(response:Response,group:number){
  return readHolidayReport(response,hashes[scalePath(group)])
}
