// Helpers for the Time & Sales panel.

import type { Trade } from '../api/tape'

export const MIN_LARGE = 1_000 // shares; never call anything smaller "large"
export const LARGE_MULTIPLE = 5 // large = at least 5× the typical (median) print

/** The middle value (or the average of the two middle values). 0 for an empty list. */
export function median(values: number[]): number {
  if (values.length === 0) return 0
  const sorted = [...values].sort((a, b) => a - b)
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
}

/**
 * Size from which a print counts as large, relative to this symbol's own recent prints.
 * The median ignores a few giant prints, so one big order can't hide the next ones.
 */
export function largeThreshold(trades: Trade[]): number {
  const typical = median(trades.map((trade) => trade.size))
  return Math.max(MIN_LARGE, Math.round(LARGE_MULTIPLE * typical))
}

/**
 * A unique React key for each print (the list is newest first).
 *
 * Identical prints (same time, price and size) are normal, e.g. many 100-share lots in one
 * second, so each repeat gets a counter. Counting from the OLDEST print keeps the keys of rows
 * already on screen unchanged when a new print arrives on top. Duplicate keys would make React
 * mix up rows or stop showing new ones.
 */
export function tradeKeys(trades: Trade[]): string[] {
  const seen = new Map<string, number>()
  const keys = new Array<string>(trades.length)
  for (let i = trades.length - 1; i >= 0; i--) {
    const trade = trades[i]
    const base = `${trade.time}-${trade.price}-${trade.size}`
    const count = seen.get(base) ?? 0
    seen.set(base, count + 1)
    keys[i] = `${base}-${count}`
  }
  return keys
}

const timeFormat = new Intl.DateTimeFormat(undefined, {
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
})

/** Trade time in the viewer's local time zone, e.g. "10:20:23 AM". */
export function formatTradeTime(iso: string): string {
  return timeFormat.format(new Date(iso))
}
