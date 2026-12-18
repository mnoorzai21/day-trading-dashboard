import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Alert } from '../api/alerts'
import { ALERTS_POLL_MS, useAlerts } from './useAlerts'

function alert(id: number, symbol: string): Alert {
  return {
    id,
    kind: 'early_mover',
    symbol,
    title: `${symbol} early mover +13.00%`,
    body: 'Up 2.73% in 5 min',
    created_at: '2026-12-16T15:00:00Z',
  }
}

const shown: { title: string; onclick: (() => void) | null }[] = []

class FakeNotification {
  static permission: NotificationPermission = 'granted'
  static requestPermission = vi.fn(async () => 'granted' as NotificationPermission)
  onclick: (() => void) | null = null
  title: string
  constructor(title: string) {
    this.title = title
    shown.push(this)
  }
  close() {}
}

beforeEach(() => {
  vi.spyOn(window, 'focus').mockImplementation(() => {}) // jsdom has no real window to focus
  vi.useFakeTimers()
  vi.stubGlobal('Notification', FakeNotification)
  shown.length = 0
})

afterEach(() => {
  localStorage.clear()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function answers(...bodies: unknown[]) {
  const fetchMock = vi.fn()
  for (const body of bodies) {
    fetchMock.mockResolvedValueOnce({ ok: true, json: async () => body } as Response)
  }
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('useAlerts', () => {
  it('lists earlier alerts silently, then announces each new alert', async () => {
    const fetchMock = answers(
      { latest_id: 5, alerts: [alert(5, 'OLD')] }, // before the page opened: listed, not announced
      { latest_id: 6, alerts: [alert(6, 'NEW')] },
    )
    const onOpen = vi.fn()
    const { result } = renderHook(() => useAlerts(onOpen))

    await act(() => vi.advanceTimersByTimeAsync(0)) // first answer
    expect(result.current.alerts.map((a) => a.symbol)).toEqual(['OLD'])
    expect(result.current.unseen).toBe(0)
    expect(shown).toEqual([]) // no notification for what happened before the page opened

    await act(() => vi.advanceTimersByTimeAsync(ALERTS_POLL_MS)) // next poll
    expect(fetchMock).toHaveBeenLastCalledWith('/api/alerts?after=5', expect.anything())
    expect(result.current.alerts.map((a) => a.symbol)).toEqual(['NEW', 'OLD'])
    expect(result.current.unseen).toBe(1)
    expect(shown.map((n) => n.title)).toEqual(['NEW early mover +13.00%'])

    shown[0].onclick?.() // clicking the desktop notification charts the stock
    expect(onOpen).toHaveBeenCalledWith('NEW')

    act(() => result.current.markSeen())
    expect(result.current.unseen).toBe(0)
  })

  it('asks for notification permission when enabled', async () => {
    answers({ latest_id: 0, alerts: [] })
    FakeNotification.permission = 'default'
    const { result } = renderHook(() => useAlerts())

    await act(() => result.current.enable())

    expect(FakeNotification.requestPermission).toHaveBeenCalled()
    expect(result.current.permission).toBe('granted')
    FakeNotification.permission = 'granted'
  })

  it('lists every alert but only announces the checked kinds', async () => {
    localStorage.setItem('alerts:kinds', JSON.stringify({ early_mover: false }))
    answers(
      { latest_id: 0, alerts: [] },
      { latest_id: 2, alerts: [alert(1, 'EARLY'), { ...alert(2, 'STAR'), kind: 'five_pillars' }] },
    )
    const { result } = renderHook(() => useAlerts())

    await act(() => vi.advanceTimersByTimeAsync(0))
    await act(() => vi.advanceTimersByTimeAsync(ALERTS_POLL_MS))

    expect(result.current.alerts.map((a) => a.symbol)).toEqual(['STAR', 'EARLY'])
    expect(shown.map((n) => n.title)).toEqual(['STAR early mover +13.00%']) // only the checked kind
    expect(result.current.kinds).toEqual({
      five_pillars: true,
      early_mover: false,
      momentum: false, // a kind added later starts with its default
    })
  })
})
