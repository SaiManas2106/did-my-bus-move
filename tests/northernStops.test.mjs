import test from 'node:test'
import assert from 'node:assert/strict'
import {normalize, printedPair, resolveStops} from '../src/stopIdentity.ts'

// Independently transcribed southbound calling patterns of the three distributed
// samples. No departure minute, coordinate or boarding outcome is provided.
const paths={
  '120':[
    '000932 Torsås torg','051719 Allfargatan','051720 Österbrogatan','051769 Lilla Målen',
    '000572 Bergkvara busstation','051725 Kärrabo','051726 Skeppevik','051727 Järnsida',
    '051728 Södra Kärr','051729 Bröms','031545 Björkelycke','000597 Brömsebro E22',
    '031907 Björkedal','031906 Milastensvägen','001062 Fågelmara','031901 Enkullen',
    '031900 Törnåkra','031899 Käxelåkra','031898 N Binga','031897 Ekerydsvägen','010723 Jämjö Parkvägen',
  ],
  '172':[
    '000771 Holmsjö station','032048 Brödlösevägen','032047 Sillhövda kyrka','032045 Sillhövda',
    '032044 Nävrasjö','032043 Staffansbygd','011168 Nävragöl','032039 Strandvägen',
    '032038 Kvarnagårdsvägen','032037 Strandhem','032036 Kuleryd','032035 Tvingelshed',
    '032034 Rydsvägen','023361 Spjutsbygd väg 28','032033 Skogsvägen','011462 Spjutsbygd',
  ],
  '173':[
    '024914 Tving Bygatan','011676 Tving','032070 Byasjövägen','032069 Berg','032068 Bråstorp',
    '032067 Bröstorp','032066 Höryda','032065 Smedjetorpsvägen','010377 Fridlevstad',
  ],
}
const side=(rows)=>({trip:{
  stopIds:rows.map(r=>'740'+r.slice(0,6)),
  calls:rows.map(r=>[r.slice(7)]),
}})
const agency='Blekingetrafiken'
for (const [line,from,to,reverse,a,b] of [
  ['120','Torsås torg','Brömsebro',false,'740000932','740000597'],
  ['120','Brömsebro','Jämjö Parkvägen',false,'740000597','740010723'],
  ['172','Holmsjö','Spjutsbygd',false,'740000771','740011462'],
  ['172','Spjutsbygd','Holmsjö',true,'740011462','740000771'],
  ['173','Bygatan Tving','Fridlevstad',false,'740024914','740010377'],
  ['173','Fridlevstad','Bygatan Tving',true,'740010377','740024914'],
]) {
  const rows=reverse?[...paths[line]].reverse():paths[line]
  const next=rows.map(s=>s.replace('Spjutsbygd väg 28','Spjutsbygds vsk'))
  const [label,name]={
    '120':['Brömsebro','Brömsebro E22'],
    '172':['Holmsjö','Holmsjö station'],
    '173':['Bygatan Tving','Tving Bygatan'],
  }[line]
  const query=(left=[side(rows)],right=[side(next)],options={})=>resolveStops(
    left,right,options.agency??agency,options.line??line,
    normalize(options.from??from),normalize(options.to??to),options.policy??'current')
  const heading=line+' · '+from+' → '+to
  test(heading+' requires an exact operator, route and pair with a known direction',()=>{
    const result=query()
    assert.equal(result.issue,null)
    assert.deepEqual(result.ids,{originId:a,destinationId:b,
      mapping:from.replace(label,name)+' → '+to.replace(label,name)})
    assert.deepEqual(printedPair(agency,line,a,b),{from,to})
    assert.equal(printedPair('Other',line,a,b),undefined)
    assert.deepEqual(query(undefined,undefined,{from:'  '+from.toUpperCase().normalize('NFD')+'  '}),result)
    for(const options of [
      {agency:'Other'},{line:'999'},{policy:'pre-north'},{policy:'pre-west'},
      {policy:'pre-direction'},{policy:'pre-ronneby'},{policy:'original-boarding'},{policy:'regional-test'},
      {from:from+' centrum'},{to:to+' centrum'},
      {[from===label?'from':'to']:label.slice(0,-1)},
      {[from===label?'to':'from']:line==='120'?'Fågelmara':line==='172'?'Spjutsbygd väg 28':'Berg'},
    ]) assert.equal(query(undefined,undefined,options).issue,'unknown_stop',JSON.stringify(options))
    if(line==='120'){
      assert.equal(query(undefined,undefined,{from:to,to:from}).issue,'unknown_stop')
      assert.equal(printedPair(agency,line,b,a),undefined)
    }
  })

  test(heading+' rejects missing, split, repeated, reversed and out-of-order witnesses on either date',()=>{
    const valid=[side(rows)]
    const hold=invalid=>{
      for (const [left,right] of [[valid,invalid],[invalid,valid]]) {
        const reply=query(left,right)
        assert.equal(reply.issue,'identity')
        assert.deepEqual(reply.ids,{originId:null,destinationId:null,mapping:null})
      }
    }
    hold([side([...rows].reverse())])
    hold([side(rows.slice(0,5)),side(rows.slice(5))])
    hold([side([rows[0],rows[2],rows[1],...rows.slice(3)])])
    hold([side([...rows.slice(0,4),'999999 New call',...rows.slice(4)])])
    if(line==='173'){
      const school=side(rows.map(r=>r==='011676 Tving'?'032130 Tving skola':r))
      hold([school])
      hold([school,side(['011676 Tving'])])
      hold([side(rows.map(r=>r==='024914 Tving Bygatan'?'011676 Tving':r))])
      // Separate witnesses can coexist. Only the complete ordinary pattern counts.
      assert.equal(query([school,...valid],valid).issue,null)
    }
    for (const [i,row] of rows.entries()){
      hold([side(rows.filter((_,k)=>k!==i))])
      hold([side([...rows,row])])
      hold([side(rows.map((s,k)=>k===i?'999999'+s.slice(6):s))])
      hold([side(rows.map((s,k)=>k===i?s+' different':s))])
    }
  })

  test(heading+' never overrides an ID conflict, even beside a valid trip',()=>{
    for (const row of ['999999 '+label,'999999 '+name,
      ...rows.map(r=>'999999'+r.slice(6)),...rows.map(r=>r.slice(0,6)+' Wrong')]){
      const bad=side([row])
      assert.equal(query([side(rows),bad]).issue,'identity')
      assert.equal(query(undefined,[bad,side(next)]).issue,'identity')
    }
    const literal=[side(['999999 '+label]),side(rows)]
    assert.equal(query(literal,literal).issue,'identity')
    if(line==='172'){
      assert.equal(query(undefined,[side(next),side(['023361 Spjutsbygd väg 28'])]).issue,'identity')
    }
  })
}

test('173 · the adjacent Tving and Tving skola never acquire the Bygatan shorthand',()=>{
  const base=paths['173']
  const trips=[side(base),side(base.map(r=>r==='011676 Tving'?'032130 Tving skola':r))]
  for(const [name,id] of [['Tving','740011676'],['Tving skola','740032130']]){
    const literal=resolveStops(trips,trips,agency,'173',normalize(name),'fridlevstad','current')
    assert.equal(literal.issue,null)
    assert.equal(literal.ids.mapping,null)
    assert.equal(literal.ids.originId,id)
    assert.equal(printedPair(agency,'173',id,'740010377'),undefined)
    assert.equal(printedPair(agency,'173','740010377',id),undefined)
  }
})
