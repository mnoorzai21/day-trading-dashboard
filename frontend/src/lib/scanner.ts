// Display formats for the scanner table.

export function formatChange(pct: string): string {
  const value = Number(pct)
  return `${value >= 0 ? '+' : ''}${value.toFixed(2)}%`
}

export function formatVolume(volume: number): string {
  if (volume >= 1e9) return `${(volume / 1e9).toFixed(1)}B`
  if (volume >= 1e6) return `${(volume / 1e6).toFixed(1)}M`
  if (volume >= 1e3) return `${(volume / 1e3).toFixed(1)}K`
  return String(volume)
}

/** Huge values (9,049x) read better without decimals; normal ones keep one. */
export function formatRvol(rvol: string | null): string {
  if (rvol === null) return '—'
  const value = Number(rvol)
  return value >= 100 ? `${Math.round(value).toLocaleString('en-US')}x` : `${value.toFixed(1)}x`
}
