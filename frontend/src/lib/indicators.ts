// Moving averages and MACD over close prices. Each result lines up with the input:
// value i belongs to bar i, and null means "not enough bars yet" (the warm-up).

import type { Bar } from '../api/bars'

export type Series = (number | null)[]

export interface LinePoint {
  start: string
  value: number
}

/** Simple moving average: the plain average of the last `period` values. */
export function sma(values: number[], period: number): Series {
  const out: Series = values.map(() => null)
  let sum = 0
  values.forEach((value, i) => {
    sum += value
    if (i >= period) sum -= values[i - period]
    if (i >= period - 1) out[i] = sum / period
  })
  return out
}

/**
 * Exponential moving average: recent values weigh more. It starts at bar `period - 1`,
 * seeded with the SMA of the first `period` values (the standard way to start it).
 */
export function ema(values: number[], period: number): Series {
  const out: Series = values.map(() => null)
  if (values.length < period) return out

  const k = 2 / (period + 1)
  let previous = values.slice(0, period).reduce((a, b) => a + b, 0) / period
  out[period - 1] = previous
  for (let i = period; i < values.length; i++) {
    previous = values[i] * k + previous * (1 - k)
    out[i] = previous
  }
  return out
}

export interface Macd {
  macd: Series // fast EMA − slow EMA
  signal: Series // EMA of the MACD line
  histogram: Series // MACD − signal
}

/** MACD (12, 26, 9 by default). The signal line needs slow + signal − 1 bars to start. */
export function macd(values: number[], fast = 12, slow = 26, signalPeriod = 9): Macd {
  const fastEma = ema(values, fast)
  const slowEma = ema(values, slow)
  const line: Series = values.map((_, i) => {
    const f = fastEma[i]
    const s = slowEma[i]
    return f === null || s === null ? null : f - s
  })

  // The signal is an EMA of the MACD line, starting where the MACD line starts.
  const signal: Series = values.map(() => null)
  const first = line.findIndex((v) => v !== null)
  if (first >= 0) {
    const started = line.slice(first).map((v) => v ?? 0)
    ema(started, signalPeriod).forEach((v, i) => {
      signal[first + i] = v
    })
  }

  const histogram: Series = line.map((v, i) => {
    const s = signal[i]
    return v === null || s === null ? null : v - s
  })
  return { macd: line, signal, histogram }
}

/** Close prices as numbers, for the math above. */
export function closes(bars: Bar[]): number[] {
  return bars.map((bar) => Number(bar.close))
}

/** Pairs each value with its bar's time and drops the warm-up nulls, ready to draw. */
export function toPoints(bars: Bar[], values: Series): LinePoint[] {
  const points: LinePoint[] = []
  values.forEach((value, i) => {
    if (value !== null) points.push({ start: bars[i].start, value })
  })
  return points
}

export interface ChartIndicators {
  ema9: LinePoint[]
  ema20: LinePoint[]
  sma200: LinePoint[]
  macd: LinePoint[]
  signal: LinePoint[]
  histogram: LinePoint[]
}

export const NO_INDICATORS: ChartIndicators = {
  ema9: [],
  ema20: [],
  sma200: [],
  macd: [],
  signal: [],
  histogram: [],
}

/** Everything the chart draws besides candles, volume and the intraday levels. */
export function computeIndicators(bars: Bar[]): ChartIndicators {
  const values = closes(bars)
  const m = macd(values)
  return {
    ema9: toPoints(bars, ema(values, 9)),
    ema20: toPoints(bars, ema(values, 20)),
    sma200: toPoints(bars, sma(values, 200)),
    macd: toPoints(bars, m.macd),
    signal: toPoints(bars, m.signal),
    histogram: toPoints(bars, m.histogram),
  }
}
