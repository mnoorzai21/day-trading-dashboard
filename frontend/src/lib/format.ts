// Display helpers. Values arrive as decimal strings (or null when unknown).

const DASH = '–'

export function formatPrice(value: string | null): string {
  return value === null ? DASH : Number(value).toFixed(2)
}

/** A price on the tick traders use: cents from $1 up, 4 decimals below: "2.16", "0.5123". */
export function formatTick(value: string | null): string {
  if (value === null) return DASH
  const number = Number(value)
  return number.toFixed(number < 1 ? 4 : 2)
}

export function formatPercent(value: string | null): string {
  if (value === null) return DASH
  const number = Number(value)
  const sign = number > 0 ? '+' : ''
  return `${sign}${number.toFixed(2)}%`
}

/** RVol and other ratios, like the scanner and alerts: "92.2x" under 100, "2,799x" from 100. */
export function formatRatio(value: string | null): string {
  if (value === null) return DASH
  const number = Number(value)
  return number >= 100 ? `${Math.round(number).toLocaleString('en-US')}x` : `${number.toFixed(1)}x`
}

/** Share counts, always with one decimal above 1,000: 4.0M, 12.3M, 980.1K, 59. */
export function formatVolume(volume: number): string {
  if (volume >= 1e9) return `${(volume / 1e9).toFixed(1)}B`
  if (volume >= 1e6) return `${(volume / 1e6).toFixed(1)}M`
  if (volume >= 1e3) return `${(volume / 1e3).toFixed(1)}K`
  return String(volume)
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

/** A trading date for labels: "2026-12-15" -> "Dec 15". */
export function formatShortDate(isoDate: string): string {
  return new Date(`${isoDate}T12:00:00Z`).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  })
}

/** A news time in this computer's time zone: "9:41 AM" today, "Dec 15 9:41 AM" before. */
export function formatNewsTime(iso: string, now: Date = new Date()): string {
  const moment = new Date(iso)
  const time = moment.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
  if (moment.toDateString() === now.toDateString()) return time
  const day = moment.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
  return `${day} ${time}`
}
