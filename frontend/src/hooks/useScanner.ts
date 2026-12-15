import { useEffect, useState } from 'react'
import { fetchScanner, type ScannerSnapshot } from '../api/scanner'

/** The backend sweeps every 30 s; asking every 5 s shows a new sweep soon after it lands. */
export const SCANNER_POLL_MS = 5000

export function useScanner(): { snapshot: ScannerSnapshot | null; offline: boolean } {
  const [snapshot, setSnapshot] = useState<ScannerSnapshot | null>(null)
  const [offline, setOffline] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined

    async function poll() {
      try {
        setSnapshot(await fetchScanner(controller.signal))
        setOffline(false)
      } catch {
        if (controller.signal.aborted) return // unmounted: stop quietly
        setOffline(true)
      }
      timer = setTimeout(() => void poll(), SCANNER_POLL_MS)
    }

    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [])

  return { snapshot, offline }
}
