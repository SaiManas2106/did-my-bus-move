import { object, sameEvidence, type MonitorData } from './monitor.ts'
import { checkedPilotWeek } from './Transition.ts'

type Week=NonNullable<ReturnType<typeof checkedPilotWeek>>
type Observation=Week['observations'][number]
type Evidence=NonNullable<Observation['evidence']>
type Schedule=Week['rows'][number]
type ArchiveState='verified'|'disagrees'|'uncertain'|'outside'|'unconfirmed'
type Proof={
  format:'pilot-cross-check/1', sha256:string, version:string, captureSha256:string,
  rows:{state:ArchiveState,trips:number,nearby:number}[]
}
type AttemptState=ArchiveState|'unavailable'|'unverifiedSource'|'unmeasured'|'invalid'
type Attempt={id:string,state:AttemptState}
type State=AttemptState|'pending'|'mixed'|'missed'|'partialHistory'|'late'
export type VerificationRow=Pick<Schedule,'date'|'route'|'arrival'|'departure'> & {
  state:State, lastBefore:Attempt|null, lastLater:Attempt|null, beforeCount:number, laterCount:number
}
export type Verification={
  format:'pilot-verification/1', baseline:Proof|null, rows:VerificationRow[]
}

const count=(n:unknown):n is number=>typeof n==='number' && Number.isSafeInteger(n) && n>=0

// The local server retains only the current ZIP. It hashes the exact, compact
// capture when recording each check. Validate the binding before using any
// archived cross-check. The browser does not claim to have re-read that ZIP.
async function proof(raw:unknown, evidence:Evidence, version:string):Promise<Proof|null>{
  if(!object(raw) || raw.format!=='pilot-cross-check/1' || raw.version!==version ||
    raw.sha256!==evidence.sha256 || !Array.isArray(raw.rows) ||
    raw.rows.length!==evidence.results.length) return null
  const bytes=new TextEncoder().encode(JSON.stringify(evidence))
  const hash=await crypto.subtle.digest('SHA-256',bytes)
  const captureSha256=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')
  if(raw.captureSha256!==captureSha256) return null
  const rows:Proof['rows']=[]
  for(const [i,row] of raw.rows.entries()){
    if(!object(row)) return null
    const {state,trips,nearby}=row
    const {outcome,records}=evidence.results[i]
    if(!count(trips)||!count(nearby)||(nearby>0&&state!=='uncertain')) return null
    switch(state){
      case 'verified':
        // checkedPilotWeek already enforces distinct trip IDs, exact
        // arrival seconds and a matching outcome for all captured records.
        if(outcome!=='match'||!trips||trips!==records.length) return null
        break
      case 'outside':
        if(trips||outcome!=='outside') return null
        break
      case 'unconfirmed':
        if(trips||outcome==='match'||outcome==='outside') return null
        break
      case 'uncertain':
      case 'disagrees': break
      default: return null
    }
    rows.push({state,trips,nearby})
  }
  const value:Proof={format:'pilot-cross-check/1',sha256:evidence.sha256,version,captureSha256,rows}
  return sameEvidence(value,raw)?value:null
}

function attempt(e:Observation,day:string,i:number,record:Proof|null|undefined):AttemptState {
  if(!e.version||e.start!==day||e.end<day||e.skipped.includes(day)) return 'unavailable'
  const age=(Date.parse(day)-Date.parse(e.version))/86400000
  if(e.published!==e.version||age<0||age>7) return 'unverifiedSource'
  // Distinguish pre-upgrade checks without a proof from a damaged one.
  if(record===undefined||!e.evidence) return 'unmeasured'
  return record?record.rows[i].state:'invalid'
}

function classify(week:Week,proofs:Map<string,Proof|null|undefined>,i:number):VerificationRow{
  const {date,route,departure,arrival}=week.rows[i]
  const cutoff=Date.parse(date+'T'+departure+':00+01:00')
  const history=week.observations
  const before:Attempt[]=[], later:Attempt[]=[]
  let conflict=false
  for(const e of history){
    if(e.localDate!==date) continue
    const state=attempt(e,date,i,proofs.get(e.id))
    const checks=Date.parse(e.checked)<cutoff ? before : later
    checks.push({id:e.id,state})
    if(['disagrees','uncertain','unconfirmed','outside','invalid'].includes(state)) conflict=true
  }
  const lastBefore=before.at(-1)??null, lastLater=later.at(-1)??null
  const beforeCount=before.filter(c=>c.state==='verified').length
  const laterCount=later.filter(c=>c.state==='verified').length
  const state=week.historyPruned && (!history.length || history[0].localDate>=date) ? 'partialHistory'
    : (beforeCount||laterCount)&&conflict ? 'mixed'
    : lastBefore ? lastBefore.state
    : laterCount ? 'late'
    // A failed check can still establish that this departure time passed.
    : later.length || (history.length&&history.at(-1)!.localDate>date) ? 'missed' : 'pending'
  return {date,route,departure,arrival,state,lastBefore,lastLater,beforeCount,laterCount}
}

export async function checkedVerification(data:MonitorData):Promise<Verification|null>{
  const raw=data.pilotVerification
  if(data.mode!=='local'||data.simulation||!object(raw)||raw.format!=='pilot-verification/1') return null
  try {
    const week=checkedPilotWeek(data)
    if(!week) return null
    const base=week.baseline
    // On a changed timetable the comparison also identifies its two
    // filtered files. The new input must be the one examined by both readers.
    for(const event of data.events){
      if(event.issue || !event.inputs) continue
      const capture=week.observations.find(row=>row.id===event.id)?.evidence
      const current=base?.id===event.id?base.evidence:capture
      if(current && current.sha256!==event.inputs[1]) return null
    }
    const baseline=base&&raw.baseline!==null?await proof(raw.baseline,base.evidence,base.version):null
    if(!baseline && raw.baseline!==null) return null
    const proofs=new Map<string,Proof|null|undefined>()
    await Promise.all(data.events.map(async e=>{
      if(e.pilotVerification==null) return
      const capture=week.observations.find(row=>row.id===e.id)
      if(!capture?.evidence || !capture.version) return
      const entry=await proof(e.pilotVerification,capture.evidence,capture.version)
      // Compare only a recorded check. Never fill gaps from today's archive.
      proofs.set(e.id,e.id===base?.id&&!sameEvidence(baseline,entry)?null:entry)
    }))
    // A conflicting copy for today's ZIP is unsafe even before the
    // service day, when no attempt would otherwise use this observation.
    if(base && baseline && proofs.has(base.id) && !proofs.get(base.id)) return null
    const rows=week.rows.map((_,i)=>classify(week,proofs,i))
    const result:Verification={format:'pilot-verification/1',baseline,rows}
    return sameEvidence(result,raw)?result:null
  } catch {
    // Invalid optional evidence or no secure hashing support: keep the
    // normal monitor, comparison and original weekly review available.
    return null
  }
}

// A proof of an advertised timetable does not establish that a bus ran.
// Match the CLI's distinction between the last check and the present clock.
export function verificationState(row:VerificationRow,window:'upcoming'|'open'|'closed'){
  if(row.state==='pending'&&window==='closed') return 'missed'
  if(row.state==='verified'&&window==='open') return 'provisional'
  return row.state
}
