import { useEffect, useState } from 'react'
import { fetchMarketClock } from '../api/market'
import type { Session } from '../api/live'

export const CLOCK_POLL_MS = 30_000

export interface MarketClockState {
  session: Session | null // the session right now; null until the backend answers
  now: number // when it was last checked (ms); 0 until then
}

/**
 * The current market session, checked every 30 seconds. `now` also ticks, so quotes that
 * stopped arriving are noticed even when nothing else on the page changes.
 */
export function useMarketClock(): MarketClockState {
  const [state, setState] = useState<MarketClockState>({ session: null, now: 0 })

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined

    async function poll() {
      let session: Session | null = null
      try {
        session = (await fetchMarketClock(controller.signal)).session
      } catch {
        if (controller.signal.aborted) return
        // backend offline: keep the last known session, try again on the next poll
      }
      setState((previous) => ({ session: session ?? previous.session, now: Date.now() }))
      timer = setTimeout(() => void poll(), CLOCK_POLL_MS)
    }

    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [])

  return state
}
