import { describe, expect, it } from 'vitest'
import type { Timeframe } from '../api/bars'
import { DAILY_BARS, INTRADAY_BARS, demoBars, parseTimeframe } from './bars'
import { STOCKS, toRow } from './market'

const START = Date.parse('2026-12-17T14:00:00Z') // a Thursday
const MINUTE = 60_000
const NOW = START + 7 * MINUTE + 20_000 // mid-bar, so the newest bar is still forming
const TIMEFRAMES: Timeframe[] = ['1m', '5m', '15m', '1h', '1d']

describe('demo bars', () => {
  it('returns evenly spaced intraday bars ending at the current bar', () => {
    for (const [timeframe, minutes] of [
      ['1m', 1],
      ['5m', 5],
    ] as const) {
      const bars = demoBars('NVQL', timeframe, START, NOW)
      expect(bars).toHaveLength(INTRADAY_BARS)
      const starts = bars.map((bar) => Date.parse(bar.start))
      starts.slice(1).forEach((start, i) => expect(start - starts[i]).toBe(minutes * MINUTE))
      expect(starts[starts.length - 1]).toBeLessThanOrEqual(NOW)
      expect(NOW - starts[starts.length - 1]).toBeLessThan(minutes * MINUTE)
    }
  })

  it("ends at the scanner's price for scanner stocks", () => {
    for (const stock of STOCKS) {
      const bars = demoBars(stock.symbol, '1m', START, NOW)
      const last = Number(bars[bars.length - 1].close)
      expect(last).toBeCloseTo(Number(toRow(stock, START, NOW).last), 2)
    }
  })

  it('trades near the previous close before the news', () => {
    const bars = demoBars('NVQL', '1m', START, NOW)
    const beforeNews = bars.find((bar) => Date.parse(bar.start) === START - 30 * MINUTE)
    expect(Number(beforeNews?.close)).toBeCloseTo(2.4, 1)
  })

  it('keeps every high and low around the open and close', () => {
    for (const symbol of ['NVQL', 'KYTR', 'SPY', 'ABCD']) {
      for (const timeframe of TIMEFRAMES) {
        for (const bar of demoBars(symbol, timeframe, START, NOW)) {
          const [open, high, low, close] = [bar.open, bar.high, bar.low, bar.close].map(Number)
          expect(high).toBeGreaterThanOrEqual(Math.max(open, close))
          expect(low).toBeLessThanOrEqual(Math.min(open, close))
          expect(low).toBeGreaterThan(0)
          expect(bar.volume).toBeGreaterThan(0)
        }
      }
    }
  })

  it('has a year of weekday daily bars, with yesterday closing at the previous close', () => {
    const bars = demoBars('BRZL', '1d', START, NOW)
    expect(bars).toHaveLength(DAILY_BARS)
    for (const bar of bars) expect([0, 6]).not.toContain(new Date(bar.start).getUTCDay())
    expect(Number(bars[bars.length - 2].close)).toBeCloseTo(5.1, 2)
  })

  it('draws the same chart for the same moment', () => {
    expect(demoBars('ABCD', '5m', START, NOW)).toEqual(demoBars('ABCD', '5m', START, NOW))
  })

  it('falls back to 1m for an unknown timeframe', () => {
    expect(parseTimeframe('2m')).toBe('1m')
    expect(parseTimeframe(null)).toBe('1m')
    expect(parseTimeframe('1d')).toBe('1d')
  })
})
