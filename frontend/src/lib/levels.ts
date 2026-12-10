// Key intraday levels computed from 1m bars, in New York market time:
//   pre-market high/low: 4:00–9:30 ET
//   VWAP: regular session 9:30–16:00 ET, sum(typical price × volume) / sum(volume)
// Numbers here are for drawing only; exact prices stay as strings in the API data.

import type { Bar } from '../api/bars'

const PRE_MARKET_START = 4 * 60
const REGULAR_START = 9 * 60 + 30
const REGULAR_END = 16 * 60
const AFTER_HOURS_END = 20 * 60

const etFormat = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

export interface EtTime {
  date: string // "2026-12-09"
  minutes: number // minutes since midnight, New York time
}

/** UTC ISO time → New York date and time of day (handles daylight saving time). */
export function toEt(iso: string): EtTime {
  const parts: Record<string, string> = {}
  for (const part of etFormat.formatToParts(new Date(iso))) parts[part.type] = part.value
  return {
    date: `${parts.year}-${parts.month}-${parts.day}`,
    minutes: Number(parts.hour) * 60 + Number(parts.minute),
  }
}

export interface VwapPoint {
  start: string
  value: number
}

export interface Levels {
  preMarketHigh: number | null
  preMarketLow: number | null
  vwap: VwapPoint[]
}

export const NO_LEVELS: Levels = { preMarketHigh: null, preMarketLow: null, vwap: [] }

/**
 * Levels for the most recent trading day in the bars: the latest New York date that has a bar
 * between 4:00 and 20:00 (overnight bars after 20:00 belong to the next trading day).
 */
export function computeLevels(bars: Bar[]): Levels {
  const times = bars.map((bar) => toEt(bar.start))
  const day = times.findLast((t) => t.minutes >= PRE_MARKET_START && t.minutes < AFTER_HOURS_END)
  if (!day) return NO_LEVELS

  let preMarketHigh: number | null = null
  let preMarketLow: number | null = null
  let priceVolume = 0
  let volume = 0
  const vwap: VwapPoint[] = []

  bars.forEach((bar, i) => {
    const { date, minutes } = times[i]
    if (date !== day.date) return

    if (minutes >= PRE_MARKET_START && minutes < REGULAR_START) {
      const high = Number(bar.high)
      const low = Number(bar.low)
      preMarketHigh = preMarketHigh === null ? high : Math.max(preMarketHigh, high)
      preMarketLow = preMarketLow === null ? low : Math.min(preMarketLow, low)
    } else if (minutes >= REGULAR_START && minutes < REGULAR_END) {
      const typical = (Number(bar.high) + Number(bar.low) + Number(bar.close)) / 3
      priceVolume += typical * bar.volume
      volume += bar.volume
      if (volume > 0) vwap.push({ start: bar.start, value: priceVolume / volume })
    }
  })

  return { preMarketHigh, preMarketLow, vwap }
}
