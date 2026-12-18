// GET /api/market/clock: the current market session in New York (see backend/app/api/market.py).

import type { Session } from './live'

export interface MarketClock {
  now: string // ISO time in UTC
  session: Session
  trade_date: string // e.g. "2026-12-18"
}

const SESSIONS: readonly string[] = ['overnight', 'pre_market', 'regular', 'after_hours', 'closed']

function isClock(value: unknown): value is MarketClock {
  if (typeof value !== 'object' || value === null) return false
  const session = (value as Partial<MarketClock>).session
  return typeof session === 'string' && SESSIONS.includes(session)
}

export async function fetchMarketClock(signal?: AbortSignal): Promise<MarketClock> {
  const response = await fetch('/api/market/clock', { signal })
  if (!response.ok) {
    throw new Error(`Market clock request failed: ${response.status}`)
  }
  const body: unknown = await response.json()
  if (!isClock(body)) {
    throw new Error('Market clock response has an unexpected shape')
  }
  return body
}
