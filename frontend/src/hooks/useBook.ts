// Level 2 books for one symbol from /ws/book/{symbol}, reconnecting automatically.
// When the symbol changes, the old socket closes and the old book is never shown for the new one.

import { bookUrl, type BookMessage, type OrderBook } from '../api/book'
import type { LiveStatus } from './useLiveMetrics'
import { useSocketState } from './useSocketState'

// Each message is a whole book, so the newest simply replaces the last.
function reduceBook(current: OrderBook | null, message: BookMessage): OrderBook | null {
  return message.type === 'book' ? message.data : current
}

export function useBook(
  symbol: string,
  url: string = bookUrl(symbol),
): { book: OrderBook | null; status: LiveStatus } {
  const { value, status } = useSocketState(url, null, reduceBook)
  return { book: value, status }
}
