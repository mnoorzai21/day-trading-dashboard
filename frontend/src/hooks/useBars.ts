// Loads stored bars for the chart. Refetches when the symbol or timeframe changes,
// and cancels the old request so a slow response can never overwrite a newer one.

import { useEffect, useState } from 'react'
import { fetchBars, type Bar, type Timeframe } from '../api/bars'

export type BarsState =
  { status: 'loading' } | { status: 'ready'; bars: Bar[] } | { status: 'error'; message: string }

interface Result {
  key: string
  state: BarsState
}

export function useBars(symbol: string, timeframe: Timeframe): BarsState {
  const key = `${symbol}:${timeframe}`
  const [result, setResult] = useState<Result | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchBars(symbol, timeframe, controller.signal)
      .then((bars) => setResult({ key, state: { status: 'ready', bars } }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        const message = error instanceof Error ? error.message : String(error)
        setResult({ key, state: { status: 'error', message } })
      })
    return () => controller.abort()
  }, [key, symbol, timeframe])

  // A result for an older symbol or timeframe counts as still loading.
  return result?.key === key ? result.state : { status: 'loading' }
}
