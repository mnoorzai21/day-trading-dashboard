import { act, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { MockWebSocket } from './test/mockWebSocket'
import { makeMetrics } from './test/factories'

/** The /ws/live socket. Found by URL, because other panels (Level 2) open sockets too. */
function liveSocket(): MockWebSocket {
  const socket = MockWebSocket.instances.find((s) => s.url.endsWith('/ws/live'))
  if (!socket) throw new Error('no /ws/live socket was opened')
  return socket
}

const healthy = {
  status: 'ok',
  version: '0.1.0',
  database: 'ok',
  schwab: { logged_in: true, expires_at: '2026-12-15T19:01:59Z' },
}

beforeEach(() => {
  MockWebSocket.instances = []
  vi.stubGlobal('WebSocket', MockWebSocket)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('App', () => {
  it('renders the layout and the live API status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => healthy }),
    )

    render(<App />)

    expect(screen.getByRole('heading', { name: 'Day Trading Dashboard' })).toBeInTheDocument()
    for (const name of ['Watchlist', 'Chart', 'Scanner', 'News']) {
      expect(screen.getByRole('region', { name })).toBeInTheDocument()
    }
    expect(await screen.findByText('API online')).toBeInTheDocument()
  })

  it('shows API offline when the backend is unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    render(<App />)

    expect(await screen.findByText('API offline')).toBeInTheDocument()
  })

  it('shows the market bar and keeps the table to watchlist symbols', async () => {
    const responses: Record<string, unknown> = {
      '/health': healthy,
      '/api/live/config': { watchlist: ['AAPL'], market_context: ['SPY', '$VIX'] },
    }
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => ({ ok: true, status: 200, json: async () => responses[url] })),
    )

    render(<App />)
    const socket = liveSocket()
    act(() => {
      socket.open()
      socket.receive({
        type: 'snapshot',
        data: [
          makeMetrics({ symbol: 'AAPL' }),
          makeMetrics({ symbol: 'SPY' }),
          makeMetrics({ symbol: '$VIX' }),
        ],
      })
    })

    const bar = await screen.findByRole('region', { name: 'Market context' })
    expect(within(bar).getByText('VIX')).toBeInTheDocument()

    const table = screen.getByRole('table')
    expect(within(table).getByText('AAPL')).toBeInTheDocument()
    expect(within(table).queryByText('SPY')).not.toBeInTheDocument()
  })
})
