import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tapeUrl, type Trade } from '../api/tape'
import { MockWebSocket } from '../test/mockWebSocket'
import { TAPE_LIMIT, useTape } from './useTape'

function trade(size: number, symbol = 'SPY'): Trade {
  return { symbol, time: '2026-12-11T18:20:23Z', price: '709.32', size, side: 'sell' }
}

const urlFor = (symbol: string) => `ws://test/ws/tape/${symbol}`

beforeEach(() => {
  MockWebSocket.instances = []
  vi.stubGlobal('WebSocket', MockWebSocket)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('tapeUrl', () => {
  it('builds the tape socket URL', () => {
    expect(tapeUrl('SPY', { protocol: 'http:', host: 'localhost:5173' })).toBe(
      'ws://localhost:5173/ws/tape/SPY',
    )
  })
})

describe('useTape', () => {
  it('shows the snapshot newest first, then adds new trades on top', () => {
    const { result } = renderHook(() => useTape('SPY', urlFor('SPY')))
    const socket = MockWebSocket.instances[0]

    act(() => {
      socket.open()
      socket.receive({ type: 'snapshot', data: [trade(1), trade(2)] }) // oldest first
      socket.receive({ type: 'trade', data: trade(3) })
    })

    expect(result.current.trades.map((t) => t.size)).toEqual([3, 2, 1])
    expect(result.current.status).toBe('open')
  })

  it(`keeps at most ${TAPE_LIMIT} trades`, () => {
    const { result } = renderHook(() => useTape('SPY', urlFor('SPY')))
    const socket = MockWebSocket.instances[0]

    act(() => {
      socket.open()
      for (let size = 1; size <= TAPE_LIMIT + 5; size++) {
        socket.receive({ type: 'trade', data: trade(size) })
      }
    })

    expect(result.current.trades).toHaveLength(TAPE_LIMIT)
    expect(result.current.trades[0].size).toBe(TAPE_LIMIT + 5)
  })

  it('replaces the list with a new snapshot, so a reconnect never duplicates trades', () => {
    const { result } = renderHook(() => useTape('SPY', urlFor('SPY')))
    const socket = MockWebSocket.instances[0]

    act(() => {
      socket.open()
      socket.receive({ type: 'snapshot', data: [trade(1), trade(2)] })
      socket.receive({ type: 'snapshot', data: [trade(1), trade(2), trade(3)] })
    })

    expect(result.current.trades.map((t) => t.size)).toEqual([3, 2, 1])
  })

  it('starts empty for a new symbol', () => {
    const { result, rerender } = renderHook(({ symbol }) => useTape(symbol, urlFor(symbol)), {
      initialProps: { symbol: 'SPY' },
    })
    act(() => {
      MockWebSocket.instances[0].open()
      MockWebSocket.instances[0].receive({ type: 'trade', data: trade(1) })
    })

    rerender({ symbol: 'TSLA' })

    expect(result.current).toEqual({ trades: [], status: 'connecting' })
    expect(MockWebSocket.instances[1].url).toBe(urlFor('TSLA'))
  })
})
