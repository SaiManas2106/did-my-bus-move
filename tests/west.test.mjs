import test from 'node:test'
import assert from 'node:assert/strict'
import {normalize,resolveStops} from '../src/stopIdentity.ts'

const stops={
  k:['740000073','Karlshamn station','Karlshamn Resecentrum'],
  p:['740032600','Pukaviks rondell'],
  b:['740072712','Norje Bro'],
  y:['740011865','Ysane kyrka'],
  s:['740000079','Sölvesborg station','Sölvesborg Resecentrum'],
  t:['740000385','Tingsryd busstation'],
  l:['740023564','Tingsryd Plogvägen','Plogvägen Tingsryd'],
  g:['740016971','Gäddeviksås vägskäl'],
  a:['740000583','Asarum Storgatan']
}
function trip(pattern,current) {
  const calls=pattern.split('').map(letter=>stops[letter])
  return {trip:{stopIds:calls.map(c=>c[0]),calls:calls.map(c=>[current?c[2]??c[1]:c[1]])}}
}

for (const [route,pattern,from,to] of [
  ['350','kpbys','Karlshamns resecentrum','Sölvesborgs resecentrum'],
  ['350','pbys','Pukaviks rondell','Sölvesborgs resecentrum'],
  ['370','tlgak','Tingsryd terminal','Karlshamns resecentrum'],
]) {
  const check=(a,b,agency='Blekingetrafiken',line=route,policy='current',reverse=false)=>
    resolveStops(a,b,agency,line,normalize(reverse?to:from),normalize(reverse?from:to),policy)
  test(route+' · '+from+' requires a unique, ordered witness in each edition and direction',()=>{
    for(const reverse of [false,true]) {
      const order=reverse?pattern.split('').reverse().join(''):pattern
      const old=trip(order,false), current=trip(order,true)
      const result=check([old],[current],undefined,undefined,undefined,reverse)
      assert.equal(result.issue,null)
      assert.equal(result.ids.originId,stops[order.at(0)][0])
      assert.equal(result.ids.destinationId,stops[order.at(-1)][0])
      assert.ok(result.ids.mapping)
    }
    const a=trip(pattern,false), b=trip(pattern,true)
    for (const [left,right] of [
      [a,trip(pattern.slice(0,1)+pattern.slice(2),true)],
      [trip(pattern.slice(0,2)+pattern.slice(1),false),b],
      [a,trip(pattern.split('').reverse().join(''),true)],
      [trip(pattern[0]+pattern[2]+pattern[1]+pattern.slice(3),false),b],
    ]) assert.equal(check([left],[right]).issue,'identity')
    assert.ok(check([a],[b],'Other').issue)
    assert.ok(check([a],[b],undefined,'999').issue)
    assert.equal(check([a],[b],undefined,undefined,'pre-west').issue,'unknown_stop')
    const competing=trip(pattern,true)
    competing.trip.stopIds[0]='different'
    assert.equal(check([a],[b,competing]).issue,'identity')
    const literal={trip:{stopIds:['wrong'],calls:[[to]]}}
    assert.equal(check([a,literal],[b]).issue,'identity')
    const changed=trip(pattern,true)
    changed.trip.stopIds[1]='moved'
    assert.equal(check([a],[changed]).issue,'identity')
  })
}
