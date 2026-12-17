// Turns demo mode on: from here on, backend calls are answered in the browser (see fetch.ts).

import { createDemoFetch } from './fetch'

export function installDemo(): void {
  const realFetch = window.fetch.bind(window)
  window.fetch = createDemoFetch(Date.now(), realFetch)
}
