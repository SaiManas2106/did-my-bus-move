type Counts = {labelled:number, decided:number, hit:number, correctQuiet:number, falseWarning:number, miss:number, retained:number, changed:number}

// Judge counts before formatting. No answer is a coverage cost, never a correct decision.
export function studyTargets(groups:Counts[]) {
  const sum=(key:keyof Counts)=>groups.reduce((n,g)=>n+g[key],0)
  const total=sum('labelled'), decided=sum('decided'), correct=sum('hit')+sum('correctQuiet')
  const falseWarnings=sum('falseWarning'), misses=sum('miss')
  const sample=total>=200, coverage=total>0&&decided*100>=95*total
  const accuracy=decided>0&&correct*100>=99*decided
  return {total,decided,detected:sum('hit'),correct,falseWarnings,misses,retained:sum('retained'),changed:sum('changed'),
    sample,coverage,accuracy,quiet:falseWarnings===0}
}
