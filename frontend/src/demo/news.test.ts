import { describe, expect, it } from 'vitest'
import { STOCKS } from './market'
import { newsFeed } from './news'

const START = Date.parse('2026-12-17T14:00:00Z')
const MINUTE = 60_000

describe('demo news', () => {
  it("shows only the symbol's stories, newest first", () => {
    const { items } = newsFeed('NVQL', 50, START, START)
    expect(items.length).toBeGreaterThanOrEqual(2)
    for (const item of items) expect(item.symbols).toContain('NVQL')
    const times = items.map((item) => Date.parse(item.created_at))
    expect(times).toEqual([...times].sort((a, b) => b - a))
  })

  it('has every scanner headline in its symbol feed', () => {
    for (const stock of STOCKS) {
      if (!stock.news) continue
      const headlines = newsFeed(stock.symbol, 50, START, START).items.map((item) => item.headline)
      expect(headlines).toContain(stock.news.headline)
    }
  })

  it('shows every symbol in the market feed, up to the limit', () => {
    const all = newsFeed(null, 50, START, START).items
    expect(new Set(all.flatMap((item) => item.symbols)).size).toBeGreaterThan(5)
    expect(newsFeed(null, 3, START, START).items).toHaveLength(3)
  })

  it('brings in new stories after the page opens', () => {
    const later = 'Brazelton Robotics says the new contract runs through 2028'
    const headlines = (now: number) => newsFeed('BRZL', 50, START, now).items.map((i) => i.headline)
    expect(headlines(START)).not.toContain(later)
    expect(headlines(START + 2 * MINUTE)).toContain(later)
  })

  it('reports a streaming feed with no error', () => {
    const feed = newsFeed(null, 50, START, START)
    expect(feed.status).toBe('streaming')
    expect(feed.error).toBeNull()
  })
})
