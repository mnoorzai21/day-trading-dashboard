import { describe, expect, it } from 'vitest'
import type { Bar } from '../api/bars'
import { NO_LEVELS, computeLevels, previousDate, toEt } from './levels'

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

describe('previousDate', () => {
  it('goes back one calendar day, across months and years', () => {
    expect(previousDate('2026-12-10')).toBe('2026-12-09')
    expect(previousDate('2026-03-01')).toBe('2026-02-28')
    expect(previousDate('2027-01-01')).toBe('2026-12-31')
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
    expect(levels.preMarket).toEqual({ high: 722.5, low: 718.25 })
  })

  it('takes the overnight session from 20:00 the evening before to 4:00', () => {
    const levels = computeLevels([
      bar('2026-12-09T00:59:00Z', '800.00', '600.00', '700.00'), // Dec 8, 19:59 ET, after-hours
      bar('2026-12-09T01:00:00Z', '721.00', '718.00', '720.00'), // Dec 8, 20:00 ET
      bar('2026-12-09T08:59:00Z', '723.00', '719.00', '720.00'), // Dec 9, 3:59 ET
      bar('2026-12-09T09:00:00Z', '730.00', '710.00', '720.00'), // Dec 9, 4:00 ET, pre-market
    ])
    expect(levels.overnight).toEqual({ high: 723, low: 718 })
  })

  it('takes the previous day from its regular session, with the last close', () => {
    const levels = computeLevels([
      bar('2026-12-08T14:29:00Z', '800.00', '600.00', '700.00'), // Dec 8, 9:29 ET, pre-market
      bar('2026-12-08T14:30:00Z', '725.00', '715.00', '720.00'), // Dec 8, 9:30 ET
      bar('2026-12-08T20:59:00Z', '722.00', '716.00', '719.50'), // Dec 8, 15:59 ET, last bar
      bar('2026-12-08T21:00:00Z', '900.00', '500.00', '700.00'), // Dec 8, 16:00 ET, after-hours
      bar('2026-12-09T09:00:00Z', '721.00', '719.00', '720.00'), // Dec 9, today
    ])
    expect(levels.previousDay).toEqual({ high: 725, low: 715, close: 719.5 })
  })

  it('finds the previous trading day across a weekend', () => {
    const levels = computeLevels([
      bar('2026-12-04T15:00:00Z', '710.00', '705.00', '708.00'), // Friday, regular
      bar('2026-12-07T09:00:00Z', '712.00', '709.00', '711.00'), // Monday, pre-market
    ])
    expect(levels.previousDay).toEqual({ high: 710, low: 705, close: 708 })
  })

  it('takes the opening range from the first 5 minutes after 9:30', () => {
    const levels = computeLevels([
      bar('2026-12-09T14:30:00Z', '721.00', '719.00', '720.00'), // 9:30
      bar('2026-12-09T14:34:00Z', '722.00', '718.50', '720.00'), // 9:34
      bar('2026-12-09T14:35:00Z', '730.00', '710.00', '720.00'), // 9:35, after the range
    ])
    expect(levels.openingRange).toEqual({ high: 722, low: 718.5 })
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

  it('uses only the latest trading day for today’s levels', () => {
    const levels = computeLevels([
      bar('2026-12-08T10:00:00Z', '999.00', '1.00', '500.00'), // yesterday's pre-market
      bar('2026-12-09T10:00:00Z', '721.00', '719.00', '720.00'), // today's pre-market
    ])
    expect(levels.preMarket).toEqual({ high: 721, low: 719 })
  })

  it('treats overnight bars after 8 PM ET as not starting a new day', () => {
    const levels = computeLevels([
      bar('2026-12-09T10:00:00Z', '721.00', '719.00', '720.00'), // 5:00 ET pre-market
      bar('2026-12-10T02:00:00Z', '730.00', '730.00', '730.00'), // 9 PM ET overnight
    ])
    expect(levels.preMarket).toEqual({ high: 721, low: 719 })
  })
})
