import { useEffect, useState } from 'react'
import {
  fetchPresets,
  fetchScanner,
  type ScannerPreset,
  type ScannerSnapshot,
} from '../api/scanner'
import { newSymbols, trackSeen, type Seen } from '../lib/newRows'

/** The backend sweeps every 30 s; asking every 5 s shows a new sweep soon after it lands. */
export const SCANNER_POLL_MS = 5000

const NO_SYMBOLS: ReadonlySet<string> = new Set()

interface Result {
  preset: string // tagged, so a switch never shows the previous preset's rows
  snapshot: ScannerSnapshot
  seen: Map<string, Seen>
  fresh: Set<string> // rows that just entered the list
}

/** Polls one preset's matches. Switching presets restarts polling for the new one. */
export function useScanner(preset: string): {
  snapshot: ScannerSnapshot | null
  offline: boolean
  fresh: ReadonlySet<string>
} {
  const [result, setResult] = useState<Result | null>(null)
  const [offline, setOffline] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined

    async function poll() {
      try {
        const snapshot = await fetchScanner(preset, controller.signal)
        const now = Date.now()
        setResult((previous) => {
          // A new preset starts its own record: its first rows don't light up
          const seen = trackSeen(
            previous?.preset === preset ? previous.seen : null,
            snapshot.rows.map((row) => row.symbol),
            now,
          )
          return { preset, snapshot, seen, fresh: newSymbols(seen, now) }
        })
        setOffline(false)
      } catch {
        if (controller.signal.aborted) return // unmounted or switched: stop quietly
        setOffline(true)
      }
      timer = setTimeout(() => void poll(), SCANNER_POLL_MS)
    }

    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [preset])

  const current = result?.preset === preset ? result : null
  return { snapshot: current?.snapshot ?? null, offline, fresh: current?.fresh ?? NO_SYMBOLS }
}

/** The preset list, loaded once. Empty until it arrives (or if it can't be loaded). */
export function useScannerPresets(): ScannerPreset[] {
  const [presets, setPresets] = useState<ScannerPreset[]>([])

  useEffect(() => {
    const controller = new AbortController()
    void fetchPresets(controller.signal)
      .then(setPresets)
      .catch(() => {
        // no list: the scanner still works with the default preset
      })
    return () => controller.abort()
  }, [])

  return presets
}
