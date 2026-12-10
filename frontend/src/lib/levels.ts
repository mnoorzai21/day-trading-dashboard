// Key intraday levels computed from 1m bars, in New York market time:
//   previous day high/low/close: the previous trading day's regular session (9:30–16:00 ET)
//   overnight high/low: 20:00 ET the evening before → 4:00 ET
//   pre-market high/low: 4:00–9:30 ET
//   opening range high/low: the first few minutes after 9:30 ET (5 by default)
//   VWAP: regular session, sum(typical price × volume) / sum(volume)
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

/** "2026-12-09" → "2026-12-08" (calendar day, not trading day). */
export function previousDate(date: string): string {
  const day = new Date(`${date}T12:00:00Z`)
  day.setUTCDate(day.getUTCDate() - 1)
  return day.toISOString().slice(0, 10)
}

const isRegular = (minutes: number) => minutes >= REGULAR_START && minutes < REGULAR_END

export interface Range {
  high: number
  low: number
}

function extend(range: Range | null, bar: Bar): Range {
  const high = Number(bar.high)
  const low = Number(bar.low)
  return range ? { high: Math.max(range.high, high), low: Math.min(range.low, low) } : { high, low }
}

export interface VwapPoint {
  start: string
  value: number
}

export interface Levels {
  previousDay: (Range & { close: number }) | null
  overnight: Range | null
  preMarket: Range | null
  openingRange: Range | null
  vwap: VwapPoint[]
}

export const NO_LEVELS: Levels = {
  previousDay: null,
  overnight: null,
  preMarket: null,
  openingRange: null,
  vwap: [],
}

/**
 * Levels for the most recent trading day in the bars: the latest New York date that has a bar
 * between 4:00 and 20:00 (overnight bars after 20:00 belong to the next trading day).
 */
export function computeLevels(bars: Bar[], openingMinutes = 5): Levels {
  const times = bars.map((bar) => toEt(bar.start))
  const day = times.findLast((t) => t.minutes >= PRE_MARKET_START && t.minutes < AFTER_HOURS_END)
  if (!day) return NO_LEVELS

  const evening = previousDate(day.date)
  // The latest earlier date with regular-session bars (skips weekends and holidays).
  const priorDay = times.findLast((t) => t.date < day.date && isRegular(t.minutes))?.date

  let previous: Range | null = null
  let previousClose: number | null = null
  let overnight: Range | null = null
  let preMarket: Range | null = null
  let openingRange: Range | null = null
  let priceVolume = 0
  let volume = 0
  const vwap: VwapPoint[] = []

  for (const [i, bar] of bars.entries()) {
    const { date, minutes } = times[i]

    if (date === priorDay && isRegular(minutes)) {
      previous = extend(previous, bar)
      previousClose = Number(bar.close) // bars are oldest first, so the last one wins
    }
    const lastEvening = date === evening && minutes >= AFTER_HOURS_END
    const earlyMorning = date === day.date && minutes < PRE_MARKET_START
    if (lastEvening || earlyMorning) overnight = extend(overnight, bar)

    if (date !== day.date) continue
    if (minutes >= PRE_MARKET_START && minutes < REGULAR_START) {
      preMarket = extend(preMarket, bar)
    }
    if (minutes >= REGULAR_START && minutes < REGULAR_START + openingMinutes) {
      openingRange = extend(openingRange, bar)
    }
    if (isRegular(minutes)) {
      const typical = (Number(bar.high) + Number(bar.low) + Number(bar.close)) / 3
      priceVolume += typical * bar.volume
      volume += bar.volume
      if (volume > 0) vwap.push({ start: bar.start, value: priceVolume / volume })
    }
  }

  const previousDay =
    previous && previousClose !== null ? { ...previous, close: previousClose } : null
  return { previousDay, overnight, preMarket, openingRange, vwap }
}
