import { useEffect, useState } from 'react'
import {
  fetchPresets,
  fetchScanner,
  type ScannerPreset,
  type ScannerSnapshot,
} from '../api/scanner'

/** The backend sweeps every 30 s; asking every 5 s shows a new sweep soon after it lands. */
export const SCANNER_POLL_MS = 5000

/** Polls one preset's matches. Switching presets restarts polling for the new one. */
export function useScanner(preset: string): {
  snapshot: ScannerSnapshot | null
  offline: boolean
} {
  // Tagged with its preset, so a switch never shows the previous preset's rows
  const [result, setResult] = useState<{ preset: string; snapshot: ScannerSnapshot } | null>(null)
  const [offline, setOffline] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined

    async function poll() {
      try {
        const snapshot = await fetchScanner(preset, controller.signal)
        setResult({ preset, snapshot })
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

  return { snapshot: result?.preset === preset ? result.snapshot : null, offline }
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
