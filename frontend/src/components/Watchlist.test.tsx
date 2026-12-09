import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { fromSnapshot } from '../live/rows'
import { makeMetrics } from '../test/factories'
import { Watchlist } from './Watchlist'

describe('Watchlist', () => {
  it('explains that it is connecting before any data arrives', () => {
    render(<Watchlist rows={{}} status="connecting" />)
    expect(screen.getByText('Connecting to live data…')).toBeInTheDocument()
  })

  it('shows one row per symbol, sorted by symbol', () => {
    const rows = fromSnapshot([makeMetrics({ symbol: 'TSLA' }), makeMetrics({ symbol: 'AAPL' })])
    render(<Watchlist rows={rows} status="open" />)

    const bodyRows = screen.getAllByRole('row').slice(1) // skip the header row
    expect(bodyRows.map((row) => within(row).getByRole('rowheader').textContent)).toEqual([
      'AAPL',
      'TSLA',
    ])
  })

  it('formats values and colors changes', () => {
    const rows = fromSnapshot([
      makeMetrics({ symbol: 'QQQ', last: '652.47', change_pct: '0.42', rvol: '0.61' }),
    ])
    render(<Watchlist rows={rows} status="open" />)

    const row = screen.getByRole('row', { name: /QQQ/ })
    expect(within(row).getByText('652.47')).toBeInTheDocument()
    expect(within(row).getByText('+0.42%')).toHaveClass('up')
    expect(within(row).getByText('0.61x')).toBeInTheDocument()
    expect(within(row).getByText('Regular')).toBeInTheDocument()
  })
})
