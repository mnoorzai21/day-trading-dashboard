import { useEffect, useState } from 'react'
import { liveUrl, type LiveMessage } from '../api/live'
import { fromSnapshot, withUpdate, type LiveRows } from '../live/rows'

export type LiveStatus = 'connecting' | 'open' | 'reconnecting'

// Wait longer after each failed attempt (milliseconds), up to the last value
export const RECONNECT_DELAYS_MS = [1_000, 2_000, 5_000, 10_000]

/** Live metrics from /ws/live, reconnecting automatically if the connection drops. */
export function useLiveMetrics(url: string = liveUrl()): { rows: LiveRows; status: LiveStatus } {
  const [rows, setRows] = useState<LiveRows>({})
  const [status, setStatus] = useState<LiveStatus>('connecting')

  useEffect(() => {
    let socket: WebSocket | null = null
    let attempt = 0
    let retryTimer: ReturnType<typeof setTimeout> | undefined
    let stopped = false

    const connect = () => {
      socket = new WebSocket(url)

      socket.onopen = () => {
        attempt = 0
        setStatus('open')
      }

      socket.onmessage = (event: MessageEvent<string>) => {
        const message = JSON.parse(event.data) as LiveMessage
        if (message.type === 'snapshot') {
          setRows(fromSnapshot(message.data))
        } else {
          setRows((current) => withUpdate(current, message.data))
        }
      }

      socket.onclose = () => {
        if (stopped) return
        setStatus('reconnecting')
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

  return { rows, status }
}
