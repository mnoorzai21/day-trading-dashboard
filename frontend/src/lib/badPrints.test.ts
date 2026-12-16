import { describe, expect, it } from 'vitest'
import type { Bar } from '../api/bars'
import { trimBadPrints } from './badPrints'

/** Quiet 1-minute bars around $370: 0.20 range, 1,000 shares each. */
function quietBars(count: number): Bar[] {
  return Array.from({ length: count }, (_, i) => ({
    symbol: 'TSLA',
    timeframe: '1m',
    start: new Date(Date.UTC(2026, 11, 15, 14, 30 + i)).toISOString(),
    open: '370.00',
    high: '370.10',
    low: '369.90',
    close: '370.05',
    volume: 1000,
  }))
}

describe('trimBadPrints', () => {
  it('trims a lone wick far from the price, keeping the body', () => {
    const bars = quietBars(21)
    bars[10] = { ...bars[10], low: '362.00' } // the TSLA hairline: $8 below, normal volume

    const cleaned = trimBadPrints(bars)

    expect(cleaned[10].low).toBe('370.00') // back to the body (the open)
    expect(cleaned[10].high).toBe('370.10')
    expect(cleaned[10].close).toBe('370.05')
  })

  it('keeps a news spike that comes with big volume', () => {
    const bars = quietBars(21)
    bars[10] = { ...bars[10], high: '378.00', volume: 50_000 }

    expect(trimBadPrints(bars)[10].high).toBe('378.00')
  })

  it('keeps a move that the next bar confirms', () => {
    const bars = quietBars(21)
    bars[10] = { ...bars[10], high: '378.00' }
    bars[11] = { ...bars[11], high: '377.50' } // the next bar trades up there too

    expect(trimBadPrints(bars)[10].high).toBe('378.00')
  })

  it('leaves normal bars untouched', () => {
    const bars = quietBars(21)
    expect(trimBadPrints(bars)).toEqual(bars)
  })
})
