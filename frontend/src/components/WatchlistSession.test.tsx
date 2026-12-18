import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { SymbolMetrics } from '../api/live'
import type { LiveRows } from '../live/rows'
import { Watchlist } from './Watchlist'

const NOW = Date.parse('2026-12-18T15:00:00Z') // 10:00 AM ET

function rows(symbol: string, updatedAt: string, session: SymbolMetrics['session']): LiveRows {
  const metrics = {
    symbol,
    trade_date: '2026-12-18',
    session,
    last: '4.00',
    bid: null,
    ask: null,
    volume: 810_000,
    session_volume: 810_000,
    rvol: '0.06',
    previous_close: '2.78',
    change: '1.22',
    change_pct: '43.86',
    spread: null,
    spread_pct: null,
    vwap: null,
    vwap_distance_pct: null,
    high: null,
    low: null,
    pre_market_high: null,
    pre_market_low: null,
    updated_at: updatedAt,
  } satisfies SymbolMetrics
  return { [symbol]: { metrics } } as unknown as LiveRows
}

describe('watchlist session column', () => {
  it("shows the session right now, not the last quote's", () => {
    render(
      <Watchlist
        rows={rows('AAPL', '2026-12-18T14:59:30Z', 'pre_market')}
        status="open"
        market={{ session: 'regular', now: NOW }}
      />,
    )
    expect(screen.getByText('Regular')).toBeInTheDocument()
  })

  it('says when quotes stopped, instead of an old session', () => {
    render(
      <Watchlist
        rows={rows('CNEY', '2026-12-18T11:20:00Z', 'pre_market')} // 3h 40m ago
        status="open"
        market={{ session: 'regular', now: NOW }}
      />,
    )
    expect(screen.getByText('No quotes 3h 40m')).toBeInTheDocument()
    expect(screen.queryByText('Pre-market')).toBeNull()
  })

  it("falls back to the last quote's session until the clock answers", () => {
    render(<Watchlist rows={rows('AAPL', '2026-12-18T14:59:30Z', 'regular')} status="open" />)
    expect(screen.getByText('Regular')).toBeInTheDocument()
  })
})
