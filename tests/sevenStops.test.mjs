import test from 'node:test'
import assert from 'node:assert/strict'
import {normalize, printedPair, resolveStops} from '../src/stopIdentity.ts'

// Transcribed from the dated reports, with no boarding times. The three
// access/exactness flags are supplied independently of the stop sequence.
const prefix=[
  '032879 Norra Vilboken','032874 IUC','032790 V Storgatan','032875 Volvo huvudkontoret',
  '032772 Gamla torg','032771 Aniara',
]
const core=[
  '011176 Olofström Resecentrum','032789 Läkarstationen Olofström','032788 Ekhagsvägen',
  '032787 Hantverkshuset','032786 Oredslund östra','032785 Agrasjö','032880 Traktorvägen',
  '032882 Kyrkovägen','000488 Jämshög Bygatan','032779 Höjdaliden','032780 Skrivarehagen',
  '011290 Röan','032781 S Röan','010468 Gränum Stationsvägen','010130 Boa','032688 Värhult',
  '010864 Kylinge väg 121','032687 S Kylinge','032686 Målen','032685 V Sandbäck',
  '032684 Ö Sandbäck','032600 Pukaviks rondell',
]
const junction='010649 Hällaryd vägskäl'
const beforeJunction=['032561 Skogsborg','032562 Kolleviksvägen','032563 Stockholmsledet',
  '032564 Västra Dala','032565 Östra Dala','032566 Tokaryd','032567 Aplakärr','032568 Kopprarp']
const school=['010648 Hällaryd skola','032569 Åldersdomshemmet',junction]
const church=['011658 Trensum','032570 Galgabacken','032571 Korsliden','032572 Genvägen',
  '011894 Åryd kyrka','032573 Idrottsplatsen']
const agency='Blekingetrafiken'
const side=(rows,id='A')=>({trip:{
  agency,id,stopIds:rows.map(r=>'740'+r.slice(0,6)),
  calls:rows.map(r=>[r.slice(7),null,null,true,true,true]),
}})
const reverse=rows=>[...rows].reverse()
const printed=(line,a,b,rows,other=reverse(rows))=>[
  [line,a,b,rows,other],[line,b,a,other,rows],
]
const norra=['Norra Vilboken','740032879']
const jamshog=['Jämshög','740000488']
const kylinge=['Kylinge','740010864']
const pukavik=['Pukaviks rondell','740032600']
const hallaryd=['Hällaryd skola','740010648']
const skogsborg=['Skogsborg','740032561']
const aryd=['Åryds kyrka','740011894']
const pairs=[
  ...printed('630',norra,jamshog,[...prefix,...core]),
  ...printed('630',norra,kylinge,[...prefix,...core]),
  ...printed('630',jamshog,kylinge,core),
  ...printed('630',kylinge,pukavik,core),
  ...printed('630',jamshog,pukavik,core),
  ...printed('320',hallaryd,aryd,[junction,...school,...church],[...reverse(church),...school]),
  ...printed('320',skogsborg,aryd,[...beforeJunction,junction,...school,...church],
    [...reverse(church),...school,...reverse(beforeJunction)]),
]
for(const [line,[from,a],[to,b],rows,opposite] of pairs){
  const query=(left=[side(rows)],right=[side(rows)],options={})=>resolveStops(
    left,right,options.agency??agency,options.line??line,
    normalize(options.from??from),normalize(options.to??to),options.policy??'current')
  const hold=invalid=>{
    for (const [left,right] of [[[side(rows)],invalid],[invalid,[side(rows)]]]){
      assert.deepEqual(query(left,right),{issue:'identity',ids:{originId:null,destinationId:null,mapping:null}})
    }
  }
  const heading=line+' · '+from+' → '+to
  const raw=id=>rows.find(r=>'740'+r.slice(0,6)===id).slice(7)
  test(heading+' accepts the documented direction and preserves raw stop queries',()=>{
    const expected={issue:null,ids:{originId:a,destinationId:b,mapping:raw(a)+' → '+raw(b)}}
    assert.deepEqual(query(),expected)
    const both=[side(rows),side(opposite,'B')]
    assert.deepEqual(query(both,reverse(both)),expected)
    assert.deepEqual(query(undefined,undefined,{from:raw(a),to:raw(b)}),
      {issue:null,ids:{originId:a,destinationId:b,mapping:null}})
    assert.deepEqual(printedPair(agency,line,a,b),{from,to})
    assert.equal(printedPair(agency,'999',a,b),undefined)
    assert.equal(printedPair('Other',line,a,b),undefined)
    // User input is normalized by the checker. Source labels must stay exact.
    assert.deepEqual(query(undefined,undefined,{from:'  '+from.toUpperCase().normalize('NFD')}),expected)
    for(const options of [
      {agency:'Other'},{agency:'blekingetrafiken'},{line:'999'},{line:'0'+line},
      {from:from+' centrum'},{to:to.slice(0,-1)},
      ...['original-boarding','regional-test','pre-ronneby','pre-direction','pre-west','pre-north']
        .map(policy=>({policy})),
    ]) assert.equal(query(undefined,undefined,options).issue,'unknown_stop',JSON.stringify(options))
  })

  test(heading+' rejects broken evidence, reused IDs and forbidden boarding on either date',()=>{
    hold([])
    hold([side(opposite)])
    if(line==='320') hold([side(reverse(opposite))])
    const mid=Math.floor(rows.length/2)
    hold([side(rows.slice(0,mid)),side(rows.slice(mid),'B')])
    hold([side([...rows.slice(0,mid),'999999 New stop',...rows.slice(mid)])])
    hold([side(rows),side(rows)])
    for(const field of ['id','agency','stopIds']){
      const bad=side(rows)
      delete bad.trip[field]
      hold([bad])
    }
    for(const [id,index] of [[a,3],[a,5],[b,4],[b,5]]){
      const bad=side(rows)
      bad.trip.calls[bad.trip.stopIds.indexOf(id)][index]=false
      hold([bad,side(opposite,'B')])
    }
    for(const [i,row] of rows.entries()){
      hold([side(rows.filter((_,k)=>k!==i))])
      hold([side([...rows,row])])
      hold([side(rows.map((s,k)=>k===i?'999999'+s.slice(6):s))])
      hold([side(rows.map((s,k)=>k===i?s.toLowerCase():s))])
      for(const collision of [row.slice(0,6)+' Other','999999'+row.slice(6).toUpperCase()]){
        hold([side(rows),side([collision],'B')])
      }
    }
    for (const literal of [from,to]){
      const conflict=[side(rows),side(['999999 '+literal],'B')]
      hold(conflict)
      assert.equal(query(conflict,conflict).issue,'identity')
    }
    const misplaced=[...rows]
    misplaced.splice(mid,2,rows[mid+1],rows[mid])
    hold([side(rows),side(misplaced,'B')])
  })
}

test('630 · S Kylinge and Kylinge vsk cannot stand in for the printed Kylinge',()=>{
  const check=(trips,from,to)=>resolveStops(trips,trips,agency,'630',normalize(from),normalize(to),'current')
  for(const name of ['032687 S Kylinge','023349 Kylinge vsk']){
    const id='740'+name.slice(0,6)
    const altered=core.map(s=>s.startsWith('010864 ')?name:s)
    assert.equal(check([side(altered)],'Jämshög','Kylinge').issue,'identity')
    assert.equal(printedPair(agency,'630',jamshog[1],id),undefined)
    assert.equal(printedPair(agency,'630',id,pukavik[1]),undefined)
  }
  const literal=check([side(core)],'S Kylinge','Pukaviks rondell')
  assert.deepEqual(literal.ids,{originId:'740032687',destinationId:pukavik[1],mapping:null})
  assert.equal(check([side([...prefix,...core])],'IUC','Kylinge').issue,'unknown_stop')
  assert.equal(check([side(core)],'Norra Vilboken','Jämshög').issue,'identity')
  const short=[side(core)], full=[side([...prefix,...core])]
  assert.equal(resolveStops(full,short,agency,'630',normalize('Jämshög'),normalize('Pukaviks rondell'),'current').issue,null)
})
