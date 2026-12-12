// Read-only checks on the directory that would actually be served.
import { createHash } from 'node:crypto'
import { lstatSync, readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { isUtf8 } from 'node:buffer'
import { parseReport } from '../../src/report.ts'
import { monitorReport, parseMonitor } from '../../src/monitor.ts'

function requireCheck(ok,message) {
  if (!ok) throw new Error(message)
}

export function checkHosting(config) {
  requireCheck(config.outputDirectory==='dist' && config.buildCommand==='npm run build',
    'Hosting configuration must use the audited production build')
  const [rule]=config.headers
  requireCheck(config.headers.length===1 && rule.source==='/(.*)', 'Check header coverage for all routes')
  const headers=new Map(rule.headers.map(({key,value})=>[key.toLowerCase(),value]))
  requireCheck(headers.size===rule.headers.length, 'Duplicate hosting headers')
  for (const [key,value] of [
    ['referrer-policy','no-referrer'], ['x-content-type-options','nosniff'], ['x-frame-options','DENY'],
    ['permissions-policy','camera=(), microphone=(), geolocation=()'],
  ]) requireCheck(headers.get(key)===value, 'Unexpected or missing header '+key)
  const expected=new Map([
    ...['default','script','style','img','font','connect'].map(name=>[name+'-src',"'self'"]),
    ...['frame-ancestors','object-src','form-action','base-uri'].map(name=>[name,"'none'"]),
  ])
  const policy=headers.get('content-security-policy')??''
  for (const part of policy.split(';').map(d=>d.trim()).filter(Boolean)) {
    const [key,...values]=part.split(/\s+/)
    requireCheck(expected.get(key)===values.join(' '),'Unexpected or duplicate content policy directive '+key)
    expected.delete(key)
  }
  requireCheck(!expected.size, 'Missing content policy directives '+[...expected].join(', '))
}

// Reject unexpected entries before opening their contents, even if they are
// plausible JS chunks or empty directories. Never follow linked directories.
function checkTree(dir,expected,prefix='') {
  const stat=lstatSync(dir)
  requireCheck(stat.isDirectory() && !stat.isSymbolicLink(), 'Expected a real directory at '+dir)
  for (const item of readdirSync(dir,{withFileTypes:true})) {
    const name=prefix+item.name
    if (item.isDirectory() && !item.isSymbolicLink() && [...expected].some(p=>p.startsWith(name+'/'))) {
      checkTree(join(dir,item.name),expected,name+'/')
    } else {
      requireCheck(item.isFile() && expected.delete(name),'Unexpected or linked entry '+name)
    }
  }
}

function inventory(dir,names) {
  const missing=new Set(names)
  checkTree(dir,missing)
  requireCheck(!missing.size,'Missing files in '+dir+' '+[...missing].join(', '))
}

export function digest(data) {
  // Python writes native newlines when saving examples. Do not normalize
  // any other whitespace or parse/re-serialize before checking the digest.
  requireCheck(isUtf8(data),'Public example is not UTF-8')
  return createHash('sha256').update(data.toString('utf8').replaceAll('\r\n','\n')).digest('hex')
}

export function checkExamples(root,pins) {
  const names=Object.keys(pins)
  const source=join(root,'public')
  const output=join(root,'dist')
  inventory(source,names)
  for (const name of names) {
    requireCheck(/^(?:bus\.svg|blekinge\.svg|comparisons\/[a-z0-9]+\.json|monitor\/(?:demo|reports\/[0-9a-f]{24})\.json)$/.test(name),
      'Unexpected public example '+name)
    const raw=readFileSync(join(source,name))
    requireCheck(digest(raw)===pins[name], 'Public example differs from its reviewed digest '+name)
    requireCheck(raw.equals(readFileSync(join(output,name))), 'Stale or modified build copy '+name)
  }
  const read=name=>JSON.parse(readFileSync(join(output,name),'utf8'))
  const comparisons=names.filter(name=>name.startsWith('comparisons/'))
  let rows=0
  for (const name of comparisons) {
    const report=parseReport(read(name))
    requireCheck(report.source==='archive' && report.quality && report.rows.length, 'Expected historical data in '+name)
    rows+=report.rows.length
  }
  const demo=parseMonitor(read('monitor/demo.json'),'demo')
  const reports=demo.events.filter(event=>event.report)
  requireCheck(comparisons.length && reports.length && reports.length===names.filter(name=>name.startsWith('monitor/reports/')).length,
    'Missing comparisons or orphaned replay reports')
  for (const event of reports) {
    const name='monitor/reports/'+event.id+'.json'
    requireCheck(Object.hasOwn(pins,name), 'Unlisted replay report '+name)
    monitorReport(read(name),event,demo.routes)
  }
  return {comparisons:comparisons.length,rows,reports:reports.length}
}

const privateMarkers=[
  /[a-z]:[\\/]+Users[\\/]+|\/(?:home|Users)\/[^/]+\/|file:\/\/\//i,
  /-----BEGIN [A-Z ]*PRIVATE KEY-----|github_pat_[\w]+|ghp_[\w]{20,}/,
  /[\w.+-]+@(?:gmail|outlook|hotmail)\.com\b/i,
]

export function checkAssets(root,pins,compiled) {
  const dir=join(root,'dist')
  const expected=new Map(compiled.map(item=>[item.fileName,Buffer.from(item.code??item.source)]))
  requireCheck(expected.has('index.html') && expected.size>1, 'Expected a compiled application')
  inventory(dir,[...Object.keys(pins),...expected.keys()])
  for (const [name,data] of expected) {
    requireCheck(name==='index.html' || /^assets\/[\w-]+\.(js|css|woff2)$/.test(name), 'Unexpected compiled asset '+name)
    requireCheck(data.equals(readFileSync(join(dir,name))), 'Stale or modified production asset '+name)
    if (!name.endsWith('.woff2')) {
      const text=data.toString('utf8')
      requireCheck(!privateMarkers.some(re=>re.test(text)), 'Possible private material in '+name)
      if (name==='index.html') {
        requireCheck(!/local-monitor/i.test(text), 'Static HTML enables the local monitor')
        requireCheck(text.includes('https://www.blekingetrafiken.se/reseinformation/sok-resa/'), 'Missing trip planner fallback')
      }
    }
  }
  return expected.size
}
