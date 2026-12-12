import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { checkAssets, checkExamples, checkHosting, digest } from './audit.mjs'

const fallback='<a href="https://www.blekingetrafiken.se/reseinformation/sok-resa/">Planner</a>'
const script='assets/app.js'
function fixture(t) {
  const root=mkdtempSync(join(tmpdir(),'bus-readiness-'))
  t.after(()=>rmSync(root,{recursive:true}))
  const put=(name,data)=>{
    const target=join(root,name)
    mkdirSync(dirname(target),{recursive:true})
    writeFileSync(target,data)
  }
  const compile=(code,html=fallback)=>{
    put('dist/index.html',html)
    put('dist/'+script,code)
    return [{fileName:script,code},{fileName:'index.html',source:html}]
  }
  const example=(name,content)=>{
    put('public/'+name,content)
    put('dist/'+name,content)
    return {[name]:digest(Buffer.from(content))}
  }
  return {root,put,example,compile,compiled:compile('console.log(1)')}
}

test('the intended build and every route have the configured hosting policy',()=>{
  const config=()=>JSON.parse(readFileSync(new URL('../../vercel.json',import.meta.url)))
  checkHosting(config())
  for (const edit of [
    c=>{c.outputDirectory='.'},
    c=>{c.buildCommand='vite build'},
    c=>{c.headers[0].source='/index.html'},
    c=>{c.headers[0].headers.pop()},
    c=>{c.headers[0].headers.push(c.headers[0].headers[0])},
    c=>{const h=c.headers[0].headers.find(row=>row.key==='Content-Security-Policy')
        h.value=h.value.replace("connect-src 'self'","connect-src *")},
  ]) {
    const changed=config()
    edit(changed)
    assert.throws(()=>checkHosting(changed))
  }
})

test('inventory rejects missing chunks and extra output including backups or local checks',t=>{
  const {root,compiled}=fixture(t)
  assert.equal(checkAssets(root,{},compiled),2)
  assert.throws(()=>checkAssets(root,{},[...compiled,{fileName:'assets/page.js',code:'x'}]),/Missing files/)
  for (const name of ['monitor/current.json','local-notes/note.txt','.env','assets/stale.js','assets/app.js.map','reports/monitor.sqlite3']) {
    const sample=fixture(t)
    sample.put('dist/'+name,'x')
    assert.throws(()=>checkAssets(sample.root,{},sample.compiled),/Unexpected or linked/)
  }
})

test('a linked comparison directory cannot pull content in from outside dist',t=>{
  const {root,put,compiled}=fixture(t)
  put('private/example.json','{}')
  symlinkSync(join(root,'private'),join(root,'dist','comparisons'),'junction')
  assert.throws(()=>checkAssets(root,{'comparisons/example.json':''},compiled),/Unexpected or linked/)
})

test('reject stale compiled assets, local runtime markers and private strings even if compiled',t=>{
  const {root,compile,compiled,put}=fixture(t)
  put('dist/'+script,'other build')
  assert.throws(()=>checkAssets(root,{},compiled),/Stale or modified/)
  for(const privateText of ['file:///private/notes','D:\\Users\\example','test@'+'gmail.com','-----BEGIN '+'PRIVATE KEY-----'])
    assert.throws(()=>checkAssets(root,{},compile(privateText)),/private material/)
  assert.throws(()=>checkAssets(root,{},compile('ok','<meta name="local-monitor" content="enabled">'+fallback)),/local monitor/)
  assert.throws(()=>checkAssets(root,{},compile('ok','<html></html>')),/fallback/)
})

test('reviewed public files normalize only line endings and require exact output copies',t=>{
  const {root,put,example}=fixture(t)
  const name='comparisons/fixture.json'
  const pins=example(name,'{}\r\n')
  assert.equal(digest(Buffer.from('{}\n')),pins[name])
  put('dist/'+name,'{}\n')
  assert.throws(()=>checkExamples(root,pins),/Stale or modified/)
  put('dist/'+name,'{"route":1}\n')
  put('public/'+name,'{"route":1}\n')
  assert.throws(()=>checkExamples(root,pins),/reviewed digest/)
  put('public/monitor/current.json','{}')
  assert.throws(()=>checkExamples(root,pins),/Unexpected or linked/)
})

test('matching digests cannot authorize a private history or bypass the app readers',t=>{
  const {root,example}=fixture(t)
  const local={format:'bus-monitor/1',mode:'local',routes:['150'],days:7,intervalMinutes:null,nextCheck:null,events:[]}
  assert.throws(()=>checkExamples(root,example('monitor/demo.json',JSON.stringify(local))),/Invalid monitor manifest/)
  const bad=example('monitor/current.json','{}')
  assert.throws(()=>checkExamples(root,{...bad,...example('monitor/demo.json','{}')}),/Unexpected public example/)
})

test('a malformed comparison cannot pass by supplying a matching digest',t=>{
  const {root,example}=fixture(t)
  assert.throws(()=>checkExamples(root,example('comparisons/stale.json','{}')),/Invalid/i)
})
