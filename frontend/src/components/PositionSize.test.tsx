import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import type { SymbolMetrics } from '../api/live'
import { PositionSize } from './PositionSize'

function metrics(overrides: Partial<SymbolMetrics> = {}): SymbolMetrics {
  return {
    symbol: 'BDRX',
    trade_date: '2026-12-21',
    session: 'regular',
    last: '2.39',
    bid: '2.38',
    ask: '2.40',
    volume: 1_000_000,
    session_volume: 1_000_000,
    rvol: '10',
    previous_close: '1.00',
    change: '1.39',
    change_pct: '139',
    spread: '0.02',
    spread_pct: '0.84',
    vwap: '2.10',
    vwap_distance_pct: '13.8',
    high: '2.60',
    low: '1.95',
    pre_market_high: '2.20',
    pre_market_low: '1.50',
    updated_at: '2026-12-21T15:00:00Z',
    ...overrides,
  }
}

describe('PositionSize', () => {
  beforeEach(() => localStorage.clear())

  it('takes the entry from the live price and sizes once a stop is typed', () => {
    render(<PositionSize symbol="BDRX" metrics={metrics()} />)

    expect(screen.getByLabelText('Entry')).toHaveProperty('value', '2.39')
    expect(screen.getByText('Enter your stop to size the trade')).toBeTruthy()

    fireEvent.change(screen.getByLabelText('Stop'), { target: { value: '2.19' } })

    expect(screen.getByText('250 sh')).toBeTruthy()
    expect(screen.getByText('2R 2.79')).toBeTruthy()
  })

  it('starts a new trade when the chart switches symbol', () => {
    const { rerender } = render(<PositionSize symbol="BDRX" metrics={metrics()} />)
    fireEvent.change(screen.getByLabelText('Stop'), { target: { value: '2.19' } })

    rerender(<PositionSize symbol="SER" metrics={metrics({ symbol: 'SER', last: '7.10' })} />)

    expect(screen.getByLabelText('Entry')).toHaveProperty('value', '7.10')
    expect(screen.getByLabelText('Stop')).toHaveProperty('value', '')
  })

  it('remembers the risk between visits', () => {
    const { unmount } = render(<PositionSize symbol="BDRX" metrics={metrics()} />)
    fireEvent.change(screen.getByLabelText('Risk $'), { target: { value: '100' } })
    unmount()

    render(<PositionSize symbol="BDRX" metrics={metrics()} />)

    expect(screen.getByLabelText('Risk $')).toHaveProperty('value', '100')
  })

  it('sets the stop at a level with one click', () => {
    render(<PositionSize symbol="BDRX" metrics={metrics()} />)

    fireEvent.click(screen.getByRole('button', { name: 'LOD' }))

    expect(screen.getByLabelText('Stop')).toHaveProperty('value', '1.95')
    expect(screen.getByText('113 sh')).toBeTruthy() // $50 / (2.39 - 1.95)
  })

  it('disables a level that is missing or not below the entry', () => {
    render(<PositionSize symbol="BDRX" metrics={metrics({ vwap: '2.50', pre_market_low: null })} />)

    expect(screen.getByRole('button', { name: 'LOD' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'VWAP' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'PM Low' })).toBeDisabled()
  })

  it('rounds sub-penny prices to cents', () => {
    render(<PositionSize symbol="TSLA" metrics={metrics({ last: '393.5414', low: '392.9121' })} />)

    expect(screen.getByLabelText('Entry')).toHaveProperty('value', '393.54')
    fireEvent.click(screen.getByRole('button', { name: 'LOD' }))
    expect(screen.getByLabelText('Stop')).toHaveProperty('value', '392.91')
  })
})
