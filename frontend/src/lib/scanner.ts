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

/** How long ago an ISO time was, short: "12m", "3h", "2d". */
export function formatAge(iso: string, now: number = Date.now()): string {
  const minutes = Math.max(0, Math.floor((now - Date.parse(iso)) / 60_000))
  if (minutes < 60) return `${minutes}m`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h`
  return `${Math.floor(hours / 24)}d`
}
