// Level 2 books for one symbol from /ws/book/{symbol}, reconnecting automatically.
// When the symbol changes, the old socket closes and the old book is never shown for the new one.

import { useEffect, useState } from 'react'
import { bookUrl, type BookMessage, type OrderBook } from '../api/book'
import { RECONNECT_DELAYS_MS, type LiveStatus } from './useLiveMetrics'

interface BookState {
  url: string
  book: OrderBook | null
  status: LiveStatus
}

export function useBook(
  symbol: string,
  url: string = bookUrl(symbol),
): { book: OrderBook | null; status: LiveStatus } {
  const [state, setState] = useState<BookState | null>(null)

  useEffect(() => {
    let socket: WebSocket | null = null
    let attempt = 0
    let retryTimer: ReturnType<typeof setTimeout> | undefined
    let stopped = false

    // Keep the last book across a reconnect of the same URL, but never carry it to another URL.
    const withStatus = (status: LiveStatus) => (current: BookState | null) => ({
      url,
      book: current?.url === url ? current.book : null,
      status,
    })

    const connect = () => {
      socket = new WebSocket(url)

      socket.onopen = () => {
        attempt = 0
        setState(withStatus('open'))
      }

      socket.onmessage = (event: MessageEvent<string>) => {
        const message = JSON.parse(event.data) as BookMessage
        if (message.type === 'book') {
          setState({ url, book: message.data, status: 'open' })
        }
      }

      socket.onclose = () => {
        if (stopped) return
        setState(withStatus('reconnecting'))
        const delay = RECONNECT_DELAYS_MS[Math.min(attempt, RECONNECT_DELAYS_MS.length - 1)]
        attempt += 1
        retryTimer = setTimeout(connect, delay)
      }
    }

    connect()

    return () => {
      stopped = true
      clearTimeout(retryTimer)
      socket?.close()
    }
  }, [url])

  // A result for an older symbol counts as still connecting.
  if (state?.url !== url) return { book: null, status: 'connecting' }
  return { book: state.book, status: state.status }
}
