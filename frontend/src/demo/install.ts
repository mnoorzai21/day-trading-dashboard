// Turns demo mode on: from here on, backend calls and sockets are answered in the browser.

import { createDemoFetch } from './fetch'
import { createDemoWebSocket } from './socket'

export function installDemo(): void {
  const start = Date.now() // one start time, so the scanner, chart and live feeds agree
  const realFetch = window.fetch.bind(window)
  window.fetch = createDemoFetch(start, realFetch)
  window.WebSocket = createDemoWebSocket(start) as unknown as typeof WebSocket
}
