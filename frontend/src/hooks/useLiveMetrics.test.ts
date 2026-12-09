import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { makeMetrics } from '../test/factories'
import { MockWebSocket } from '../test/mockWebSocket'
import { RECONNECT_DELAYS_MS, useLiveMetrics } from './useLiveMetrics'

const URL = 'ws://test/ws/live'

beforeEach(() => {
  MockWebSocket.instances = []
  vi.stubGlobal('WebSocket', MockWebSocket)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('useLiveMetrics', () => {
  it('connects, loads the snapshot, and applies updates', () => {
    const { result } = renderHook(() => useLiveMetrics(URL))
    const socket = MockWebSocket.instances[0]
    expect(socket.url).toBe(URL)
    expect(result.current.status).toBe('connecting')

    act(() => {
      socket.open()
      socket.receive({ type: 'snapshot', data: [makeMetrics({ last: '350.00' })] })
    })
    expect(result.current.status).toBe('open')
    expect(result.current.rows.AAPL.metrics.last).toBe('350.00')

    act(() => socket.receive({ type: 'update', data: makeMetrics({ last: '350.50' }) }))
    expect(result.current.rows.AAPL.direction).toBe('up')
  })

  it('reconnects after the connection drops', () => {
    vi.useFakeTimers()
    const { result } = renderHook(() => useLiveMetrics(URL))

    act(() => MockWebSocket.instances[0].drop())
    expect(result.current.status).toBe('reconnecting')
    expect(MockWebSocket.instances).toHaveLength(1)

    act(() => {
      vi.advanceTimersByTime(RECONNECT_DELAYS_MS[0])
    })
    expect(MockWebSocket.instances).toHaveLength(2)
  })

  it('closes the socket when the page goes away and does not reconnect', () => {
    vi.useFakeTimers()
    const { unmount } = renderHook(() => useLiveMetrics(URL))
    const socket = MockWebSocket.instances[0]

    unmount()
    expect(socket.closed).toBe(true)

    act(() => {
      socket.drop()
      vi.advanceTimersByTime(60_000)
    })
    expect(MockWebSocket.instances).toHaveLength(1)
  })
})
