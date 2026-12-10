import { describe, expect, it } from 'vitest'
import type { Bar } from '../api/bars'
import { closes, computeIndicators, ema, macd, sma, toPoints } from './indicators'

const flat = (length: number, value = 100) => Array.from({ length }, () => value)

describe('sma', () => {
  it('averages the last N values', () => {
    expect(sma([1, 2, 3, 4, 5], 3)).toEqual([null, null, 2, 3, 4])
  })

  it('is all null when there are fewer values than the period', () => {
    expect(sma([1, 2], 3)).toEqual([null, null])
  })
})

describe('ema', () => {
  it('starts with the SMA of the first N values, then weights recent values more', () => {
    // period 3 → k = 0.5; seed = (1+2+3)/3 = 2; then 4×0.5 + 2×0.5 = 3; then 5×0.5 + 3×0.5 = 4
    expect(ema([1, 2, 3, 4, 5], 3)).toEqual([null, null, 2, 3, 4])
  })

  it('reacts faster than the SMA to a jump', () => {
    const values = [...flat(20), 110]
    const lastEma = ema(values, 9).at(-1) ?? 0
    const lastSma = sma(values, 9).at(-1) ?? 0
    expect(lastEma).toBeGreaterThan(lastSma)
  })

  it('is all null when there are fewer values than the period', () => {
    expect(ema([1, 2], 3)).toEqual([null, null])
  })
})

describe('macd', () => {
  it('waits for the warm-up: MACD at bar 26, signal at bar 34', () => {
    const result = macd(flat(40))
    expect(result.macd.findIndex((v) => v !== null)).toBe(25)
    expect(result.signal.findIndex((v) => v !== null)).toBe(33)
    expect(result.histogram.findIndex((v) => v !== null)).toBe(33)
  })

  it('is zero on a flat price', () => {
    const result = macd(flat(40))
    expect(result.macd.at(-1)).toBeCloseTo(0)
    expect(result.signal.at(-1)).toBeCloseTo(0)
    expect(result.histogram.at(-1)).toBeCloseTo(0)
  })

  it('is positive in an uptrend', () => {
    const rising = Array.from({ length: 60 }, (_, i) => 100 + i)
    expect(macd(rising).macd.at(-1)).toBeGreaterThan(0)
  })
})

describe('toPoints', () => {
  it('pairs values with bar times and drops the warm-up', () => {
    const bars = ['10:00', '10:01', '10:02'].map((time, i): Bar => ({
      symbol: 'SPY',
      timeframe: '1m',
      start: `2026-12-10T${time}:00Z`,
      open: '1',
      high: '1',
      low: '1',
      close: String(i + 1),
      volume: 1,
    }))
    expect(closes(bars)).toEqual([1, 2, 3])
    expect(toPoints(bars, [null, 1.5, 2.5])).toEqual([
      { start: '2026-12-10T10:01:00Z', value: 1.5 },
      { start: '2026-12-10T10:02:00Z', value: 2.5 },
    ])
  })
})

describe('computeIndicators', () => {
  it('starts each line after its warm-up', () => {
    const bars = Array.from({ length: 40 }, (_, i): Bar => ({
      symbol: 'SPY',
      timeframe: '1m',
      start: new Date(Date.UTC(2026, 11, 10, 15, i)).toISOString(),
      open: '100',
      high: '101',
      low: '99',
      close: String(100 + i),
      volume: 100,
    }))
    const result = computeIndicators(bars)
    expect(result.ema9).toHaveLength(32) // bars 9–40
    expect(result.ema20).toHaveLength(21) // bars 20–40
    expect(result.sma200).toHaveLength(0) // needs 200 bars
    expect(result.macd).toHaveLength(15) // bars 26–40
    expect(result.signal).toHaveLength(7) // bars 34–40
  })
})
