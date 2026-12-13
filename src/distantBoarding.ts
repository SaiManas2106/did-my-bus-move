import type { BoardingQuery } from './boarding.ts'
import type { ScheduleReport, Side } from './report.ts'
import { holidayService } from './serviceCalendar.ts'
import { normalize } from './stopIdentity.ts'

export type DistantEvidence = {
  departures:{id:string,at:number}[]
  grid:string
  notice:string
  service?:'saturdayNoNight'
}

type Pattern = {terminal:string,step:1|-1,clocks:string,minutes:number[]}
type Line = {
  grid:string
  pages:[number,number]
  unrestricted:[number,number]
  endpoints:string[]
  stops:[string,string][]
  returnStops?:[string,string][]
  regionalCounts?:[number,number]
  before:Pattern[]
  after:Pattern[]
}

const notice='https://www.blekingetrafiken.se/reseinformation/trafikinformation/var-trafik-under-jul-och-nyar2/'
const daytime=(at:number)=>at>=5*3600 && at<23*3600

function endpoint(line:Line,id:string,name:string) {
  const pos=line.stops.findIndex(([code])=>code===id)
  if (pos<0 || !line.endpoints.includes(id)) return -1
  const label=normalize(name)
  // Caller resolves printed names independently before reaching this check.
  if (label===normalize(line.stops[pos][1]) || (id==='740000488' && label==='jämshög') ||
      (id==='740078425' && label==='norra kämpaslätten')) return pos
  return -1
}

// Require a one-to-one inventory in each direction, including the opposite
// corridor and any night service. A count alone cannot detect a missing trip
// replaced by a duplicate. Compare every call before using a single departure.
function complete(line:Line,patterns:Pattern[],trips:Side[]) {
  const expected=new Map<string,Pattern>()
  for (const pattern of patterns) for (const clock of pattern.clocks.split(' ')) {
    const [hour,minute]=clock.split(':').map(Number)
    const key=pattern.terminal+'/'+(hour*3600+minute*60)
    if (expected.has(key)) return false
    expected.set(key,pattern)
  }
  if (trips.length!==expected.size) return false
  const [first,last]=line.unrestricted
  for (const trip of trips) {
    const key=trip.stopIds?.[0]+'/'+trip.time
    const pattern=expected.get(key)
    if (!pattern || !trip.stopIds || trip.direction!=='' || trip.headsign!==trip.to ||
        trip.stopIds.length!==pattern.minutes.length || trip.calls.length!==pattern.minutes.length ||
        trip.from!==trip.calls[0][0] || trip.to!==trip.calls.at(-1)![0] ||
        trip.arrival!==trip.calls.at(-1)![1]) return false
    expected.delete(key)
    const reversePath=pattern.step===-1 && line.returnStops
    const path=reversePath || line.stops
    const start=path.findIndex(([id])=>id===pattern.terminal)
    for (const [i,minutes] of pattern.minutes.entries()) {
      const index=start+i*(reversePath?1:pattern.step)
      const station=path[index]
      const [name,arr,dep,pickup,dropoff,exact]=trip.calls[i]
      const canBoard=i<trip.calls.length-1 && (pattern.step===1 ? index<=last : index>=first)
      const canLeave=i>0 && (pattern.step===1 ? index>=first : index<=last)
      if (!station || station[0]!==trip.stopIds[i] || normalize(station[1])!==normalize(name) ||
          exact!==true || arr!==trip.time+minutes*60 || dep!==arr || pickup!==canBoard || dropoff!==canLeave) return false
    }
  }
  return !expected.size
}

// A quality case concerning assignment of whole trips may leave every direct
// call individually certain. Its links may only reference actual records in
// that same case on the other date. Never follow one as a replacement trip.
function inventory(report:ScheduleReport,q:BoardingQuery) {
  const groups=new Map<number,string>()
  for (const item of report.quality!.cases) {
    if (item.route!==q.route) continue
    if (item.kind!=='ambiguous' || item.agency!==q.agency || item.oldDate!==q.oldDate ||
        item.newDate!==q.newDate || !item.rows.length) return null
    for (const i of item.rows) {
      if (groups.has(i)) return null
      groups.set(i,item.id)
    }
  }
  const trips={before:[] as Side[],after:[] as Side[]}
  const reviewed={before:new Map<string,number>(),after:new Map<string,number>()}
  const ids=new Set<string>()
  for (const [i,row] of report.rows.entries()) {
    if (row.route!==q.route) continue
    if (row.oldDate!==q.oldDate || row.newDate!==q.newDate) return null
    const group=groups.get(i)
    if (group) {
      if (row.kind!=='review' || row.reason!=='uncertain_match' || !!row.before===!!row.after ||
          !row.alternatives.length || row.alternatives.length>5 ||
          new Set(row.alternatives).size!==row.alternatives.length) return null
    } else if (row.kind==='review' || row.alternatives.length ||
               !['unpaired','same_stops','shared_stops'].includes(row.reason)) return null
    for (const side of ['before','after'] as const) {
      const trip=row[side]
      if (!trip) continue
      if (trip.agency!==q.agency || !trip.id.trim() || ids.has(trip.id)) return null
      ids.add(trip.id)
      trips[side].push(trip)
      if (group) reviewed[side].set(trip.id,i)
    }
  }
  for (const [i,group] of groups) {
    const row=report.rows[i]
    if (!row || row.route!==q.route) return null
    const other=row.before ? reviewed.after : reviewed.before
    for (const id of row.alternatives) {
      const position=other.get(id)
      if (position===undefined || groups.get(position)!==group) return null
      // The matcher only displays the first five candidates on a busy line.
      // A shorter list must still point back to the referring record.
      const reverse=report.rows[position].alternatives
      if (reverse.length<5 && !reverse.includes((row.before??row.after)!.id)) return null
    }
  }
  return trips
}

// Sölvesborg shares line numbers with several towns. Confirm the full regional
// record count and retain every trip touching any local stop by ID or name.
// A foreign record using a local identifier must pass the same complete check.
function town(line:Line,trips:Side[],index:0|1) {
  if (!line.regionalCounts) return trips
  if (trips.length!==line.regionalCounts[index]) return null
  const stops=[...line.stops,...(line.returnStops??[])]
  const ids=new Set(stops.map(([id])=>id))
  const names=new Set(stops.map(([,name])=>normalize(name)))
  if (ids.has('740078425')) names.add('norra kämpaslätten')
  return trips.filter(t=>!t.stopIds || t.stopIds.length!==t.calls.length ||
    t.calls.some((c,i)=>ids.has(t.stopIds![i]) || names.has(normalize(c[0]))))
}

/** Extra evidence for the two published Christmas comparisons only. The caller
 * supplies a parsed, unfiltered report after all ordinary boarding checks.
 * Return every verified daytime departure in the requested direction, or none.
 */
export function distantBoarding(report:ScheduleReport,q:BoardingQuery,originId:string,
                                destinationId:string):DistantEvidence|null {
  const line=q.route==='500' ? line500 : q.route==='630' ? line630 :
    q.route==='1' ? solvesborg1 : q.route==='3' ? solvesborg3 : null
  const eve=q.route==='1' || q.route==='3'
  const {quality}=report
  if (!line || q.agency!=='Blekingetrafiken' ||
      q.oldDate!==(eve?'2026-12-17':'2026-12-18') || q.newDate!==(eve?'2026-12-24':'2026-12-25') ||
      holidayService(q.agency,q.oldDate) ||
      holidayService(q.agency,q.newDate)!==(eve?'saturdayNoNight':'sundayWithNight') ||
      !Number.isInteger(q.at) || !daytime(q.at) || q.at%60!==0 ||
      report.source!=='archive' || report.board!==null || report.hashes[0]===report.hashes[1] ||
      !quality || quality.versions[0]!==(eve?'2026-11-25':'2026-12-03') ||
      quality.versions[1]!==(eve?'2026-12-09':'2026-12-10') ||
      report.pairs.length!==1 || report.pairs[0][0]!==q.oldDate || report.pairs[0][1]!==q.newDate ||
      report.through?.some(link=>link.route===q.route)) return null
  // The national extracts have no feed-wide bounds. Full dated line inventories
  // and explicit calendar exceptions provide positive service evidence instead.
  for (const [i,date] of [q.oldDate,q.newDate].entries()) {
    const [lo,hi]=quality.coverage[i]
    if ((lo && lo>date) || (hi && hi<date)) return null
  }
  const from=endpoint(line,originId,q.from), to=endpoint(line,destinationId,q.to)
  if (from<0 || to<0 || from===to) return null
  const all=inventory(report,q)
  if (!all) return null
  const before=town(line,all.before,0), after=town(line,all.after,1)
  if (!before || !after || !complete(line,line.before,before) || !complete(line,line.after,after)) return null
  const trips={before,after}

  const departures:DistantEvidence['departures']=[]
  let original=0
  for (const side of ['before','after'] as const) {
    for (const trip of trips[side]) {
      const a=trip.stopIds!.indexOf(originId), b=trip.stopIds!.indexOf(destinationId)
      if (a<0 || b<0) return null
      const at=trip.calls[a][2]!
      if (at===q.at && (side==='after' || a>=b)) return null
      if (a>=b) continue
      const arrival=trip.calls[b][1]
      if (!trip.calls[a][3] || !trip.calls[b][4] || arrival===null || arrival<=at) return null
      if (side==='before') {
        if (at===q.at) original++
      } else {
        if (Math.abs(q.at-at)<=120*60) return null
        if (daytime(at)) departures.push({id:trip.id,at})
      }
    }
  }
  if (original!==1 || !departures.length || new Set(departures.map(d=>d.at)).size!==departures.length) return null
  return {departures:departures.sort((a,b)=>a.at-b.at), notice,...(eve?{service:'saturdayNoNight' as const}:{}),
    grid:line.grid+'#page='+line.pages[from<to ? 0 : 1]}
}

// Service evidence, independent of trip IDs and boarding questions. Canonical
// stops run from one end of the line to the other. Each pattern names its
// terminal, traversal direction, terminal departure clocks and the elapsed
// minutes to each successive call. See validation/independent/DISTANT.md
// and validation/holdout26/GAPS.md.

// 17 to 24 December, Sölvesborg. The line 1 loop has a single published
// direction. Line 3 returns via a distinct sequence, including two visits
// to Hästtorget. None of the tested endpoints is repeated on a journey.
const solvesborg1:Line={
  grid:'https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_1_260810_270613.pdf',
  pages:[1,1], unrestricted:[0,16], regionalCounts:[408,254],
  endpoints:['740035431','740035437'],
  stops:[
    ['740000079','Sölvesborg Resecentrum'],['740037259','Cirkusplatsen'],
    ['740065458','Falkvikskyrkan'],['740035425','Svingelvägen'],
    ['740035426','Bernalyckevägen'],['740035429','Lövängsvägen'],
    ['740035431','Valjeviken'],['740035429','Lövängsvägen'],
    ['740037716','Sommarvägen'],['740035433','Taggsvampsvägen'],
    ['740035435','Falkviksgården'],['740035437','Nexövägen'],
    ['740035438','Vävaregatan'],['740035439','Bancks väg'],
    ['740037259','Cirkusplatsen'],['740032646','Hästtorget'],['740000079','Sölvesborg Resecentrum'],
  ],
  before:[{terminal:'740000079',step:1,
    clocks:'05:25 06:30 07:30 08:30 09:30 10:30 11:30 12:30 13:06 14:06 15:06 16:06 17:06 18:06 19:06 20:06 21:06',
    minutes:[0,1,2,3,4,5,7,8,10,11,12,14,14,15,16,17,19]}],
  after:[{terminal:'740000079',step:1,clocks:'08:32 10:32 13:06 15:06 17:06 19:06 21:06',
    minutes:[0,1,2,2,3,4,6,6,8,9,10,12,12,13,14,15,17]}],
}

const solvesborg3:Line={
  grid:'https://www.blekingetrafiken.se/Print4Web/Stadsbuss/260810_270613/Stadsbuss_04Solvesborg_3_260810_270613.pdf',
  pages:[1,3], unrestricted:[0,10], regionalCounts:[132,67],
  endpoints:['740032694','740032695','740078425'],
  stops:[
    ['740032694','Hjortakrokskolan'],['740032695','Furulundsgymnasiet'],
    ['740072029','Nicolaigatan'],['740000079','Sölvesborg Resecentrum'],
    ['740037259','Cirkusplatsen'],['740072914','Skånevägen'],
    ['740078426','Södra Kämpaslätten'],['740078425','Norra Kämpaslätten Sölvesborg'],
  ],
  returnStops:[
    ['740078425','Norra Kämpaslätten Sölvesborg'],['740078426','Södra Kämpaslätten'],
    ['740072914','Skånevägen'],['740032697','Bokelundskolan'],
    ['740037259','Cirkusplatsen'],['740032646','Hästtorget'],
    ['740000079','Sölvesborg Resecentrum'],['740032646','Hästtorget'],
    ['740072029','Nicolaigatan'],['740032695','Furulundsgymnasiet'],['740032694','Hjortakrokskolan'],
  ],
  before:[
    {terminal:'740032694',step:1,clocks:'09:46 10:46 11:46 16:46 17:46',minutes:[0,4,5,8,9,12,14,16]},
    {terminal:'740078425',step:-1,clocks:'11:10 12:10 13:10 18:10 19:10',minutes:[0,0,3,4,6,8,10,10,11,13,17]},
  ],
  after:[
    {terminal:'740032694',step:1,clocks:'10:00 11:00 12:00 13:00',minutes:[0,4,5,8,9,12,14,16]},
    {terminal:'740078425',step:-1,clocks:'11:30 12:30 13:30 14:30',minutes:[0,0,3,4,6,8,10,10,11,13,17]},
  ],
}

const line500:Line = {
  grid:'https://www.blekingetrafiken.se/Print4Web/Kustbussen/260810_270613/Kustbussen_500_260810_270613.pdf',
  pages:[4,8], unrestricted:[4,21],
  endpoints:['740000572','740001062','740000333'],
  stops:[
    ['740000020','Kalmar Centralstation'],['740052041','Sandås'],
    ['740022587','Svaneberg'],['740074039','Hossmo E22'],
    ['740000572','Bergkvara busstation'],['740051725','Kärrabo'],
    ['740051726','Skeppevik'],['740051727','Järnsida'],
    ['740051728','Södra Kärr'],['740051729','Bröms'],
    ['740031545','Björkelycke'],['740000597','Brömsebro E22'],
    ['740031907','Björkedal'],['740031906','Milastensvägen'],
    ['740001062','Fågelmara'],['740031901','Enkullen'],
    ['740031900','Törnåkra'],['740031899','Käxelåkra'],
    ['740031898','N Binga'],['740031897','Ekerydsvägen'],
    ['740031896','Klakebäcksvägen'],['740000333','Jämjö centrum'],
    ['740001537','Bergåsa station'],['740020510','Karlskrona Kungsplan'],
  ],
  before:[
    {terminal:'740000020', step:1, clocks:'06:00',
      minutes:[0,4,7,13,37,39,40,41,42,43,44,47,48,48,52,54,55,56,57,59,60,62,82,88]},
    {terminal:'740000020', step:1, clocks:'08:05 09:05 12:05 13:05 14:05 16:10 17:10 18:10 20:10',
      minutes:[0,4,7,13,37,39,40,41,42,43,44,47,48,48,52,54,55,56,57,59,60,62,79,85]},
    {terminal:'740020510', step:-1, clocks:'06:00',
      minutes:[0,5,22,22,22,24,25,26,26,29,31,32,34,35,36,38,40,42,42,48,68,74,78,85]},
    {terminal:'740020510', step:-1, clocks:'07:00 08:00 10:00 12:00 14:00 15:00',
      minutes:[0,5,22,22,23,25,26,27,27,31,33,34,36,37,38,40,42,43,44,49,70,76,79,84]},
    {terminal:'740020510', step:-1, clocks:'16:15 17:15',
      minutes:[0,5,23,23,24,26,27,28,28,32,34,35,37,39,40,44,46,48,49,57,79,85,88,96]},
    {terminal:'740020510', step:-1, clocks:'19:00',
      minutes:[0,5,22,22,23,25,26,27,27,31,33,34,36,37,38,40,41,42,43,48,69,75,78,83]},
  ],
  after:[
    {terminal:'740000020', step:1, clocks:'14:10 16:10 20:10',
      minutes:[0,4,7,13,37,39,40,41,42,43,44,47,48,48,52,54,55,56,57,59,60,62,79,85]},
    {terminal:'740020510', step:-1, clocks:'11:00 16:00 20:00',
      minutes:[0,5,22,22,23,25,26,27,27,31,33,34,36,37,38,40,41,42,43,48,69,75,78,83]},
  ],
}

const line630:Line = {
  grid:'https://www.blekingetrafiken.se/Print4Web/Regionbuss/260810_270613/Regionbuss_630_260810_270613.pdf',
  pages:[2,5], unrestricted:[0,44],
  endpoints:['740000488','740032600'],
  stops:[
    ['740032784','Volvo nya'],['740025955','Volvo övre'],
    ['740032782','N Viadukten'],['740032879','Norra Vilboken'],
    ['740032874','IUC'],['740032790','V Storgatan'],
    ['740032875','Volvo huvudkontoret'],['740032772','Gamla torg'],
    ['740032771','Aniara'],['740011176','Olofström Resecentrum'],
    ['740032789','Läkarstationen Olofström'],['740032788','Ekhagsvägen'],
    ['740032787','Hantverkshuset'],['740032786','Oredslund östra'],
    ['740032785','Agrasjö'],['740032880','Traktorvägen'],
    ['740032882','Kyrkovägen'],['740000488','Jämshög Bygatan'],
    ['740032779','Höjdaliden'],['740032780','Skrivarehagen'],
    ['740011290','Röan'],['740032781','S Röan'],
    ['740010468','Gränum Stationsvägen'],['740010130','Boa'],
    ['740032688','Värhult'],['740010864','Kylinge väg 121'],
    ['740032687','S Kylinge'],['740032686','Målen'],
    ['740032685','V Sandbäck'],['740032684','Ö Sandbäck'],
    ['740032600','Pukaviks rondell'],['740032517','Nissabacken'],
    ['740032516','Stensnäs'],['740010755','Sjukhuset'],
    ['740032452','Baldersvägen'],['740032451','Gustavsborg'],
    ['740032590','Erik Dahlbergsvägen'],['740000073','Karlshamn Resecentrum'],
    ['740040918','Centrum öst'],['740032558','Österslättskolan'],
    ['740032547','Väggaskolan'],['740032587','Campus Östra Piren'],
    ['740040991','Karlshamn centrum väst'],['740032449','Nya Stan'],
    ['740032450','City Gross'],
  ],
  before:[
    {terminal:'740032879', step:1, clocks:'05:11',
      minutes:[0,1,2,2,3,4,6,6,7,7,8,8,9,11,13,13,15,16,16,17,19,19,21,21,21,22,24,27,28,29,38,39,40,41,43,44,44,45,45,48,48,50]},
    {terminal:'740032784', step:1, clocks:'06:20',
      minutes:[0,1,4,7,8,9,9,10,11,13,14,14,15,15,16,17,20,22,22,25,26,26,27,28,29,31,31,31,33,34,38,39,40,50,51,52,54,56,58,58,59,59,62,62,64]},
    {terminal:'740032879', step:1, clocks:'06:52',
      minutes:[0,1,2,3,4,4,7,8,8,9,9,10,11,15,17,17,20,21,21,22,23,24,26,26,26,27,29,32,33,34,44,45,46,48,50,52,52,53,53,56,56,58]},
    {terminal:'740032879', step:1, clocks:'15:24',
      minutes:[0,1,2,3,4,4,7,7,8,8,9,9,10,12,14,14,16,17,17,18,20,20,22,22,22,23,25,28,29,30,39,40,41,43,45]},
    {terminal:'740032879', step:1, clocks:'16:24',
      minutes:[0,1,2,3,4,4,7,7,8,8,9,9,10,12,14,14,16,17,17,18,20,20,22,22,22,23,25,28,29,30,39,40,41,43,45,47,47,48,48,51,51,53]},
    {terminal:'740032879', step:1, clocks:'20:24',
      minutes:[0,1,2,2,3,4,6,6,7,7,8,8,9,11,13,13,15,16,16,17,19,19,21,21,21,22,24,27,28,28,37,38,39,41,43,44,44,45,45,48,48,50]},
    {terminal:'740032450', step:-1, clocks:'05:56 17:38',
      minutes:[0,1,2,4,4,5,6,9,9,10,11,13,20,21,24,24,26,27,27,29,29,30,31,32,32,33,35,37,37,40,41,41,42,42,43,45,46,47,48,49,49,51]},
    {terminal:'740032450', step:-1, clocks:'06:38',
      minutes:[0,1,2,4,4,5,6,9,9,10,11,13,21,22,25,25,27,28,28,30,30,31,32,33,33,34,36,38,38,41,42,42,43,43,44,46,47,48,49,50,50,52]},
    {terminal:'740032450', step:-1, clocks:'15:28 16:38',
      minutes:[0,1,2,4,5,6,6,10,11,12,13,15,23,24,27,27,29,30,30,32,32,33,34,35,35,36,38,40,40,44,44,45,46,46,47,49,51,52,53,53,54,56]},
    {terminal:'740032450', step:-1, clocks:'21:38',
      minutes:[0,1,2,4,4,5,6,9,9,10,11,13,20,21,24,24,26,27,27,29,29,30,31,31,32,32,34,36,36,39,40,40,41,41,42,44,45,46,47,48,48,50,53,56,60]},
  ],
  after:[
    {terminal:'740011176', step:1, clocks:'09:31 11:31 13:31 15:31 17:31 19:31',
      minutes:[0,0,1,1,2,2,3,6,8,8,10,11,11,12,14,14,16,16,16,17,19,22,23,24,33,34,35,36,38,39,39,40,40,43,43,43]},
    {terminal:'740011176', step:1, clocks:'21:31',
      minutes:[0,0,1,1,2,2,3,6,8,8,10,11,11,12,14,14,16,16,16,17,19,22,23,24,33,34,35,36,38,39,39,39,39,41,41,41]},
    {terminal:'740032450', step:-1, clocks:'08:38 10:38 12:38 14:38 16:38 18:38 20:38',
      minutes:[0,1,2,4,4,5,6,9,9,10,11,13,20,21,24,24,26,27,27,29,29,30,31,32,32,33,35,37,37,40,41,41,42,42,43,45]},
    {terminal:'740032450', step:-1, clocks:'26:02',
      minutes:[0,1,2,4,4,5,6,9,9,10,11,13,20,21,23,23,25,26,26,28,28,29,30,31,31,32,34,36,36,39,40,40,41,41,42,44,45,46,47,47,47,49]},
  ],
}
