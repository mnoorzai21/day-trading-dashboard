// Position sizing for long trades: how many shares keep the loss at the stop within your risk.

export interface SizingInput {
  risk: number | null // dollars you accept losing if the stop is hit
  entry: number | null
  stop: number | null
  maxPosition?: number | null // optional cap on the position's cost, e.g. buying power
}

export type SizingResult =
  | {
      ok: true
      shares: number
      cost: number
      riskPerShare: number
      actualRisk: number // after rounding down to whole shares
      target2R: number // where the gain is twice the risk
      target3R: number
      cappedByMax: boolean
    }
  | { ok: false; reason: string }

const EPSILON = 1e-9 // so 50 / 0.2 counts as 250 shares, not 249.999…

export function sizePosition({ risk, entry, stop, maxPosition }: SizingInput): SizingResult {
  if (risk === null || risk <= 0) return { ok: false, reason: 'Enter the dollars you will risk' }
  if (entry === null || entry <= 0) return { ok: false, reason: 'Enter an entry price' }
  if (stop === null || stop <= 0) return { ok: false, reason: 'Enter your stop to size the trade' }
  if (stop >= entry) {
    return { ok: false, reason: 'Stop must be below the entry (long trades only)' }
  }

  const riskPerShare = entry - stop
  const byRisk = Math.floor(risk / riskPerShare + EPSILON)
  const byMax =
    maxPosition != null && maxPosition > 0
      ? Math.floor(maxPosition / entry + EPSILON)
      : Number.POSITIVE_INFINITY
  const shares = Math.min(byRisk, byMax)
  if (shares < 1) {
    return {
      ok: false,
      reason: byMax < 1 ? 'Max $ buys less than one share' : 'Risk $ is less than one share’s risk',
    }
  }
  return {
    ok: true,
    shares,
    cost: shares * entry,
    riskPerShare,
    actualRisk: shares * riskPerShare,
    target2R: entry + 2 * riskPerShare,
    target3R: entry + 3 * riskPerShare,
    cappedByMax: byMax < byRisk,
  }
}

/** "$1,000" or " 2.39 " -> a number; empty or invalid -> null. */
export function parseAmount(text: string): number | null {
  const cleaned = text.replace(/[$,\s]/g, '')
  if (cleaned === '') return null
  const value = Number(cleaned)
  return Number.isFinite(value) ? value : null
}

/** Prices as traders read them: 4 decimals under $1, 2 above. */
export function formatPrice(value: number): string {
  return value.toFixed(value < 1 ? 4 : 2)
}

export function formatMoney(value: number): string {
  return `$${value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

/** A price on the tick traders use: cents from $1 up, 4 decimals below. "down" is for stops,
 *  so rounding never moves a stop above the level it came from. */
export function toTick(text: string, direction: 'nearest' | 'down' = 'nearest'): string {
  const value = parseAmount(text)
  if (value === null) return text
  const places = value < 1 ? 4 : 2
  const factor = 10 ** places
  const scaled = value * factor
  const rounded = direction === 'down' ? Math.floor(scaled + 1e-9) : Math.round(scaled)
  return (rounded / factor).toFixed(places)
}
