export type Study = 'boarding' | 'original' | 'latest' | 'ronneby' | 'sunday' | 'west' | 'north' | 'fresh'

// Keep existing shared links stable, including those without a study parameter.
// The legacy trip-pairing results reuse the boarding study's T and C cases.
export function selectedStudy(search:URLSearchParams):Study {
  if (search.get('method')==='original') return 'original'
  const requested = search.get('study')
  if (requested==='latest' || requested==='ronneby' || requested==='sunday' || requested==='west' || requested==='north' || requested==='fresh') return requested
  const id = search.get('case')??''
  if (/^[PQ]\d{2}$/.test(id)) return 'fresh'
  if (/^[NZ]\d{2}$/.test(id)) return 'north'
  if (/^[WY]\d{2}$/.test(id)) return 'west'
  if (/^[UJ]\d{2}$/.test(id)) return 'sunday'
  if (/^[ABDEFG]\d{2}$/.test(id)) return 'ronneby'
  return /^[SKR]\d{2}$/.test(id) ? 'latest' : 'boarding'
}
