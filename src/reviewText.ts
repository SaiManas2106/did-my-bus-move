import type { Language } from './schedule.ts'
import { conflictMembers, type QualityCase } from './report.ts'
import { clock, freshness, status, variants, type Decision, type Journal, type ReviewReport } from './reviews.ts'
import { qualityText } from './qualityText.ts'

export function decisionLabel(entry: Decision | undefined, lang: Language) {
  const t = qualityText[lang]
  return !entry ? t.open : entry.outcome === 'reopened' ? t.recheck : entry.outcome === 'confirmed' ? t.issue : t.dismissed
}

export function caseTitle(report: ReviewReport, item: QualityCase, lang:Language) {
  const t = qualityText[lang]
  if (item.notice) return item.notice.stop
  if (item.counts) return t.kinds.coverage
  if (item.conflict) {
    const pos = item.conflict.index
    const names = new Set(variants(report,item).map(g=>g[0].calls[pos]?.[0] ?? t.missing))
    return [...names].slice(0,3).join(' / ')
  }
  const row = report.rows[item.rows[0]]
  const trip = row.before ?? row.after!
  return trip.from + ' → ' + trip.to
}

function single(s: string) {
  return s.replace(/[\u0000-\u001f\u007f\u2028\u2029]/gu,' ')
}

// UTF-8 plain text keeps evidence inert even if the notes contain markup.
export function reviewText(report:ReviewReport, journal:Journal, lang:Language, today:string) {
  const t = qualityText[lang]
  const history = new Map<string, Decision[]>()
  for (const entry of journal.entries) {
    const list = history.get(entry.caseId) ?? []
    list.push(entry)
    history.set(entry.caseId,list)
  }
  const lines = [
    'Did My Bus Move? · ' + t.title + ' · ' + today,
    t.noAlert, t.stale[freshness(report,today)], t.reportId + ' · SHA-256 ' + journal.digest,
    ...report.hashes.map((hash, i) => [
      i ? t.fileB : t.fileA, report.quality.versions[i] || t.unavailable,
      report.quality.coverage[i].map(v=>v ?? '—').join(' → '), hash,
    ].join(' · ')),
    t.dates + ' · ' + report.pairs.map(pair=>pair.join(' → ')).join(', '),
    t.cases + ' · ' + report.quality.cases.length,
  ]
  if (report.board) lines.push(t.board + ' · ' + report.board)
  for (const item of report.quality.cases) {
    const entries = history.get(item.id) ?? []
    const last = entries.at(-1)
    lines.push('', '––––––––––––––––––––––––––––––––––––––––',
      [t.case,item.id,item.agency,t.route+' '+item.route,t.kinds[item.kind]].join(' · '),
      item.oldDate + ' → ' + item.newDate + ' · ' + caseTitle(report,item,lang),
      t.why[item.kind], status(last)==='open' ? t.open : decisionLabel(last,lang))
    if (item.notice) lines.push(t.expected+' · '+(item.notice.previous ?? t.added)+' → '+item.notice.time,item.notice.url)
    if (item.counts) {
      lines.push(t.counts+' · '+[t.fileA,t.fileB].join(' / '),t.gap)
      for (const [i,d] of [item.oldDate,item.newDate].entries()) {
        lines.push(d + ' · ' + item.counts.slice(i*2,i*2+2).map(v=>v ?? '—').join(' / '))
      }
    }
    const disputed = new Set(item.conflict ? conflictMembers(report,item) : [])
    for (const index of item.rows) {
      for (const side of ['before','after'] as const) {
        const trip = report.rows[index][side]
        if (!trip) continue
        lines.push([side === 'before' ? t.fileA : t.fileB, trip.id, trip.from, clock(trip.time), trip.to, clock(trip.arrival)].join(' · '))
        if (item.conflict?.side === side && disputed.has(trip)) {
          const i = item.conflict.index
          const c = trip.calls[i]
          lines.push(c ? ['  '+t.conflict+' #'+(i+1), c[0], trip.stopIds?.[i], clock(c[1]), clock(c[2]),
            t.board+' '+(c[3]?t.regular:t.restricted), t.alight+' '+(c[4]?t.regular:t.restricted), c[5]?t.exact:t.estimate].join(' · ') : t.missing)
        }
      }
    }
    for (const entry of entries) lines.push('  '+entry.at+' · '+decisionLabel(entry,lang)+' · '+entry.evidence)
  }
  return lines.map(single).join('\n') + '\n'
}
