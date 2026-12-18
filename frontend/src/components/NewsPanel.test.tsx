import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { NewsFeed } from '../api/news'
import type { AlertsState } from '../hooks/useAlerts'
import { NewsPanel } from './NewsPanel'

const FEED: NewsFeed = {
  status: 'streaming',
  error: null,
  items: [
    {
      id: 2,
      headline: 'SPWH Announces Strategic Review',
      source: 'benzinga',
      url: 'https://example.com/2',
      created_at: new Date().toISOString(),
      symbols: ['SPWH', 'XYZ'],
    },
  ],
}

function serve(feed: unknown) {
  return vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValue({ ok: true, json: async () => feed } as Response)
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('NewsPanel', () => {
  it("shows the chart symbol's news with a link and a live status", async () => {
    const fetchSpy = serve(FEED)
    render(<NewsPanel symbol="SPWH" />)

    const link = await screen.findByRole('link', { name: 'SPWH Announces Strategic Review' })
    expect(link).toHaveAttribute('href', 'https://example.com/2')
    expect(link).toHaveAttribute('target', '_blank')
    expect(screen.getByText('Live')).toBeInTheDocument()
    expect(fetchSpy).toHaveBeenCalledWith('/api/news?limit=50&symbol=SPWH', expect.anything())
  })

  it('switches to the market tab', async () => {
    const fetchSpy = serve(FEED)
    render(<NewsPanel symbol="SPWH" />)
    await screen.findByText('Live')

    fireEvent.click(screen.getByRole('tab', { name: 'Market' }))

    expect(screen.getByRole('tab', { name: 'Market' })).toHaveAttribute('aria-selected', 'true')
    expect(fetchSpy).toHaveBeenCalledWith('/api/news?limit=50', expect.anything())
  })

  it('charts a symbol from its badge', async () => {
    serve(FEED)
    const onSelect = vi.fn()
    render(<NewsPanel symbol="SPWH" onSelect={onSelect} />)

    fireEvent.click(await screen.findByRole('button', { name: 'XYZ' }))

    expect(onSelect).toHaveBeenCalledWith('XYZ')
  })

  it('says when a symbol has no recent news', async () => {
    serve({ ...FEED, items: [] })
    render(<NewsPanel symbol="SPWH" />)

    expect(await screen.findByText('No news for SPWH in the last 3 days.')).toBeInTheDocument()
  })

  it('shows the polling fallback and treats a bad response as offline', async () => {
    serve({ ...FEED, status: 'polling' })
    const { unmount } = render(<NewsPanel symbol="SPWH" />)
    expect(await screen.findByText('Polling every 30 s')).toBeInTheDocument()
    unmount()

    vi.restoreAllMocks()
    serve({ status: 'ok' })
    render(<NewsPanel symbol="SPWH" />)
    expect(await screen.findByText('News offline.')).toBeInTheDocument()
  })

  it('shows alerts in their own tab, with the enable button and a chartable symbol', async () => {
    serve(FEED)
    const enable = vi.fn(async () => {})
    const onSelect = vi.fn()
    const alerts: AlertsState = {
      alerts: [
        {
          id: 7,
          kind: 'five_pillars',
          symbol: 'PPCB',
          title: 'PPCB news (+31.00%)',
          body: 'PPCB Announces FDA Clearance',
          created_at: new Date().toISOString(),
        },
      ],
      unseen: 1,
      permission: 'default',
      enable,
      markSeen: vi.fn(),
      test: vi.fn(),
      kinds: { five_pillars: true, early_mover: true, momentum: false },
      toggle: vi.fn(),
    }
    render(<NewsPanel symbol="SPWH" onSelect={onSelect} alerts={alerts} />)

    fireEvent.click(await screen.findByRole('tab', { name: 'Alerts (1)' }))
    fireEvent.click(screen.getByRole('button', { name: /Enable alerts/ }))
    fireEvent.click(screen.getByRole('button', { name: 'PPCB' }))

    expect(alerts.markSeen).toHaveBeenCalled()
    expect(enable).toHaveBeenCalled()
    expect(onSelect).toHaveBeenCalledWith('PPCB')
    expect(screen.getByText('PPCB news (+31.00%)')).toBeInTheDocument()
  })
})
