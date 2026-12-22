import { useCallback, useEffect, useState } from 'react'
import { fetchSchwabLogin, startSchwabLogin, type LoginStatus } from '../api/schwabLogin'

/** While the browser login is open, ask how it's going this often. */
export const LOGIN_POLL_MS = 2000

export interface SchwabLoginControl {
  status: LoginStatus | null // null until the first click
  renew: () => void
}

/** The "Renew" button's state: start a login, then follow it until done or failed. */
export function useSchwabLogin(): SchwabLoginControl {
  const [status, setStatus] = useState<LoginStatus | null>(null)
  const waiting = status?.state === 'waiting'

  useEffect(() => {
    if (!waiting) return
    let cancelled = false
    const timer = setInterval(() => {
      fetchSchwabLogin()
        .then((next) => {
          if (!cancelled) setStatus(next)
        })
        .catch(() => {
          // backend busy or restarting: ask again on the next tick
        })
    }, LOGIN_POLL_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [waiting])

  const renew = useCallback(() => {
    startSchwabLogin()
      .then(setStatus)
      .catch((error: unknown) =>
        setStatus({
          state: 'error',
          error: error instanceof Error ? error.message : 'Could not start the login',
        }),
      )
  }, [])

  return { status, renew }
}
