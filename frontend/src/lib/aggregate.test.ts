import { describe, expect, it } from 'vitest'
import type { Bar } from '../api/bars'
import { aggregate } from './aggregate'

function bar(minute: number, open: string, high: string, low: string, close: string): Bar {
  const start = new Date(Date.UTC(2026, 11, 14, 14, minute)).toISOString()
  return { symbol: 'SPY', timeframe: '1m', start, open, high, low, close, volume: 100 }
}

describe('aggregate', () => {
  it('combines five 1-minute bars into one 5-minute bar', () => {
    const bars = [
      bar(30, '10.00', '10.20', '9.95', '10.10'),
      bar(31, '10.10', '10.40', '10.05', '10.30'),
      bar(32, '10.30', '10.35', '9.90', '10.00'),
      bar(33, '10.00', '10.10', '9.98', '10.05'),
      bar(34, '10.05', '10.25', '10.00', '10.20'),
    ]

    const [five] = aggregate(bars, 5, '5m')

    expect(five).toMatchObject({
      timeframe: '5m',
      start: '2026-12-14T14:30:00.000Z',
      open: '10.00', // first bar's open
      high: '10.40', // highest high
      low: '9.90', // lowest low
      close: '10.20', // last bar's close
      volume: 500, // sum
    })
  })

  it('starts a new bar at each 5-minute boundary', () => {
    const bars = [
      bar(33, '1', '1', '1', '1'),
      bar(34, '2', '2', '2', '2'),
      bar(35, '3', '3', '3', '3'),
    ]

    const result = aggregate(bars, 5, '5m')

    expect(result.map((b) => b.start)).toEqual([
      '2026-12-14T14:30:00.000Z', // 14:33 and 14:34 belong to the 14:30 bar
      '2026-12-14T14:35:00.000Z', // 14:35 starts a new one
    ])
  })

  it('handles gaps (minutes with no trades) without inventing bars', () => {
    const bars = [bar(30, '1', '1', '1', '1'), bar(47, '2', '2', '2', '2')]

    expect(aggregate(bars, 5, '5m')).toHaveLength(2)
  })

  it('compares prices as numbers, not as text', () => {
    // As text, "9.99" > "10.50" (because "9" > "1"); as numbers it's the other way round.
    const bars = [
      bar(30, '9.99', '9.99', '9.99', '9.99'),
      bar(31, '10.50', '10.50', '10.50', '10.50'),
    ]

    const [five] = aggregate(bars, 5, '5m')

    expect(five.high).toBe('10.50')
    expect(five.low).toBe('9.99')
  })
})
