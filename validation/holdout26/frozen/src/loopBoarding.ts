import type { Side } from './report.ts'
import { normalize } from './stopIdentity.ts'

// The printed comparison is in whole minutes. Never merge two different
// second-level departures into the same displayed minute.
function wholeMinute(value:number|null): value is number {
  return value!==null && Number.isInteger(value) && value>=0 && value<360000 && value%60===0
}

// Resolve one repeated endpoint within a single trip. The caller still has to
// verify identities in both files, rule out competing trips and pair the rides.
export function loopBoarding(trip:Side, fromId:string, toId:string) {
  const {calls,stopIds:ids}=trip
  if (!Array.isArray(ids) || !Array.isArray(calls) || ids.length<3 || ids.length>500 ||
      calls.length!==ids.length || fromId===toId) return
  const last=ids.length-1, terminal=ids[0]
  if (terminal!==ids[last] || (fromId!==terminal && toId!==terminal)) return
  const pickup=fromId===terminal?0:ids.indexOf(fromId)
  const dropoff=toId===terminal?last:ids.indexOf(toId)
  if (pickup<0 || pickup>=dropoff) return

  // The access flags describe regular service. Position alone does not grant
  // permission to board on the first visit or alight on the second.
  const stops=new Set<string>(), names=new Set<string>()
  let previous=0
  for (let i=0;i<=last;i++) {
    const id=ids[i], call=calls[i]
    if (typeof id!=='string' || !id || id.trim()!==id || !Array.isArray(call) ||
        call.length!==6 || typeof call[0]!=='string') return
    const name=normalize(call[0])
    if (!name) return
    if (i===last) {
      if (name!==normalize(calls[0][0])) return
    } else {
      if (stops.has(id) || names.has(name)) return
      stops.add(id)
      names.add(name)
    }
    const [,arrival,departure,canBoard,canLeave,exact]=call
    if (exact!==true || canBoard!==(i!==last) || canLeave!==(i!==0) ||
        !wholeMinute(arrival) || !wholeMinute(departure) || previous>arrival || arrival>departure ||
        ((i===0 || i===last) && arrival!==departure)) return
    previous=departure
  }
  if (trip.from!==calls[0][0] || trip.to!==calls[last][0] ||
      trip.time!==calls[0][2] || trip.arrival!==calls[last][1] ||
      calls[pickup][2]! >= calls[dropoff][1]!) return
  return {pickup,dropoff}
}
