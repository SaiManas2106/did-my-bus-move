import { evaluate } from './evidence.mjs'

const result = evaluate()
console.log('Blekinge · December 2026 · frozen evidence from 12 December')
console.table(result.rows)
console.log(`Matched facts out of ${result.count} across three selected changes`)
console.log(`  Notice alone             ${result.explicit}`)
console.log(`  Notice with arithmetic   ${result.derivable}`)
console.log(`  Pilot records            ${result.pilot}`)
console.log(`Dated journeys matched     ${result.datedMatches}/${result.datedCount}`)
console.log(`Unverified dates withheld  ${result.withheld}/${result.excludedCount}`)
console.log('Fixed data checks only. No live queries or measurements of rider behavior.')
if (result.errors.length) {
  for (const error of result.errors) console.error(error)
  process.exitCode = 1
}
