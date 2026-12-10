import { describe, expect, it } from 'vitest'
import type { Bar } from '../api/bars'
import { toCandles, toTime, toVolume } from './candles'

function makeBar(overrides: Partial<Bar> = {}): Bar {
  return {
    symbol: 'SPY',
    timeframe: '1m',
    start: '2026-12-09T14:30:00Z',
    open: '720.10',
    high: '720.55',
    low: '720.00',
    close: '720.3427',
    volume: 1479,
    ...overrides,
  }
}

describe('toTime', () => {
  it('converts an ISO time to UTC seconds', () => {
    expect(toTime('2026-12-09T14:30:00Z')).toBe(Date.UTC(2026, 11, 9, 14, 30) / 1000)
  })
})

describe('toCandles', () => {
  it('turns price strings into numbers', () => {
    const [candle] = toCandles([makeBar()])
    expect(candle).toEqual({
      time: toTime('2026-12-09T14:30:00Z'),
      open: 720.1,
      high: 720.55,
      low: 720,
      close: 720.3427,
    })
  })

  it('keeps the order of the bars', () => {
    const bars = [makeBar(), makeBar({ start: '2026-12-09T14:31:00Z' })]
    expect(toCandles(bars).map((c) => c.time)).toEqual(bars.map((b) => toTime(b.start)))
  })
})

describe('toVolume', () => {
  it('colors up bars and down bars differently', () => {
    const [up, down] = toVolume([
      makeBar({ open: '720.00', close: '720.50' }),
      makeBar({ open: '720.50', close: '720.00' }),
    ])
    expect(up.value).toBe(1479)
    expect(up.color).not.toBe(down.color)
  })
})
