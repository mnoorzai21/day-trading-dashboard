// Small formatting helpers for the Level 2 panel.

function decimals(price: string): number {
  const dot = price.indexOf('.')
  return dot === -1 ? 0 : price.length - dot - 1
}

/** Ask − bid, printed with as many decimals as the prices have (at least 2), e.g. "0.03". */
export function spread(bid: string, ask: string): string {
  const places = Math.max(decimals(bid), decimals(ask), 2)
  return (Number(ask) - Number(bid)).toFixed(places)
}

/** "NSDQ" for one venue, "NSDQ +2" for three. The full list shows on hover. */
export function venueLabel(venues: string[]): string {
  if (venues.length <= 1) return venues[0] ?? ''
  return `${venues[0]} +${venues.length - 1}`
}

/** "709.4" → "709.40", "700" → "700.00"; longer prices keep their digits ("1.2345"). */
export function displayPrice(price: string): string {
  const missing = 2 - decimals(price)
  if (missing <= 0) return price
  return price.includes('.') ? price + '0'.repeat(missing) : `${price}.00`
}
