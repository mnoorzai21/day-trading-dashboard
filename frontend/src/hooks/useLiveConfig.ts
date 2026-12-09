import { useEffect, useState } from 'react'
import { fetchLiveConfig, type LiveConfig } from '../api/config'

/** Loads the watchlist / market-context split once the backend is reachable. */
export function useLiveConfig(ready: boolean): LiveConfig | null {
  const [config, setConfig] = useState<LiveConfig | null>(null)

  useEffect(() => {
    if (!ready || config !== null) return
    const controller = new AbortController()
    fetchLiveConfig(controller.signal)
      .then(setConfig)
      .catch(() => {
        // Keep null: the app shows every symbol until the config loads
      })
    return () => controller.abort()
  }, [ready, config])

  return config
}
