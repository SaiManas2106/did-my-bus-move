import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {selectedStudy} from '../src/accuracyStudy.ts'

const results = {
  boarding:['boarding/result'],
  latest:['extension/result','extension/reconciled'],
  ronneby:['ronneby/result','ronneby/direction'],
  sunday:['sunday/result'],
  west:['west/result'],
  north:['north/result'],
  fresh:['fresh/result'],
  independent:['independent/result'],
  original:['accuracy/observed'],
}

test('every published case link opens its own study and new IDs cannot shadow earlier cases',()=>{
  const owners = new Map()
  for (const [study,files] of Object.entries(results)) {
    for (const file of files) {
      const report=JSON.parse(readFileSync(new URL('../validation/'+file+'.json',import.meta.url),'utf8'))
      const groups=report.cases?[report]:Object.values(report).filter(group=>group?.cases)
      assert.ok(groups.length,file)
      for (const {cases} of groups) for (const {id} of cases) {
        const bare=new URLSearchParams({case:id})
        if (study==='original') {
          assert.equal(owners.get(id),'boarding',id)
          bare.set('method','original')
        } else {
          assert.ok(!owners.has(id),id+' already belongs to '+owners.get(id))
          owners.set(id,study)
        }
        assert.equal(selectedStudy(bare),study,id)
        bare.set('study',study)
        assert.equal(selectedStudy(bare),study,id)
      }
    }
  }
})
