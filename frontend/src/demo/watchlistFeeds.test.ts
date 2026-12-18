import { afterEach, describe, expect, it, vi } from 'vitest'
import { fetchLiveConfig } from '../api/config'
import type { LiveMessage } from '../api/live'
import { addToWatchlist, removeFromWatchlist, WatchlistError } from '../api/watchlist'
import { createDemoFetch, type Fetch } from './fetch'
import { createDemoWebSocket } from './socket'
import { DemoWatchlist } from './watchlist'

const START = Date.parse('2026-12-17T15:00:00Z')

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

function useDemoFetch(watchlist: DemoWatchlist) {
  vi.stubGlobal(
    'fetch',
    createDemoFetch(START, vi.fn<Fetch>(), () => START, watchlist),
  )
}

describe('the demo watchlist through the real API helpers', () => {
  it('adds and removes, and the live config follows', async () => {
    useDemoFetch(new DemoWatchlist(['NVQL']))
    expect(await addToWatchlist('nvda')).toEqual(['NVQL', 'NVDA'])
    expect((await fetchLiveConfig()).watchlist).toEqual(['NVQL', 'NVDA'])
    expect(await removeFromWatchlist('NVQL')).toEqual(['NVDA'])
  })

  it('refuses like the backend, with its message', async () => {
    useDemoFetch(new DemoWatchlist([]))
    const attempt = addToWatchlist('NV QL')
    await expect(attempt).rejects.toBeInstanceOf(WatchlistError)
    await expect(attempt).rejects.toThrow("Not a valid symbol: 'NV QL'")
  })

  it('streams a symbol added after the live socket opened', () => {
    vi.useFakeTimers()
    const watchlist = new DemoWatchlist(['NVQL'])
    const DemoSocket = createDemoWebSocket(START, () => START + 60_000, watchlist)
    const socket = new DemoSocket('ws://localhost/ws/live')
    const updated: string[] = []
    socket.onmessage = (event) => {
      const message = JSON.parse(event.data) as LiveMessage
      if (message.type === 'update') updated.push(message.data.symbol)
    }
    vi.advanceTimersByTime(1)
    watchlist.add('NVDA')
    vi.advanceTimersByTime(5000)
    expect(updated).toContain('NVDA')
    socket.close()
  })
})
