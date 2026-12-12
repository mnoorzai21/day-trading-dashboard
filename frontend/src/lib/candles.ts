// Converts API bars into the shapes lightweight-charts draws.
// Strings become numbers only here, for drawing; the exact values stay in the API data.

import type { CandlestickData, HistogramData, UTCTimestamp } from 'lightweight-charts'
import type { Bar } from '../api/bars'

// Same values as --up / --down in index.css (a canvas can't read CSS variables).
export const UP_COLOR = '#26c281'
export const DOWN_COLOR = '#ff5c5c'
const UP_VOLUME = 'rgba(38, 194, 129, 0.35)'
const DOWN_VOLUME = 'rgba(255, 92, 92, 0.35)'

/** ISO time string → seconds since 1970 (UTC), the time format the chart expects. */
export function toTime(iso: string): UTCTimestamp {
  return Math.floor(Date.parse(iso) / 1000) as UTCTimestamp
}

export function toCandles(
  bars: Bar[],
  time: (iso: string) => UTCTimestamp = toTime,
): CandlestickData<UTCTimestamp>[] {
  return bars.map((bar) => ({
    time: time(bar.start),
    open: Number(bar.open),
    high: Number(bar.high),
    low: Number(bar.low),
    close: Number(bar.close),
  }))
}

export function toVolume(
  bars: Bar[],
  time: (iso: string) => UTCTimestamp = toTime,
): HistogramData<UTCTimestamp>[] {
  return bars.map((bar) => ({
    time: time(bar.start),
    value: bar.volume,
    color: Number(bar.close) >= Number(bar.open) ? UP_VOLUME : DOWN_VOLUME,
  }))
}
