import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Alert } from '../api/alerts'
import type { SymbolMetrics } from '../api/live'
import type { AlertsState } from '../hooks/useAlerts'
import type { LiveRows } from '../live/rows'
import { NewsPanel } from './NewsPanel'
import { Watchlist } from './Watchlist'

const NOW = Date.parse('2026-12-18T14:38:00Z') // 9:38 AM ET

function bdrx(halted: boolean): LiveRows {
  const metrics = {
    symbol: 'BDRX',
    trade_date: '2026-12-18',
    session: 'regular',
    last: '2.39',
    bid: null,
    ask: null,
    volume: 780_900,
    session_volume: 780_900,
    rvol: null,
    previous_close: '0.98',
    change: '1.41',
    change_pct: '143.46',
    spread: null,
    spread_pct: null,
    vwap: null,
    vwap_distance_pct: null,
    high: null,
    low: null,
    pre_market_high: null,
    pre_market_low: null,
    updated_at: '2026-12-18T14:36:57Z', // only a minute ago: not stale yet
    halted,
  } satisfies SymbolMetrics
  return { BDRX: { metrics } } as unknown as LiveRows
}

describe('halted stocks in the watchlist', () => {
  it('says Halted at once, before quotes are 5 minutes old', () => {
    render(<Watchlist rows={bdrx(true)} status="open" market={{ session: 'regular', now: NOW }} />)
    expect(screen.getByText('⏸ Halted')).toBeInTheDocument()
  })

  it('shows the session when trading', () => {
    render(<Watchlist rows={bdrx(false)} status="open" market={{ session: 'regular', now: NOW }} />)
    expect(screen.queryByText('⏸ Halted')).toBeNull()
  })
})

describe('alert tags', () => {
  it('tags each alert with its own kind', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise(() => {})),
    ) // news never loads: not needed here
    const alert = (id: number, kind: Alert['kind']): Alert => ({
      id,
      kind,
      symbol: 'BDRX',
      title: 'title',
      body: 'body',
      created_at: '2026-12-18T14:32:00Z',
    })
    const alerts: AlertsState = {
      alerts: [alert(3, 'momentum'), alert(2, 'early_mover'), alert(1, 'five_pillars')],
      unseen: 0,
      permission: 'granted',
      kinds: { five_pillars: true, early_mover: true, momentum: false },
      toggle: vi.fn(),
      enable: vi.fn(),
      markSeen: vi.fn(),
      test: vi.fn(),
    }

    render(<NewsPanel symbol="BDRX" alerts={alerts} />)
    fireEvent.click(screen.getByRole('tab', { name: 'Alerts' }))

    expect(await screen.findByText('🚀 Momentum')).toBeInTheDocument()
    expect(screen.getByText('🟢 Early mover')).toBeInTheDocument()
    expect(screen.getByText('⭐ 5 Pillars')).toBeInTheDocument()
    vi.unstubAllGlobals()
  })
})
