import test from 'node:test'
import assert from 'node:assert/strict'
import {holidayConstraint} from '../src/holidayConstraints.ts'

const trip={agency:'Blekingetrafiken',route:'1',oldDate:'2026-12-12',newDate:'2026-12-26',
  from:'Kallinge torg',to:'Ronneby Fanjunkarevägen',at:45840}
const k='740000104', f='740032204', other='740000069'
const regular='2026-12-13'

test('estimated airport calls cannot be confirmed by spelling or reverse direction',()=>{
  for(const stamp of [trip.oldDate,trip.newDate]){
    for(const [oldDate,newDate] of [[stamp,regular],[regular,stamp],[stamp,stamp]]){
      const q={...trip,oldDate,newDate}
      assert.equal(holidayConstraint({...q,to:'other'},k,f),'estimatedStop')
      assert.equal(holidayConstraint({...q,from:'  FANJUNKAREVA\u0308GEN  KALLINGE ',to:trip.from},other,k),'estimatedStop')
      assert.equal(holidayConstraint({...q,from:'other',to:trip.from},f,k),'estimatedStop')
      assert.equal(holidayConstraint({...q,to:'Ronneby resecentrum'},k,other),null)
    }
  }
  for(const update of [{agency:'Other'},{route:'2'},{oldDate:regular,newDate:regular}]){
    assert.equal(holidayConstraint({...trip,...update},k,f),null)
  }
})

test('verified driver agreement is scoped to the affected regional agency, endpoints and dates',()=>{
  const base={...trip,agency:'Skånetrafiken',route:'561',from:'Other',to:'Next'}
  for(const stamp of ['2026-12-18','2026-12-25']){
    for(const [oldDate,newDate] of [[stamp,regular],[regular,stamp],[stamp,stamp]]){
      const q={...base,oldDate,newDate}
      for(const id of ['740000488','740023393','740014612','740000141']){
        assert.equal(holidayConstraint(q,id,other),'driverAgreement')
        assert.equal(holidayConstraint(q,other,id),'driverAgreement')
        for(const update of [{agency:'Blekingetrafiken'},{route:'1'},{oldDate:regular,newDate:regular}])
          assert.equal(holidayConstraint({...q,...update},other,id),null)
      }
      assert.equal(holidayConstraint(q,k,other),null)
    }
  }
})
