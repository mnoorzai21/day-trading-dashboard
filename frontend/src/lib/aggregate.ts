// Builds longer bars from shorter ones, e.g. 5-minute bars from 1-minute bars.
// Buckets line up with the clock (09:30, 09:35, …), because they're whole multiples of the
// bar length since 1970 in UTC, and every market time zone is a whole number of hours from UTC.

import type { Bar, Timeframe } from '../api/bars'

export const higher = (a: string, b: string) => (Number(b) > Number(a) ? b : a)
export const lower = (a: string, b: string) => (Number(b) < Number(a) ? b : a)

/** Combine bars into `minutes`-long bars. Input must be oldest first, as the API returns it. */
export function aggregate(bars: Bar[], minutes: number, timeframe: Timeframe): Bar[] {
  const size = minutes * 60_000
  const out: Bar[] = []
  for (const bar of bars) {
    const bucket = Math.floor(Date.parse(bar.start) / size) * size
    const start = new Date(bucket).toISOString()
    const last = out[out.length - 1]
    if (last && last.start === start) {
      out[out.length - 1] = {
        ...last,
        high: higher(last.high, bar.high),
        low: lower(last.low, bar.low),
        close: bar.close,
        volume: last.volume + bar.volume,
      }
    } else {
      out.push({ ...bar, timeframe, start })
    }
  }
  return out
}
