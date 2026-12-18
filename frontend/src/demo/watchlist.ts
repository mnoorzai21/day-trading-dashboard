// Demo watchlist: kept in memory for this page, so visitors can add and remove symbols.
// The demo fetch and the demo live socket share one, so an added symbol starts streaming.

import { DEMO_WATCHLIST } from './market'

export const MAX_SYMBOLS = 50 // same as the backend
const SYMBOL = /^\$?[A-Z][A-Z0-9./-]{0,11}$/ // same rule as the backend

export class DemoWatchlist {
  symbols: string[]

  constructor(initial: readonly string[] = DEMO_WATCHLIST) {
    this.symbols = [...initial]
  }

  /** Add a symbol at the end. Returns the backend's message if it would refuse, else null. */
  add(raw: string): string | null {
    const symbol = raw.trim().toUpperCase()
    if (!SYMBOL.test(symbol)) return `Not a valid symbol: '${raw.trim()}'`
    if (this.symbols.includes(symbol)) return null
    if (this.symbols.length >= MAX_SYMBOLS) return `The watchlist is full (${MAX_SYMBOLS} symbols)`
    this.symbols = [...this.symbols, symbol]
    return null
  }

  remove(raw: string): void {
    const symbol = raw.trim().toUpperCase()
    this.symbols = this.symbols.filter((candidate) => candidate !== symbol)
  }
}
