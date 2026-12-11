import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { bookUrl, type OrderBook } from '../api/book'
import { MockWebSocket } from '../test/mockWebSocket'
import { useBook } from './useBook'

const TSLA: OrderBook = {
  symbol: 'TSLA',
  book: 'NASDAQ',
  time: '2026-12-11T15:00:00Z',
  bids: [{ price: '343.41', size: 40, venues: ['ARCX'] }],
  asks: [{ price: '343.97', size: 40, venues: ['MEMX'] }],
}

const urlFor = (symbol: string) => `ws://test/ws/book/${symbol}`

beforeEach(() => {
  MockWebSocket.instances = []
  vi.stubGlobal('WebSocket', MockWebSocket)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('bookUrl', () => {
  it('uses wss on https and encodes the symbol', () => {
    expect(bookUrl('$VIX', { protocol: 'https:', host: 'example.com' })).toBe(
      'wss://example.com/ws/book/%24VIX',
    )
    expect(bookUrl('TSLA', { protocol: 'http:', host: 'localhost:5173' })).toBe(
      'ws://localhost:5173/ws/book/TSLA',
    )
  })
})

describe('useBook', () => {
  it('connects to the symbol and returns each book', () => {
    const { result } = renderHook(() => useBook('TSLA', urlFor('TSLA')))
    const socket = MockWebSocket.instances[0]
    expect(socket.url).toBe(urlFor('TSLA'))
    expect(result.current).toEqual({ book: null, status: 'connecting' })

    act(() => {
      socket.open()
      socket.receive({ type: 'book', data: TSLA })
    })

    expect(result.current).toEqual({ book: TSLA, status: 'open' })
  })

  it('closes the old socket and never shows the old book after a symbol change', () => {
    const { result, rerender } = renderHook(({ symbol }) => useBook(symbol, urlFor(symbol)), {
      initialProps: { symbol: 'TSLA' },
    })
    act(() => {
      MockWebSocket.instances[0].open()
      MockWebSocket.instances[0].receive({ type: 'book', data: TSLA })
    })

    rerender({ symbol: 'AAPL' })

    expect(MockWebSocket.instances[0].closed).toBe(true)
    expect(MockWebSocket.instances[1].url).toBe(urlFor('AAPL'))
    expect(result.current).toEqual({ book: null, status: 'connecting' })
  })

  it('keeps the last book while reconnecting, then reconnects after a delay', () => {
    vi.useFakeTimers()
    const { result } = renderHook(() => useBook('TSLA', urlFor('TSLA')))
    act(() => {
      MockWebSocket.instances[0].open()
      MockWebSocket.instances[0].receive({ type: 'book', data: TSLA })
      MockWebSocket.instances[0].drop()
    })

    expect(result.current).toEqual({ book: TSLA, status: 'reconnecting' })

    act(() => {
      vi.advanceTimersByTime(1_000)
    })
    expect(MockWebSocket.instances).toHaveLength(2)
  })
})
