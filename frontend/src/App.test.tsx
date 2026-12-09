import { render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { MockWebSocket } from './test/mockWebSocket'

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
})
