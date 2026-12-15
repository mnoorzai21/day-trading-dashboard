// Keeps the 1-minute bars current from live quotes, so the chart moves without a backfill.

import type { Bar } from '../api/bars'
import { higher, lower } from './aggregate'

export interface Tick {
  time: string // ISO time of the quote
  price: string // last trade price, exact
  volume: number // shares traded since the previous tick
}

/**
 * Apply one live quote to 1m bars (oldest first). Returns a new array; earlier bars are reused.
 *   same minute as the last bar → extend it (high, low, close, volume)
 *   a later minute              → start a new bar at that price
 *   an earlier minute           → ignore it (a late quote)
 */
export function applyTick(bars: Bar[], tick: Tick): Bar[] {
  const last = bars[bars.length - 1]
  if (!last) return bars

  const minute = Math.floor(Date.parse(tick.time) / 60_000) * 60_000
  const lastStart = Date.parse(last.start)
  if (minute < lastStart) return bars

  if (minute === lastStart) {
    const extended: Bar = {
      ...last,
      high: higher(last.high, tick.price),
      low: lower(last.low, tick.price),
      close: tick.price,
      volume: last.volume + tick.volume,
    }
    return [...bars.slice(0, -1), extended]
  }

  const fresh: Bar = {
    symbol: last.symbol,
    timeframe: last.timeframe,
    start: new Date(minute).toISOString(),
    open: tick.price,
    high: tick.price,
    low: tick.price,
    close: tick.price,
    volume: tick.volume,
  }
  return [...bars, fresh]
}
