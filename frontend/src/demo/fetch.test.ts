import { afterEach, describe, expect, it, vi } from 'vitest'
import { fetchLiveConfig } from '../api/config'
import { fetchHealth } from '../api/health'
import { fetchPresets, fetchScanner } from '../api/scanner'
import { createDemoFetch, type Fetch } from './fetch'

const START = Date.parse('2026-12-17T14:00:00Z')

function demoFetch(realFetch: Fetch = vi.fn<Fetch>()) {
  return createDemoFetch(START, realFetch, () => START + 60_000)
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
