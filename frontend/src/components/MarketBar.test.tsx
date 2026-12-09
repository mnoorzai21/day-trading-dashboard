import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { fromSnapshot } from '../live/rows'
import { makeMetrics } from '../test/factories'
import { MarketBar } from './MarketBar'

const rows = fromSnapshot([
  makeMetrics({ symbol: 'SPY', last: '722.82', change_pct: '-0.21' }),
  makeMetrics({ symbol: '$VIX', last: '21.78', change_pct: '-0.23' }),
])

describe('MarketBar', () => {
  it('shows each symbol with price and % change, without the $ prefix', () => {
    render(<MarketBar symbols={['SPY', '$VIX']} rows={rows} />)
    const bar = screen.getByRole('region', { name: 'Market context' })
    expect(within(bar).getByText('SPY')).toBeInTheDocument()
    expect(within(bar).getByText('VIX')).toBeInTheDocument()
    expect(within(bar).getByText('722.82')).toBeInTheDocument()
  })

  it('colors normal symbols by direction and inverts VIX', () => {
    render(<MarketBar symbols={['SPY', '$VIX']} rows={rows} />)
    expect(screen.getByText('-0.21%')).toHaveClass('down') // SPY down = red
    expect(screen.getByText('-0.23%')).toHaveClass('up') // VIX down = green
  })

  it('shows a dash for symbols without data yet', () => {
    render(<MarketBar symbols={['IWM']} rows={rows} />)
    expect(screen.getAllByText('–')).toHaveLength(2)
  })

  it('renders nothing when there are no market context symbols', () => {
    const { container } = render(<MarketBar symbols={[]} rows={rows} />)
    expect(container).toBeEmptyDOMElement()
  })
})
