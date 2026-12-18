// Demo mode's stand-in for window.fetch. Backend URLs get simulated answers, so the app runs
// with no server and no API keys; any other URL (page assets) goes to the real fetch.

import type { LiveConfig } from '../api/config'
import type { HealthResponse } from '../api/health'
import { alertsAfter } from './alerts'
import { demoBars, parseTimeframe } from './bars'
import { MARKET_CONTEXT, sessionAt } from './live'
import { DEMO_PRESETS, scannerSnapshot } from './market'
import { newsFeed } from './news'
import { DemoWatchlist } from './watchlist'

export type Fetch = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>

const WEEK_MS = 7 * 24 * 60 * 60 * 1000
const WATCHLIST_PATH = '/api/watchlist'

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

/** The `symbol` of a JSON request body, or "" when there's none. */
function symbolFromBody(body: BodyInit | null | undefined): string {
  if (typeof body !== 'string') return ''
  try {
    const parsed: unknown = JSON.parse(body)
    if (typeof parsed === 'object' && parsed !== null && 'symbol' in parsed) {
      return typeof parsed.symbol === 'string' ? parsed.symbol : ''
    }
  } catch {
    // not JSON: treated as no symbol
  }
  return ''
}

function watchlistAnswer(url: URL, init: RequestInit | undefined, watchlist: DemoWatchlist) {
  const method = (init?.method ?? 'GET').toUpperCase()
  if (method === 'POST') {
    const problem = watchlist.add(symbolFromBody(init?.body))
    if (problem) return json({ detail: problem }, 422)
  } else if (method === 'DELETE') {
    watchlist.remove(decodeURIComponent(url.pathname.slice(WATCHLIST_PATH.length + 1)))
  }
  return json({ symbols: watchlist.symbols })
}

function answer(
  url: URL,
  init: RequestInit | undefined,
  start: number,
  now: number,
  watchlist: DemoWatchlist,
): Response {
  const params = url.searchParams
  if (url.pathname === WATCHLIST_PATH || url.pathname.startsWith(`${WATCHLIST_PATH}/`)) {
    return watchlistAnswer(url, init, watchlist)
  }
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
      const config: LiveConfig = { watchlist: watchlist.symbols, market_context: MARKET_CONTEXT }
      return json(config)
    }
    case '/api/market/clock':
      return json({
        now: new Date(now).toISOString(),
        session: sessionAt(now),
        trade_date: new Date(now).toISOString().slice(0, 10),
      })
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
  watchlist: DemoWatchlist = new DemoWatchlist(),
): Fetch {
  return (input, init) => {
    const url = urlOf(input)
    if (!isBackend(url.pathname)) return realFetch(input, init)
    if (init?.signal?.aborted) {
      return Promise.reject(new DOMException('The request was aborted', 'AbortError'))
    }
    return Promise.resolve(answer(url, init, start, clock(), watchlist))
  }
}
