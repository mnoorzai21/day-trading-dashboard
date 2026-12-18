import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Alert, AlertsResponse } from '../api/alerts'
import { playChime, showNotification } from '../lib/notify'
import { ALERTS_POLL_MS, useAlerts } from './useAlerts'

vi.mock('../lib/notify', () => ({
  notificationPermission: () => 'granted',
  playChime: vi.fn(),
  requestNotifications: vi.fn(),
  showNotification: vi.fn(),
  unlockSound: vi.fn(),
}))

function alert(id: number, quiet = false): Alert {
  return {
    id,
    kind: 'five_pillars',
    symbol: 'SER',
    title: '⭐ SER 5 Pillars +21.02%',
    body: 'news 55m ago',
    created_at: '2026-12-18T14:58:00Z',
    quiet,
  }
}

/** The backend answers these in order, then "nothing new" forever. */
function answers(...bodies: AlertsResponse[]) {
  const fetchMock = vi.fn()
  for (const body of bodies) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(body)))
  }
  const latest = bodies.at(-1)?.latest_id ?? 0
  fetchMock.mockImplementation(() =>
    Promise.resolve(new Response(JSON.stringify({ latest_id: latest, alerts: [] }))),
  )
  vi.stubGlobal('fetch', fetchMock)
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
  vi.clearAllMocks()
})

describe('alerts at startup', () => {
  it('lists the alerts from before the page opened, without a sound', async () => {
    answers({ latest_id: 2, alerts: [alert(1, true), alert(2)] })
    const { result } = renderHook(() => useAlerts())

    await waitFor(() => expect(result.current.alerts).toHaveLength(2))
    expect(result.current.alerts.map((a) => a.id)).toEqual([2, 1]) // newest first
    expect(playChime).not.toHaveBeenCalled()
    expect(showNotification).not.toHaveBeenCalled()
  })

  it('lists a quiet alert silently, but chimes for a normal one', async () => {
    vi.useFakeTimers()
    answers(
      { latest_id: 0, alerts: [] },
      { latest_id: 1, alerts: [alert(1, true)] },
      { latest_id: 2, alerts: [alert(2)] },
    )
    const { result } = renderHook(() => useAlerts())

    await act(() => vi.advanceTimersByTimeAsync(ALERTS_POLL_MS))
    expect(result.current.alerts).toHaveLength(1)
    expect(playChime).not.toHaveBeenCalled()

    await act(() => vi.advanceTimersByTimeAsync(ALERTS_POLL_MS))
    expect(result.current.alerts).toHaveLength(2)
    expect(playChime).toHaveBeenCalledOnce()
  })
})
