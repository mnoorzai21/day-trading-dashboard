// A WebSocket that reconnects with backoff and folds each message into a value.
// The value is tagged with its URL, so after switching URLs the old URL's value is never shown.
// `initial` and `reduce` must be stable (defined at module level), or the socket would reconnect
// on every render.

import { useEffect, useState } from 'react'
import { RECONNECT_DELAYS_MS, type LiveStatus } from './useLiveMetrics'

interface Tagged<S> {
  url: string
  value: S
  status: LiveStatus
}

export function useSocketState<S, M>(
  url: string,
  initial: S,
  reduce: (current: S, message: M) => S,
): { value: S; status: LiveStatus } {
  const [state, setState] = useState<Tagged<S> | null>(null)

  useEffect(() => {
    let socket: WebSocket | null = null
    let attempt = 0
    let retryTimer: ReturnType<typeof setTimeout> | undefined
    let stopped = false

    // The current value for THIS url (a value from another url never carries over).
    const valueOf = (current: Tagged<S> | null) => (current?.url === url ? current.value : initial)

    const connect = () => {
      socket = new WebSocket(url)

      socket.onopen = () => {
        attempt = 0
        setState((current) => ({ url, value: valueOf(current), status: 'open' }))
      }

      socket.onmessage = (event: MessageEvent<string>) => {
        const message = JSON.parse(event.data) as M
        setState((current) => ({ url, value: reduce(valueOf(current), message), status: 'open' }))
      }

      socket.onclose = () => {
        if (stopped) return
        // Keep the last value while reconnecting to the same url.
        setState((current) => ({ url, value: valueOf(current), status: 'reconnecting' }))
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
  }, [url, initial, reduce])

  if (state?.url !== url) return { value: initial, status: 'connecting' }
  return { value: state.value, status: state.status }
}
