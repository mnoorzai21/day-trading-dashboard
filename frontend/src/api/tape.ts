// Time & Sales from /ws/tape/{symbol} (see backend/app/api/live.py and app/market/tape.py).
// Trades are inferred from Level 1 quotes, so each print sums about one second of trading.

export type TradeSide = 'buy' | 'sell' | 'mid'

export interface Trade {
  symbol: string
  time: string // ISO time in UTC
  price: string // exact, e.g. "709.2801"
  size: number // shares
  side: TradeSide
}

export type TapeMessage = { type: 'snapshot'; data: Trade[] } | { type: 'trade'; data: Trade }

/** WebSocket URL for one symbol's tape, on the same host as the page (Vite forwards /ws). */
export function tapeUrl(
  symbol: string,
  location: Pick<Location, 'protocol' | 'host'> = window.location,
): string {
  const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${location.host}/ws/tape/${encodeURIComponent(symbol)}`
}
