import { renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Bar } from '../api/bars'
import type { SymbolMetrics } from '../api/live'
import { makeMetrics } from '../test/factories'
import { useLiveBars } from './useLiveBars'

const STORED: Bar[] = [
  {
    symbol: 'SPY',
    timeframe: '1m',
    start: '2026-12-15T15:00:00Z',
    open: '700.00',
    high: '700.50',
    low: '699.80',
    close: '700.20',
    volume: 1_000,
  },
]

function quote(last: string | null, volume: number, second: number, symbol = 'SPY'): SymbolMetrics {
  const time = `2026-12-15T15:00:${String(second).padStart(2, '0')}Z`
  return makeMetrics({ symbol, last, volume, updated_at: time })
}

function setup(latest?: SymbolMetrics) {
  return renderHook(({ stored, latest }) => useLiveBars(stored, latest), {
    initialProps: { stored: STORED, latest },
  })
}

describe('useLiveBars', () => {
  it('starts with the stored bars', () => {
    const { result } = setup()

    expect(result.current).toBe(STORED)
  })

  it('applies each new quote, counting only the volume traded since the last one', () => {
    const { result, rerender } = setup(quote('700.20', 50_000, 10)) // baseline

    rerender({ stored: STORED, latest: quote('700.80', 50_400, 20) })

    expect(result.current[0]).toMatchObject({ high: '700.80', close: '700.80', volume: 1_400 })
  })

  it('ignores quotes for another symbol and quotes without a price', () => {
    const { result, rerender } = setup(quote('700.20', 50_000, 10))

    rerender({ stored: STORED, latest: quote('351.00', 90_000, 20, 'TSLA') })
    rerender({ stored: STORED, latest: quote(null, 50_100, 30) })

    expect(result.current[0].close).toBe('700.20')
  })

  it('starts over when new bars are stored', () => {
    const { result, rerender } = setup(quote('700.20', 50_000, 10))
    rerender({ stored: STORED, latest: quote('701.00', 50_500, 20) })

    const fresh: Bar[] = [{ ...STORED[0], close: '699.00' }]
    rerender({ stored: fresh, latest: quote('701.00', 50_500, 20) })

    expect(result.current).toBe(fresh)
  })
})
