export type Study = 'boarding' | 'original' | 'latest' | 'ronneby' | 'sunday'

// Keep existing shared links stable, including those without a study parameter.
// The legacy trip-pairing results reuse the boarding study's T and C cases.
export function selectedStudy(search:URLSearchParams):Study {
  if (search.get('method')==='original') return 'original'
  const requested = search.get('study')
  if (requested==='latest' || requested==='ronneby' || requested==='sunday') return requested
  const id = search.get('case')??''
  if (/^[UJ]\d{2}$/.test(id)) return 'sunday'
  if (/^[ABDEFG]\d{2}$/.test(id)) return 'ronneby'
  return /^[SKR]\d{2}$/.test(id) ? 'latest' : 'boarding'
}
