import {execFileSync} from 'node:child_process'

// Synthetic check records only. Use the actual backend to build the payload
// so a frontend/backend mismatch cannot hide behind hand-written summaries.
export function lagFixture(rows,options={}){
  const events=rows.map(({checked,published,version='2026-12-10',status='unchanged',...rest},i)=>({
    id:(i+1).toString(16).padStart(24,'0'),checked,published,version,status,
    digest:version?'a'.repeat(64):null,issue:null,inputs:null,report:false,
    previous:status==='baseline'?null:version,start:'2026-12-12',end:'2026-12-18',
    skipped:[],diagnostics:[],...rest,
  })).reverse()
  const data={format:'bus-monitor/1',mode:'local',routes:['1','150','600'],days:7,
    intervalMinutes:null,nextCheck:null,events,...options}
  const script='import json,sys; from monitor.lag import publication_lag; print(json.dumps(publication_lag(json.load(sys.stdin))))'
  data.publicationLag=JSON.parse(execFileSync('python',['-X','utf8','-c',script],{
    input:JSON.stringify(data),encoding:'utf8',
  }))
  return data
}

export const publication='2026-12-11'
export const pending=[
  {checked:'2026-12-13T16:30:00Z',published:publication,status:'baseline'},
  {checked:'2026-12-13T20:48:40Z',published:publication},
  {checked:'2026-12-13T23:00:00Z',published:null,status:'failed',issue:'source',version:null},
]
export const resolved=[
  ...pending,
  {checked:'2026-12-14T01:00:00Z',published:'2026-12-12',version:publication,status:'baseline',resetFrom:'2026-12-10'},
  {checked:'2026-12-14T02:00:00Z',published:'2026-12-12',version:'2026-12-13',status:'baseline',resetFrom:publication},
]
