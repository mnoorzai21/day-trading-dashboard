import { act, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { OrderBook } from '../api/book'
import { MockWebSocket } from '../test/mockWebSocket'
import { displayPrice, spread, venueLabel } from '../lib/book'
import { Level2 } from './Level2'

const BOOK: OrderBook = {
  symbol: 'AAPL',
  book: 'NASDAQ',
  time: '2026-12-10T20:50:04Z',
  bids: [
    { price: '341.89', size: 401, venues: ['NSDQ', 'ARCX', 'IEXG'] },
    { price: '341.86', size: 40, venues: ['EDGA'] },
  ],
  asks: [
    { price: '341.92', size: 40, venues: ['NSDQ'] },
    { price: '341.93', size: 1200, venues: ['EDGX'] },
  ],
}

beforeEach(() => {
  MockWebSocket.instances = []
  vi.stubGlobal('WebSocket', MockWebSocket)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('spread', () => {
  it('keeps the prices’ precision without float noise', () => {
    expect(spread('341.89', '341.92')).toBe('0.03')
    expect(spread('1.2345', '1.24')).toBe('0.0055')
    expect(spread('705.4', '705.46')).toBe('0.06')
  })
})

describe('venueLabel', () => {
  it('shows the first venue and how many more', () => {
    expect(venueLabel(['NSDQ'])).toBe('NSDQ')
    expect(venueLabel(['NSDQ', 'ARCX', 'IEXG'])).toBe('NSDQ +2')
    expect(venueLabel([])).toBe('')
  })
})

describe('displayPrice', () => {
  it('pads to two decimals without float math', () => {
    expect(displayPrice('709.4')).toBe('709.40')
    expect(displayPrice('700')).toBe('700.00')
    expect(displayPrice('709.85')).toBe('709.85')
    expect(displayPrice('1.2345')).toBe('1.2345')
  })
})

describe('Level2', () => {
  it('waits for the first book of the symbol', () => {
    render(<Level2 symbol="AAPL" />)

    expect(screen.getByText('Waiting for AAPL book…')).toBeInTheDocument()
    expect(MockWebSocket.instances[0].url).toMatch(/\/ws\/book\/AAPL$/)
  })

  it('shows both sides with the inside market highlighted and the spread', () => {
    render(<Level2 symbol="AAPL" />)
    act(() => {
      MockWebSocket.instances[0].open()
      MockWebSocket.instances[0].receive({ type: 'book', data: BOOK })
    })

    const bids = within(screen.getByRole('table', { name: 'Bids' })).getAllByRole('row')
    const asks = within(screen.getByRole('table', { name: 'Asks' })).getAllByRole('row')
    expect(bids[1]).toHaveTextContent('NSDQ +2341.89401')
    expect(bids[1]).toHaveClass('level2-inside')
    expect(asks[2]).toHaveTextContent('EDGX341.931,200')
    expect(screen.getByText('Spread 0.03')).toBeInTheDocument()
    expect(screen.getByText('NSDQ +2')).toHaveAttribute('title', 'NSDQ, ARCX, IEXG')
  })

  it('always draws 10 rows per side, so the panel never changes size', () => {
    const { container } = render(<Level2 symbol="AAPL" />)
    act(() => {
      MockWebSocket.instances[0].open()
      MockWebSocket.instances[0].receive({ type: 'book', data: BOOK }) // only 2 levels per side
    })

    expect(container.querySelectorAll('.level2-bids tbody tr')).toHaveLength(10)
    expect(container.querySelectorAll('.level2-asks tbody tr')).toHaveLength(10)
    expect(container.querySelectorAll('.level2-empty')).toHaveLength(16) // 8 placeholders per side
  })
})
