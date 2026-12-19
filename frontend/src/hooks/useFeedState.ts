import { useEffect, useState } from 'react'
import { fetchFeedState, type FeedState } from '../api/liveStatus'

export const FEED_POLL_MS = 10_000

/** The backend's stream from the broker, checked every 10 seconds; null until known. */
export function useFeedState(): FeedState | null {
  const [state, setState] = useState<FeedState | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined

    async function poll() {
      try {
        setState(await fetchFeedState(controller.signal))
      } catch {
        if (controller.signal.aborted) return
        setState(null) // backend offline: the API badge already says so
      }
      timer = setTimeout(() => void poll(), FEED_POLL_MS)
    }

    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [])

  return state
}
