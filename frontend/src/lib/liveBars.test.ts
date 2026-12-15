import { describe, expect, it } from 'vitest'
import type { Bar } from '../api/bars'
import { applyTick } from './liveBars'

const BAR: Bar = {
  symbol: 'SPY',
  timeframe: '1m',
  start: '2026-12-15T15:00:00Z', // 10:00 ET
  open: '700.00',
  high: '700.50',
  low: '699.80',
  close: '700.20',
  volume: 1_000,
}

describe('applyTick', () => {
  it('extends the current minute: new high, close and volume', () => {
    const [bar] = applyTick([BAR], { time: '2026-12-15T15:00:42Z', price: '700.75', volume: 300 })

    expect(bar).toMatchObject({
      start: BAR.start,
      open: '700.00', // unchanged
      high: '700.75', // new high
      low: '699.80', // unchanged
      close: '700.75',
      volume: 1_300,
    })
  })

  it('extends the low too', () => {
    const [bar] = applyTick([BAR], { time: '2026-12-15T15:00:59Z', price: '699.50', volume: 0 })

    expect(bar.low).toBe('699.50')
    expect(bar.close).toBe('699.50')
  })

  it('starts a new bar when a new minute begins', () => {
    const bars = applyTick([BAR], { time: '2026-12-15T15:01:03Z', price: '700.30', volume: 200 })

    expect(bars).toHaveLength(2)
    expect(bars[1]).toEqual({
      symbol: 'SPY',
      timeframe: '1m',
      start: '2026-12-15T15:01:00.000Z',
      open: '700.30',
      high: '700.30',
      low: '700.30',
      close: '700.30',
      volume: 200,
    })
  })

  it('ignores a late quote for an earlier minute', () => {
    const bars = [BAR]

    expect(applyTick(bars, { time: '2026-12-15T14:59:58Z', price: '650.00', volume: 5 })).toBe(bars)
  })

  it('never changes the bars it was given, and reuses the earlier ones', () => {
    const first = { ...BAR, start: '2026-12-15T14:59:00Z' }
    const bars = [first, BAR]

    const next = applyTick(bars, { time: '2026-12-15T15:00:30Z', price: '701.00', volume: 10 })

    expect(bars[1].close).toBe('700.20') // the original is untouched
    expect(next[0]).toBe(first) // the same object, not a copy
    expect(next[1]).not.toBe(BAR)
  })

  it('does nothing without bars', () => {
    expect(applyTick([], { time: '2026-12-15T15:00:00Z', price: '700.00', volume: 1 })).toEqual([])
  })
})
