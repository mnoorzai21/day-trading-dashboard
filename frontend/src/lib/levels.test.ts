import { describe, expect, it } from 'vitest'
import type { Bar } from '../api/bars'
import { NO_LEVELS, computeLevels, toEt } from './levels'

function bar(start: string, high: string, low: string, close: string, volume = 100): Bar {
  return { symbol: 'SPY', timeframe: '1m', start, open: close, high, low, close, volume }
}

describe('toEt', () => {
  it('converts winter UTC times to New York time (UTC-5)', () => {
    expect(toEt('2026-12-09T14:30:00Z')).toEqual({ date: '2026-12-09', minutes: 9 * 60 + 30 })
  })

  it('handles daylight saving time (UTC-4)', () => {
    expect(toEt('2026-07-08T13:30:00Z')).toEqual({ date: '2026-07-08', minutes: 9 * 60 + 30 })
  })

  it('rolls the date at New York midnight, not UTC midnight', () => {
    expect(toEt('2026-12-10T01:00:00Z').date).toBe('2026-12-09') // 8 PM ET
  })
})

describe('computeLevels', () => {
  it('returns nothing for no bars', () => {
    expect(computeLevels([])).toEqual(NO_LEVELS)
  })

  it('takes pre-market high and low from 4:00 to 9:30 ET only', () => {
    const levels = computeLevels([
      bar('2026-12-09T08:59:00Z', '730.00', '700.00', '710.00'), // 3:59 ET, overnight
      bar('2026-12-09T09:00:00Z', '721.00', '719.00', '720.00'), // 4:00 ET
      bar('2026-12-09T14:29:00Z', '722.50', '718.25', '720.00'), // 9:29 ET
      bar('2026-12-09T14:30:00Z', '725.00', '715.00', '720.00'), // 9:30 ET, regular
    ])
    expect(levels.preMarketHigh).toBe(722.5)
    expect(levels.preMarketLow).toBe(718.25)
  })

  it('computes VWAP over the regular session only', () => {
    const levels = computeLevels([
      bar('2026-12-09T14:00:00Z', '800.00', '800.00', '800.00', 1000), // pre-market
      bar('2026-12-09T14:30:00Z', '12.00', '9.00', '9.00', 100), // typical 10
      bar('2026-12-09T14:31:00Z', '22.00', '19.00', '19.00', 300), // typical 20
      bar('2026-12-09T21:00:00Z', '900.00', '900.00', '900.00', 1000), // 16:00, after-hours
    ])
    expect(levels.vwap.map((p) => p.value)).toEqual([10, 17.5]) // (10×100 + 20×300) / 400
  })

  it('uses only the latest trading day', () => {
    const levels = computeLevels([
      bar('2026-12-08T10:00:00Z', '999.00', '1.00', '500.00'), // yesterday's pre-market
      bar('2026-12-09T10:00:00Z', '721.00', '719.00', '720.00'), // today's pre-market
    ])
    expect(levels.preMarketHigh).toBe(721)
    expect(levels.preMarketLow).toBe(719)
  })

  it('treats overnight bars after 8 PM ET as not starting a new day', () => {
    const levels = computeLevels([
      bar('2026-12-09T10:00:00Z', '721.00', '719.00', '720.00'), // 5:00 ET pre-market
      bar('2026-12-10T02:00:00Z', '730.00', '730.00', '730.00'), // 9 PM ET overnight
    ])
    expect(levels.preMarketHigh).toBe(721)
  })
})
