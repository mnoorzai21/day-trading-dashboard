import { useEffect, useState } from 'react'
import { fetchHealth, type HealthResponse } from '../api/health'

export const HEALTH_POLL_MS = 15_000

export type HealthState =
  { kind: 'loading' } | { kind: 'ok'; data: HealthResponse } | { kind: 'error'; message: string }

/** Checks the backend's health now and every `pollMs` milliseconds. */
export function useHealth(pollMs: number = HEALTH_POLL_MS): HealthState {
  const [state, setState] = useState<HealthState>({ kind: 'loading' })

  useEffect(() => {
    const controller = new AbortController()

    async function check() {
      try {
        const data = await fetchHealth(controller.signal)
        setState({ kind: 'ok', data })
      } catch (error) {
        if (controller.signal.aborted) return // component went away; ignore
        const message = error instanceof Error ? error.message : 'Unknown error'
        setState({ kind: 'error', message })
      }
    }

    void check()
    const timer = setInterval(() => void check(), pollMs)

    return () => {
      controller.abort()
      clearInterval(timer)
    }
  }, [pollMs])

  return state
}
