// Display helpers. Values arrive as decimal strings (or null when unknown).

const DASH = '–'

export function formatPrice(value: string | null): string {
  return value === null ? DASH : Number(value).toFixed(2)
}

export function formatPercent(value: string | null): string {
  if (value === null) return DASH
  const number = Number(value)
  const sign = number > 0 ? '+' : ''
  return `${sign}${number.toFixed(2)}%`
}

export function formatRatio(value: string | null): string {
  return value === null ? DASH : `${Number(value).toFixed(2)}x`
}

const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })

export function formatVolume(value: number): string {
  return compact.format(value)
}

/** CSS class for coloring a signed value: "up" (green), "down" (red), or "". */
export function trendClass(value: string | null): string {
  if (value === null) return ''
  const number = Number(value)
  return number > 0 ? 'up' : number < 0 ? 'down' : ''
}

const SESSION_LABELS: Record<string, string> = {
  overnight: 'Overnight',
  pre_market: 'Pre-market',
  regular: 'Regular',
  after_hours: 'After-hours',
  closed: 'Closed',
}

export function formatSession(session: string): string {
  return SESSION_LABELS[session] ?? session
}
