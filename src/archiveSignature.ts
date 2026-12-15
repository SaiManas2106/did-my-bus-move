import type {ScheduleReport} from './report.ts'

// Hash every parsed field. A reordered export is equivalent only if its
// quality findings still point to the same full records.
export async function archiveSignature(report:ScheduleReport){
  const canonical=(v:unknown):unknown=>{
    if(Array.isArray(v))return v.map(canonical)
    if(v&&typeof v==='object')return Object.fromEntries(
      Object.entries(v).sort(([a],[b])=>a<b?-1:a>b?1:0).map(([k,x])=>[k,canonical(x)]))
    return v
  }
  const entries=report.rows.map((row,index)=>({index,text:JSON.stringify(canonical(row))}))
  entries.sort((a,b)=>a.text<b.text?-1:a.text>b.text?1:0)
  const indices:number[]=[]
  entries.forEach(({index},position)=>{indices[index]=position})
  const quality=report.quality&&{...report.quality,cases:report.quality.cases.map(item=>({
    ...item,rows:item.rows.map(i=>indices[i]).sort((a,b)=>a-b),
  }))}
  const encoded=new TextEncoder().encode(JSON.stringify(canonical({...report,
    rows:entries.map(e=>e.text),quality})))
  const bytes=new Uint8Array(await crypto.subtle.digest('SHA-256',encoded))
  return Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('')
}
