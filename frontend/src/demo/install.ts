// Turns demo mode on: from here on, backend calls and sockets are answered in the browser.

import { createDemoFetch } from './fetch'
import { createDemoWebSocket } from './socket'
import { DemoWatchlist } from './watchlist'

export function installDemo(): void {
  const start = Date.now() // one start time, so the scanner, chart and live feeds agree
  const watchlist = new DemoWatchlist() // shared, so an added symbol starts streaming
  const realFetch = window.fetch.bind(window)
  window.fetch = createDemoFetch(start, realFetch, Date.now, watchlist)
  window.WebSocket = createDemoWebSocket(start, Date.now, watchlist) as unknown as typeof WebSocket
}
