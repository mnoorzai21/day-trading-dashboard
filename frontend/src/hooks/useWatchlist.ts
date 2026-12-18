import { useState } from 'react'
import { addToWatchlist, removeFromWatchlist, WatchlistError } from '../api/watchlist'

export interface WatchlistControls {
  symbols: string[] | null // null until the config loads
  busy: boolean
  error: string | null
  add: (symbol: string) => Promise<boolean> // true when it worked
  remove: (symbol: string) => Promise<boolean>
}

/**
 * The watchlist's symbols: the live config's list at first, then whatever the backend returns
 * after each add or remove (it always answers with the whole list, in order).
 */
export function useWatchlist(initial: string[] | undefined): WatchlistControls {
  const [edited, setEdited] = useState<string[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function change(action: () => Promise<string[]>): Promise<boolean> {
    setBusy(true)
    setError(null)
    try {
      setEdited(await action())
      return true
    } catch (err) {
      setError(err instanceof WatchlistError ? err.message : 'Could not reach the backend')
      return false
    } finally {
      setBusy(false)
    }
  }

  return {
    symbols: edited ?? initial ?? null,
    busy,
    error,
    add: (symbol) => change(() => addToWatchlist(symbol)),
    remove: (symbol) => change(() => removeFromWatchlist(symbol)),
  }
}
