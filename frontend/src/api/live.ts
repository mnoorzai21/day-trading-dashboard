// Shapes of the backend's live data (see backend/app/market/metrics.py and api/live.py).
// Decimal values arrive as strings, e.g. "352.55", so no precision is lost on the way.

export type Session = 'overnight' | 'pre_market' | 'regular' | 'after_hours' | 'closed'

export interface SymbolMetrics {
  symbol: string
  trade_date: string
  session: Session
  last: string | null
  bid: string | null
  ask: string | null
  volume: number
  session_volume: number
  rvol: string | null
  previous_close: string | null
  change: string | null
  change_pct: string | null
  spread: string | null
  spread_pct: string | null
  vwap: string | null
  vwap_distance_pct: string | null
  high: string | null
  low: string | null
  pre_market_high: string | null
  pre_market_low: string | null
  updated_at: string
  levels_from?: string | null // e.g. "2026-12-15" when VWAP/HOD/LOD are a previous day's
  halted?: boolean // trading halted (the broker's security status)
}

export type LiveMessage =
  { type: 'snapshot'; data: SymbolMetrics[] } | { type: 'update'; data: SymbolMetrics }

/** WebSocket URL on the same host as the page (Vite forwards /ws to the backend). */
export function liveUrl(location: Pick<Location, 'protocol' | 'host'> = window.location): string {
  const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${location.host}/ws/live`
}
