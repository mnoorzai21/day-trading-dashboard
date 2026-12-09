import { describe, expect, it } from 'vitest'
import { makeMetrics } from '../test/factories'
import { fromSnapshot, pickRows, withUpdate } from './rows'

describe('live rows', () => {
  it('builds rows from a snapshot with no flash', () => {
    const rows = fromSnapshot([makeMetrics({ symbol: 'AAPL' }), makeMetrics({ symbol: 'TSLA' })])
    expect(Object.keys(rows)).toEqual(['AAPL', 'TSLA'])
    expect(rows.AAPL).toMatchObject({ direction: null, tick: 0 })
  })

  it('marks price moves up or down and counts ticks', () => {
    let rows = fromSnapshot([makeMetrics({ last: '350.00' })])
    rows = withUpdate(rows, makeMetrics({ last: '350.10' }))
    expect(rows.AAPL).toMatchObject({ direction: 'up', tick: 1 })
    rows = withUpdate(rows, makeMetrics({ last: '349.90' }))
    expect(rows.AAPL).toMatchObject({ direction: 'down', tick: 2 })
  })

  it('does not flash again when the price is unchanged', () => {
    let rows = fromSnapshot([makeMetrics({ last: '350.00' })])
    rows = withUpdate(rows, makeMetrics({ last: '350.10' }))
    rows = withUpdate(rows, makeMetrics({ last: '350.10', volume: 99 }))
    expect(rows.AAPL).toMatchObject({ direction: 'up', tick: 1 })
    expect(rows.AAPL.metrics.volume).toBe(99)
  })

  it('never changes the previous rows object', () => {
    const before = fromSnapshot([makeMetrics({ last: '350.00' })])
    const after = withUpdate(before, makeMetrics({ last: '351.00' }))
    expect(after).not.toBe(before)
    expect(before.AAPL.metrics.last).toBe('350.00')
  })

  it('picks only the requested symbols, in order', () => {
    const rows = fromSnapshot([
      makeMetrics({ symbol: 'AAPL' }),
      makeMetrics({ symbol: 'SPY' }),
      makeMetrics({ symbol: 'TSLA' }),
    ])
    expect(Object.keys(pickRows(rows, ['TSLA', 'AAPL', 'MISSING']))).toEqual(['TSLA', 'AAPL'])
  })
})
