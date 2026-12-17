// Demo mode's stand-in for window.fetch. Backend URLs get simulated answers, so the app runs
// with no server and no API keys; any other URL (page assets) goes to the real fetch.

import type { LiveConfig } from '../api/config'
import type { HealthResponse } from '../api/health'
import { alertsAfter } from './alerts'
import { demoBars, parseTimeframe } from './bars'
import { DEMO_PRESETS, DEMO_WATCHLIST, scannerSnapshot } from './market'
import { newsFeed } from './news'

export type Fetch = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>

const MARKET_CONTEXT = ['SPY', 'QQQ', 'IWM']
const WEEK_MS = 7 * 24 * 60 * 60 * 1000

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function urlOf(input: RequestInfo | URL): URL {
  const href = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
  return new URL(href, 'http://demo.invalid') // a base, so relative URLs like /health parse
}

function isBackend(path: string): boolean {
  return path === '/health' || path.startsWith('/api/')
}

function answer(url: URL, start: number, now: number): Response {
  const params = url.searchParams
  switch (url.pathname) {
    case '/health': {
      const health: HealthResponse = {
        status: 'ok',
        version: 'demo',
        database: 'ok',
        schwab: { logged_in: true, expires_at: new Date(now + WEEK_MS).toISOString() },
      }
      return json(health)
    }
    case '/api/live/config': {
      const config: LiveConfig = { watchlist: DEMO_WATCHLIST, market_context: MARKET_CONTEXT }
      return json(config)
    }
    case '/api/scanner/presets':
      return json(DEMO_PRESETS)
    case '/api/scanner':
      return json(scannerSnapshot(params.get('preset') ?? '', start, now))
    case '/api/news':
      return json(newsFeed(params.get('symbol'), Number(params.get('limit') ?? '50'), start, now))
    case '/api/alerts':
      return json(alertsAfter(Number(params.get('after') ?? '0'), start, now))
    case '/api/bars':
      return json(
        demoBars(
          params.get('symbol') ?? 'SPY',
          parseTimeframe(params.get('timeframe')),
          start,
          now,
        ),
      )
    default:
      return json({ detail: `Not simulated in demo mode yet: ${url.pathname}` }, 404)
  }
}

export function createDemoFetch(
  start: number,
  realFetch: Fetch,
  clock: () => number = Date.now,
): Fetch {
  return (input, init) => {
    const url = urlOf(input)
    if (!isBackend(url.pathname)) return realFetch(input, init)
    if (init?.signal?.aborted) {
      return Promise.reject(new DOMException('The request was aborted', 'AbortError'))
    }
    return Promise.resolve(answer(url, start, clock()))
  }
}
