// Demo mode's stand-in for the browser WebSocket. It "connects" to /ws/live, /ws/tape/{symbol}
// and /ws/book/{symbol}, then streams simulated messages in the backend's exact formats.

import type { BookMessage } from '../api/book'
import type { LiveMessage } from '../api/live'
import type { TapeMessage } from '../api/tape'
import { MARKET_CONTEXT, TRADE_MS, bookAt, metricsFor, recentTrades, tradeAt } from './live'
import { DemoWatchlist } from './watchlist'

type Message = LiveMessage | TapeMessage | BookMessage

const MAX_CATCH_UP = 50 // prints sent at most per tick after the tab was in the background

interface Feed {
  intervalMs: number
  opening: (now: number) => Message[] // sent right after connecting
  tick: (now: number, count: number) => Message[] // sent every interval
}

/**
 * Time & Sales for one symbol. Timers never fire exactly on time, so each tick sends every
 * print slot after the last one sent, up to now: prints never repeat, skip or go backwards.
 */
function tapeFeed(symbol: string, start: number): Feed {
  let lastAt = 0
  return {
    intervalMs: TRADE_MS,
    opening: (now) => {
      const trades = recentTrades(symbol, start, now)
      lastAt = Date.parse(trades[trades.length - 1].time)
      return [{ type: 'snapshot', data: trades }]
    },
    tick: (now) => {
      const newest = Math.floor(now / TRADE_MS) * TRADE_MS
      const messages: TapeMessage[] = []
      for (
        let at = Math.max(lastAt + TRADE_MS, newest - (MAX_CATCH_UP - 1) * TRADE_MS);
        at <= newest;
        at += TRADE_MS
      ) {
        messages.push({ type: 'trade', data: tradeAt(symbol, start, at) })
        lastAt = at
      }
      return messages
    },
  }
}

export function feedFor(path: string, start: number, watchlist: DemoWatchlist): Feed | null {
  const [, root, kind, rawSymbol] = path.split('/') // "/ws/tape/NVQL" → "", "ws", "tape", "NVQL"
  if (root !== 'ws') return null
  if (kind === 'live') {
    // Read the watchlist on every tick, so added symbols start streaming right away
    const liveSymbols = () => [...new Set([...watchlist.symbols, ...MARKET_CONTEXT])]
    return {
      intervalMs: 400,
      opening: (now) => [
        { type: 'snapshot', data: liveSymbols().map((symbol) => metricsFor(symbol, start, now)) },
      ],
      // One symbol per tick, taking turns
      tick: (now, count) => {
        const symbols = liveSymbols()
        return [{ type: 'update', data: metricsFor(symbols[count % symbols.length], start, now) }]
      },
    }
  }
  if (!rawSymbol) return null
  const symbol = decodeURIComponent(rawSymbol).toUpperCase()
  if (kind === 'tape') return tapeFeed(symbol, start)
  if (kind === 'book') {
    return {
      intervalMs: 1000,
      opening: (now) => [{ type: 'book', data: bookAt(symbol, start, now) }],
      tick: (now) => [{ type: 'book', data: bookAt(symbol, start, now) }],
    }
  }
  return null
}

export function createDemoWebSocket(
  start: number,
  clock: () => number = Date.now,
  watchlist: DemoWatchlist = new DemoWatchlist(),
) {
  return class DemoWebSocket {
    static readonly CONNECTING = 0
    static readonly OPEN = 1
    static readonly CLOSING = 2
    static readonly CLOSED = 3

    readonly url: string
    readyState = DemoWebSocket.CONNECTING
    onopen: ((event: Event) => void) | null = null
    onmessage: ((event: MessageEvent<string>) => void) | null = null
    onerror: ((event: Event) => void) | null = null
    onclose: ((event: CloseEvent) => void) | null = null
    #timer: ReturnType<typeof setTimeout> | undefined

    constructor(url: string | URL) {
      this.url = String(url)
      const feed = feedFor(new URL(this.url).pathname, start, watchlist)
      // Connect on the next turn, like a real socket, so the page can attach its handlers first
      this.#timer = setTimeout(() => {
        if (!feed) {
          this.#finish() // nothing simulated at this URL
          return
        }
        this.readyState = DemoWebSocket.OPEN
        this.onopen?.(new Event('open'))
        feed.opening(clock()).forEach((message) => this.#deliver(message))
        let count = 0
        this.#timer = setInterval(() => {
          feed.tick(clock(), count++).forEach((message) => this.#deliver(message))
        }, feed.intervalMs)
      }, 0)
    }

    send(): void {
      // The demo feeds don't listen to the page
    }

    close(): void {
      if (this.readyState >= DemoWebSocket.CLOSING) return
      clearTimeout(this.#timer)
      clearInterval(this.#timer)
      this.#finish()
    }

    #deliver(message: Message): void {
      if (this.readyState !== DemoWebSocket.OPEN) return
      this.onmessage?.(new MessageEvent('message', { data: JSON.stringify(message) }))
    }

    #finish(): void {
      this.readyState = DemoWebSocket.CLOSED
      this.onclose?.(new CloseEvent('close'))
    }
  }
}
