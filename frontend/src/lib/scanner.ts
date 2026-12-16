// Display formats for the scanner table.

export function formatChange(pct: string): string {
  const value = Number(pct)
  return `${value >= 0 ? '+' : ''}${value.toFixed(2)}%`
}

// One volume format for the whole app (watchlist, scanner, float).
export { formatVolume } from './format'

/** Huge values (9,049x) read better without decimals; normal ones keep one. */
export function formatRvol(rvol: string | null): string {
  if (rvol === null) return '—'
  const value = Number(rvol)
  return value >= 100 ? `${Math.round(value).toLocaleString('en-US')}x` : `${value.toFixed(1)}x`
}
