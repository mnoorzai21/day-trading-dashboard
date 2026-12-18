import { useEffect, useRef, useState } from 'react'
import { fetchAlerts, type Alert, type AlertKind } from '../api/alerts'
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
const KINDS_KEY = 'alerts:kinds'

export type AlertKinds = Record<AlertKind, boolean>
// Momentum spikes starts off: no-news moves are noisier and can reverse as fast as they started
const DEFAULT_KINDS: AlertKinds = { five_pillars: true, early_mover: true, momentum: false }

function loadKinds(): AlertKinds {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(KINDS_KEY) ?? 'null')
    // Saved choices win; a kind added since (like momentum) gets its default
    return typeof saved === 'object' && saved !== null
      ? { ...DEFAULT_KINDS, ...saved }
      : DEFAULT_KINDS
  } catch {
    return DEFAULT_KINDS
  }
}

function saveKinds(kinds: AlertKinds) {
  try {
    localStorage.setItem(KINDS_KEY, JSON.stringify(kinds))
  } catch {
    // storage blocked: the choice lasts for this visit only
  }
}

export interface AlertsState {
  alerts: Alert[] // newest first (every kind is listed)
  unseen: number // arrived since the Alerts tab was last opened
  permission: Permission
  kinds: AlertKinds // which kinds chime and pop up
  toggle: (kind: AlertKind) => void
  enable: () => Promise<void> // call from a click: unlocks sound, asks for notifications
  markSeen: () => void
  test: () => void // a fake alert, to check sound and notifications work
}

/**
 * Polls for new alerts; checked kinds chime and show a desktop notification.
 * Alerts from before the page opened, and quiet ones (already passing when the backend
 * started), are listed without a sound, so nothing is missed and nothing is replayed loudly.
 */
export function useAlerts(onOpen?: (symbol: string) => void): AlertsState {
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [unseen, setUnseen] = useState(0)
  const [permission, setPermission] = useState<Permission>(notificationPermission)
  const [kinds, setKinds] = useState<AlertKinds>(loadKinds)
  // The latest callback and choices, without restarting the polling when they change
  const onOpenRef = useRef(onOpen)
  const kindsRef = useRef(kinds)
  useEffect(() => {
    onOpenRef.current = onOpen
    kindsRef.current = kinds
  })

  // Browsers unlock sound only after the user interacts with the page. The "Enable alerts"
  // click does it once, but a reload forgets it, so unlock again on the first click or key.
  useEffect(() => {
    const unlock = () => unlockSound()
    window.addEventListener('pointerdown', unlock, { once: true })
    window.addEventListener('keydown', unlock, { once: true })
    return () => {
      window.removeEventListener('pointerdown', unlock)
      window.removeEventListener('keydown', unlock)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    let after: number | null = null // null until the first answer

    function list(fresh: Alert[]) {
      const newestFirst = [...fresh].reverse()
      setAlerts((previous) => [...newestFirst, ...previous].slice(0, KEEP))
    }

    function announce(fresh: Alert[]) {
      const wanted = fresh.filter((alert) => !alert.quiet && kindsRef.current[alert.kind])
      if (wanted.length === 0) return
      playChime()
      for (const alert of wanted) {
        showNotification(alert.title, alert.body, () => onOpenRef.current?.(alert.symbol))
      }
    }

    async function poll() {
      try {
        const body = await fetchAlerts(after ?? 0, controller.signal)
        if (after === null) {
          // First answer: list what happened before this page opened, without a sound
          after = body.latest_id
          list(body.alerts)
        } else if (body.alerts.length > 0) {
          after = body.alerts[body.alerts.length - 1].id
          announce(body.alerts)
          list(body.alerts)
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

  function toggle(kind: AlertKind) {
    setKinds((current) => {
      const next = { ...current, [kind]: !current[kind] }
      saveKinds(next)
      return next
    })
  }

  function test() {
    unlockSound() // this click unlocks sound too, even after a reload
    playChime()
    showNotification('Test alert', 'Sound and desktop notifications are working.', () => {})
  }

  return {
    alerts,
    unseen,
    permission,
    kinds,
    toggle,
    enable,
    markSeen: () => setUnseen(0),
    test,
  }
}
