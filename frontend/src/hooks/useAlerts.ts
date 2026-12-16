import { useEffect, useRef, useState } from 'react'
import { fetchAlerts, type Alert } from '../api/alerts'
import {
  notificationPermission,
  playChime,
  requestNotifications,
  showNotification,
  unlockSound,
  type Permission,
} from '../lib/notify'

export const ALERTS_POLL_MS = 5000
const KEEP = 20 // alerts shown in the list

export interface AlertsState {
  alerts: Alert[] // newest first
  unseen: number // arrived since the Alerts tab was last opened
  permission: Permission
  enable: () => Promise<void> // call from a click: unlocks sound, asks for notifications
  markSeen: () => void
  test: () => void // a fake alert, to check sound and notifications work
}

/** Polls for new alerts; each one chimes and shows a desktop notification. */
export function useAlerts(onOpen?: (symbol: string) => void): AlertsState {
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [unseen, setUnseen] = useState(0)
  const [permission, setPermission] = useState<Permission>(notificationPermission)
  // The latest callback, without restarting the polling when it changes
  const onOpenRef = useRef(onOpen)
  useEffect(() => {
    onOpenRef.current = onOpen
  })

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    let after: number | null = null // null until the first answer: then start from "now"

    function announce(fresh: Alert[]) {
      playChime()
      for (const alert of fresh) {
        showNotification(alert.title, alert.body, () => onOpenRef.current?.(alert.symbol))
      }
    }

    async function poll() {
      try {
        const body = await fetchAlerts(after ?? 0, controller.signal)
        if (after === null) {
          after = body.latest_id // don't replay alerts from before this page opened
        } else if (body.alerts.length > 0) {
          after = body.alerts[body.alerts.length - 1].id
          announce(body.alerts)
          const newestFirst = [...body.alerts].reverse()
          setAlerts((previous) => [...newestFirst, ...previous].slice(0, KEEP))
          setUnseen((count) => count + body.alerts.length)
        }
      } catch {
        if (controller.signal.aborted) return
        // backend offline: try again on the next poll
      }
      timer = setTimeout(() => void poll(), ALERTS_POLL_MS)
    }

    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [])

  async function enable() {
    unlockSound()
    setPermission(await requestNotifications())
  }

  function test() {
    playChime()
    showNotification('Test alert', 'Sound and desktop notifications are working.', () => {})
  }

  return { alerts, unseen, permission, enable, markSeen: () => setUnseen(0), test }
}
