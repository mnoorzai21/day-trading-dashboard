// Level 2 books from /ws/book/{symbol} (see backend/app/api/live.py).
// Prices arrive as strings, e.g. "343.41", so no precision is lost on the way.

export interface BookLevel {
  price: string
  size: number // shares
  venues: string[] // exchange or market-maker codes, e.g. ["NSDQ", "ARCX"]
}

export interface OrderBook {
  symbol: string
  book: 'NASDAQ' | 'NYSE'
  time: string // ISO time in UTC
  bids: BookLevel[] // best (highest) first
  asks: BookLevel[] // best (lowest) first
}

export interface BookMessage {
  type: 'book'
  data: OrderBook
}

/** WebSocket URL for one symbol's book, on the same host as the page (Vite forwards /ws). */
export function bookUrl(
  symbol: string,
  location: Pick<Location, 'protocol' | 'host'> = window.location,
): string {
  const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${location.host}/ws/book/${encodeURIComponent(symbol)}`
}
