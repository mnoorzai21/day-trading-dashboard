import { renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Bar } from '../api/bars'
import { useBars } from './useBars'

const BAR: Bar = {
  symbol: 'SPY',
  timeframe: '1m',
  start: '2026-12-09T14:30:00Z',
  open: '720.10',
  high: '720.55',
  low: '720.00',
  close: '720.3427',
  volume: 1479,
}

function mockFetch(...responses: Response[]) {
  const fetchMock = vi.fn()
  for (const response of responses) fetchMock.mockResolvedValueOnce(response)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('useBars', () => {
  it('starts loading, then returns the bars', async () => {
    const fetchMock = mockFetch(json([BAR]))

    const { result } = renderHook(() => useBars('SPY', '1m'))

    expect(result.current).toEqual({ status: 'loading' })
    await waitFor(() => expect(result.current).toEqual({ status: 'ready', bars: [BAR] }))
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/bars?symbol=SPY&timeframe=1m&fill=true',
      expect.anything(),
    )
  })

  it('reports an HTTP error', async () => {
    mockFetch(json({ detail: 'boom' }, 500))

    const { result } = renderHook(() => useBars('SPY', '1m'))

    await waitFor(() =>
      expect(result.current).toEqual({
        status: 'error',
        message: 'Bars request failed with HTTP 500',
      }),
    )
  })

  it('shows loading again and refetches when the symbol changes', async () => {
    const tsla = { ...BAR, symbol: 'TSLA' }
    const fetchMock = mockFetch(json([BAR]), json([tsla]))

    const { result, rerender } = renderHook(({ symbol }) => useBars(symbol, '1m'), {
      initialProps: { symbol: 'SPY' },
    })
    await waitFor(() => expect(result.current.status).toBe('ready'))

    rerender({ symbol: 'TSLA' })

    expect(result.current).toEqual({ status: 'loading' })
    await waitFor(() => expect(result.current).toEqual({ status: 'ready', bars: [tsla] }))
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})
