// Demo live data: what the backend's /ws/live, /ws/tape and /ws/book sockets would send,
// built from the same simulated prices as the scanner and the chart.

import type { BookLevel, OrderBook } from '../api/book'
import type { Session, SymbolMetrics } from '../api/live'
import type { Trade, TradeSide } from '../api/tape'
import { demoBars } from './bars'
import { DEMO_WATCHLIST, STOCKS, toRow } from './market'

export const MARKET_CONTEXT = ['SPY', 'QQQ', 'IWM']
export const LIVE_SYMBOLS = [...DEMO_WATCHLIST, ...MARKET_CONTEXT]
export const TRADE_MS = 800 // one print every 0.8 seconds
export const BOOK_DEPTH = 10
const MARKET_SPREAD_PCT = 0.02
const VENUES = ['NSDQ', 'ARCX', 'EDGX', 'BATS', 'IEXG', 'MEMX']

const ET_CLOCK = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York',
  weekday: 'short',
  hour: 'numeric',
  minute: 'numeric',
  hourCycle: 'h23',
})
const ET_DATE = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' }) // YYYY-MM-DD

/** The trading session at this moment, by the New York clock. */
export function sessionAt(now: number): Session {
  const parts = Object.fromEntries(ET_CLOCK.formatToParts(now).map((p) => [p.type, p.value]))
  if (parts.weekday === 'Sat' || parts.weekday === 'Sun') return 'closed'
  const minutes = Number(parts.hour) * 60 + Number(parts.minute)
  if (minutes < 4 * 60) return 'overnight'
  if (minutes < 9 * 60 + 30) return 'pre_market'
  if (minutes < 16 * 60) return 'regular'
  if (minutes < 20 * 60) return 'after_hours'
  return 'overnight'
}

/** A steady "random" number from 0 to 1 for any key. */
function noise(key: number): number {
  const x = Math.sin(key * 12.9898) * 43758.5453
  return x - Math.floor(x)
}

function seedOf(symbol: string): number {
  return [...symbol].reduce((sum, char) => sum + char.charCodeAt(0), 0)
}

function lastPrice(symbol: string, start: number, now: number): number {
  const bars = demoBars(symbol, '1m', start, now)
  return Number(bars[bars.length - 1].close)
}

/** Bid and ask around the last price, on whole cents. */
function quote(symbol: string, last: number): { bid: number; ask: number } {
  const spreadPct = STOCKS.find((stock) => stock.symbol === symbol)?.spreadPct ?? MARKET_SPREAD_PCT
  const half = (last * spreadPct) / 200
  return { bid: Math.floor((last - half) * 100) / 100, ask: Math.ceil((last + half) * 100) / 100 }
}

/** One symbol's live metrics, like the backend's MetricsTracker sends. */
export function metricsFor(symbol: string, start: number, now: number): SymbolMetrics {
  const bars = demoBars(symbol, '1m', start, now)
  const daily = demoBars(symbol, '1d', start, now)
  const previous = Number(daily[daily.length - 2].close)
  const last = Number(bars[bars.length - 1].close)
  const stock = STOCKS.find((candidate) => candidate.symbol === symbol)
  const row = stock ? toRow(stock, start, now) : null
  const { bid, ask } = quote(symbol, last)

  let volume = 0
  let weighted = 0
  let high = last
  let low = last
  for (const bar of bars) {
    const [barHigh, barLow, barClose] = [bar.high, bar.low, bar.close].map(Number)
    volume += bar.volume
    weighted += ((barHigh + barLow + barClose) / 3) * bar.volume
    high = Math.max(high, barHigh)
    low = Math.min(low, barLow)
  }
  const vwap = weighted / volume
  const totalVolume = row ? row.volume : volume

  return {
    symbol,
    trade_date: ET_DATE.format(now),
    session: sessionAt(now),
    last: last.toFixed(2),
    bid: bid.toFixed(2),
    ask: ask.toFixed(2),
    volume: totalVolume,
    session_volume: totalVolume,
    rvol: row?.rvol ?? null,
    previous_close: previous.toFixed(2),
    change: (last - previous).toFixed(2),
    change_pct: ((last / previous - 1) * 100).toFixed(2),
    spread: (ask - bid).toFixed(2),
    spread_pct: (((ask - bid) / last) * 100).toFixed(2),
    vwap: vwap.toFixed(2),
    vwap_distance_pct: ((last / vwap - 1) * 100).toFixed(2),
    high: high.toFixed(2),
    low: low.toFixed(2),
    pre_market_high: null,
    pre_market_low: null,
    updated_at: new Date(now).toISOString(),
  }
}

/** The print at this moment: buys hit the ask, sells hit the bid, sizes in round lots. */
export function tradeAt(symbol: string, start: number, time: number): Trade {
  const at = Math.floor(time / TRADE_MS) * TRADE_MS
  const key = at / TRADE_MS + seedOf(symbol)
  const { bid, ask } = quote(symbol, lastPrice(symbol, start, at))
  const roll = noise(key)
  const side: TradeSide = roll < 0.45 ? 'buy' : roll < 0.9 ? 'sell' : 'mid'
  const price = side === 'buy' ? ask : side === 'sell' ? bid : (bid + ask) / 2
  return {
    symbol,
    time: new Date(at).toISOString(),
    price: price.toFixed(4),
    size: (1 + Math.floor(noise(key + 0.5) * 40)) * 100,
    side,
  }
}

/** The last few prints, oldest first. */
export function recentTrades(symbol: string, start: number, now: number, count = 40): Trade[] {
  return Array.from({ length: count }, (_, i) =>
    tradeAt(symbol, start, now - (count - 1 - i) * TRADE_MS),
  )
}

/** A Level 2 book around the current quote; sizes change every second. */
export function bookAt(symbol: string, start: number, now: number): OrderBook {
  const second = Math.floor(now / 1000)
  const { bid, ask } = quote(symbol, lastPrice(symbol, start, now))
  const level = (price: number, depth: number, side: number): BookLevel => {
    const key = second + seedOf(symbol) + depth * 7 + side * 101
    const index = Math.floor(noise(key) * VENUES.length)
    const venues =
      noise(key + 0.25) < 0.4
        ? [VENUES[index], VENUES[(index + 1) % VENUES.length]]
        : [VENUES[index]]
    return { price: price.toFixed(2), size: (1 + Math.floor(noise(key + 0.5) * 50)) * 100, venues }
  }
  const depths = Array.from({ length: BOOK_DEPTH }, (_, i) => i)
  return {
    symbol,
    book: 'NASDAQ',
    time: new Date(now).toISOString(),
    bids: depths.map((depth) => level(bid - depth * 0.01, depth, 0)), // best (highest) first
    asks: depths.map((depth) => level(ask + depth * 0.01, depth, 1)), // best (lowest) first
  }
}
