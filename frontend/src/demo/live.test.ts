import { describe, expect, it } from 'vitest'
import { BOOK_DEPTH, bookAt, metricsFor, sessionAt, tradeAt } from './live'
import { STOCKS, toRow } from './market'

const START = Date.parse('2026-12-17T15:00:00Z') // Thursday, 10:00 AM in New York
const NOW = START + 7 * 60_000

describe('demo live metrics', () => {
  it("matches the scanner's price for scanner stocks", () => {
    const nvql = STOCKS.find((stock) => stock.symbol === 'NVQL')
    if (!nvql) throw new Error('NVQL missing')
    // Right when the page opens (just after the news move) and a few minutes later
    for (const now of [START, NOW]) {
      const row = toRow(nvql, START, now)
      const metrics = metricsFor('NVQL', START, now)
      expect(metrics.last).toBe(row.last)
      expect(metrics.volume).toBe(row.volume)
      expect(metrics.rvol).toBe(row.rvol)
      expect(Math.abs(Number(metrics.change_pct) - Number(row.change_pct))).toBeLessThan(0.5)
    }
  })

  it('quotes a bid below and an ask above the last price', () => {
    for (const symbol of ['NVQL', 'KYTR', 'SPY']) {
      const { bid, last, ask } = metricsFor(symbol, START, NOW)
      expect(Number(bid)).toBeLessThan(Number(last))
      expect(Number(ask)).toBeGreaterThan(Number(last))
    }
  })

  it('keeps VWAP between the low and the high of the day', () => {
    const { vwap, low, high } = metricsFor('BRZL', START, NOW)
    expect(Number(vwap)).toBeGreaterThanOrEqual(Number(low))
    expect(Number(vwap)).toBeLessThanOrEqual(Number(high))
  })

  it('uses the previous close for index ETFs, with no RVol', () => {
    const spy = metricsFor('SPY', START, NOW)
    expect(spy.previous_close).toBe('598.40')
    expect(spy.rvol).toBeNull()
  })
})

describe('demo sessions', () => {
  it('follows the New York clock', () => {
    expect(sessionAt(Date.parse('2026-12-17T12:00:00Z'))).toBe('pre_market') // 7:00 AM
    expect(sessionAt(Date.parse('2026-12-17T15:00:00Z'))).toBe('regular') // 10:00 AM
    expect(sessionAt(Date.parse('2026-12-17T22:00:00Z'))).toBe('after_hours') // 5:00 PM
    expect(sessionAt(Date.parse('2026-12-18T03:00:00Z'))).toBe('overnight') // 10:00 PM
    expect(sessionAt(Date.parse('2026-12-19T15:00:00Z'))).toBe('closed') // Saturday
  })
})

describe('demo tape and book', () => {
  it('prints round lots near the last price', () => {
    const last = Number(metricsFor('NVQL', START, NOW).last)
    for (let i = 0; i < 20; i++) {
      const trade = tradeAt('NVQL', START, NOW - i * 800)
      expect(trade.size % 100).toBe(0)
      expect(Math.abs(Number(trade.price) / last - 1)).toBeLessThan(0.05)
    }
  })

  it('builds a book with the best prices first and no crossed quotes', () => {
    const book = bookAt('KYTR', START, NOW)
    expect(book.bids).toHaveLength(BOOK_DEPTH)
    expect(book.asks).toHaveLength(BOOK_DEPTH)
    const bids = book.bids.map((level) => Number(level.price))
    const asks = book.asks.map((level) => Number(level.price))
    expect(bids).toEqual([...bids].sort((a, b) => b - a))
    expect(asks).toEqual([...asks].sort((a, b) => a - b))
    expect(bids[0]).toBeLessThan(asks[0])
    for (const level of [...book.bids, ...book.asks]) expect(level.venues.length).toBeGreaterThan(0)
  })
})
