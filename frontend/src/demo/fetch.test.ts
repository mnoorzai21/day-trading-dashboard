import { afterEach, describe, expect, it, vi } from 'vitest'
import { fetchAlerts } from '../api/alerts'
import { fetchBars } from '../api/bars'
import { fetchLiveConfig } from '../api/config'
import { fetchHealth } from '../api/health'
import { fetchNews } from '../api/news'
import { fetchPresets, fetchScanner } from '../api/scanner'
import { createDemoFetch, type Fetch } from './fetch'

const START = Date.parse('2026-12-17T14:00:00Z')

function demoFetch(realFetch: Fetch = vi.fn<Fetch>(), minutesIn = 1) {
  return createDemoFetch(START, realFetch, () => START + minutesIn * 60_000)
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('demo fetch', () => {
  it('answers the scanner with data the real type guards accept', async () => {
    vi.stubGlobal('fetch', demoFetch())
    const presets = await fetchPresets()
    expect(presets.map((preset) => preset.id)).toContain('five-pillars')
    const snapshot = await fetchScanner('five-pillars')
    expect(snapshot.rows.length).toBeGreaterThan(0)
  })

  it('answers health and the watchlist config', async () => {
    vi.stubGlobal('fetch', demoFetch())
    const health = await fetchHealth()
    expect(health.version).toBe('demo')
    expect(health.schwab.logged_in).toBe(true)
    const config = await fetchLiveConfig()
    expect(config.watchlist.length).toBeGreaterThan(0)
    expect(config.market_context.length).toBeGreaterThan(0)
  })

  it('answers news for one symbol and for the market', async () => {
    vi.stubGlobal('fetch', demoFetch())
    const symbol = await fetchNews('NVQL')
    expect(symbol.items.length).toBeGreaterThan(0)
    const market = await fetchNews(null)
    expect(market.items.length).toBeGreaterThan(symbol.items.length)
  })

  it('answers alerts that arrived since the last id', async () => {
    vi.stubGlobal('fetch', demoFetch(undefined, 10))
    const all = await fetchAlerts(0)
    expect(all.alerts.length).toBeGreaterThan(0)
    expect((await fetchAlerts(all.latest_id)).alerts).toEqual([])
  })

  it('answers chart bars for any symbol', async () => {
    vi.stubGlobal('fetch', demoFetch())
    expect((await fetchBars('NVQL', '1m')).length).toBeGreaterThan(0)
    expect((await fetchBars('SPY', '1d')).length).toBeGreaterThan(0)
  })

  it('returns 404 for backend URLs it does not simulate yet', async () => {
    const response = await demoFetch()('/api/not-simulated')
    expect(response.status).toBe(404)
  })

  it('passes other URLs to the real fetch', async () => {
    const realFetch = vi.fn<Fetch>().mockResolvedValue(new Response('ok'))
    await demoFetch(realFetch)('/favicon.svg')
    expect(realFetch).toHaveBeenCalledWith('/favicon.svg', undefined)
  })

  it('rejects a request that was already aborted', async () => {
    const controller = new AbortController()
    controller.abort()
    await expect(demoFetch()('/health', { signal: controller.signal })).rejects.toThrow()
  })
})
