import { act, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Trade } from '../api/tape'
import { largeThreshold, median, MIN_LARGE } from '../lib/tape'
import { MockWebSocket } from '../test/mockWebSocket'
import { TimeAndSales } from './TimeAndSales'

function trade(size: number, side: Trade['side'] = 'buy', second = 0): Trade {
  return {
    symbol: 'SPY',
    time: `2026-12-11T18:20:${String(second).padStart(2, '0')}Z`,
    price: '709.3',
    size,
    side,
  }
}

beforeEach(() => {
  MockWebSocket.instances = []
  vi.stubGlobal('WebSocket', MockWebSocket)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('median', () => {
  it('handles odd, even and empty lists', () => {
    expect(median([5, 1, 3])).toBe(3)
    expect(median([4, 1, 3, 2])).toBe(2.5)
    expect(median([])).toBe(0)
  })
})

describe('largeThreshold', () => {
  it('is 5× the median print, but never below the floor', () => {
    expect(largeThreshold([trade(800), trade(900), trade(1_000)])).toBe(4_500)
    expect(largeThreshold([trade(10), trade(20)])).toBe(MIN_LARGE)
  })
})

describe('TimeAndSales', () => {
  it('waits for the first trades', () => {
    render(<TimeAndSales symbol="SPY" />)

    expect(screen.getByText('Waiting for SPY trades…')).toBeInTheDocument()
    expect(MockWebSocket.instances[0].url).toMatch(/\/ws\/tape\/SPY$/)
  })

  it('shows newest first, colored by side, with large prints highlighted', () => {
    render(<TimeAndSales symbol="SPY" />)
    act(() => {
      MockWebSocket.instances[0].open()
      MockWebSocket.instances[0].receive({
        type: 'snapshot',
        data: [
          trade(200, 'buy', 1),
          trade(300, 'sell', 2),
          trade(250, 'mid', 3),
          trade(5_000, 'buy', 4),
        ],
      })
    })

    const rows = within(screen.getByRole('table', { name: 'Time and sales' })).getAllByRole('row')
    expect(rows[1]).toHaveTextContent('709.305,000') // newest first, price padded
    expect(rows[1]).toHaveClass('tape-buy', 'tape-large')
    expect(rows[2]).toHaveClass('tape-mid')
    expect(rows[2]).not.toHaveClass('tape-large')
    expect(rows[3]).toHaveClass('tape-sell')
    expect(screen.getByText('Approximate · 1s prints')).toBeInTheDocument()
  })
})
