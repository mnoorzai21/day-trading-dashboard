import { describe, expect, it } from 'vitest'
import { DemoWatchlist, MAX_SYMBOLS } from './watchlist'

describe('demo watchlist', () => {
  it('adds in capitals, at the end, once', () => {
    const watchlist = new DemoWatchlist(['NVQL'])
    expect(watchlist.add(' nvda ')).toBeNull()
    expect(watchlist.add('NVDA')).toBeNull()
    expect(watchlist.symbols).toEqual(['NVQL', 'NVDA'])
  })

  it('refuses what the backend refuses, with the same message', () => {
    const watchlist = new DemoWatchlist([])
    expect(watchlist.add('NV QL')).toBe("Not a valid symbol: 'NV QL'")
    const full = new DemoWatchlist(Array.from({ length: MAX_SYMBOLS }, (_, i) => `T${i}`))
    expect(full.add('NVDA')).toBe(`The watchlist is full (${MAX_SYMBOLS} symbols)`)
  })

  it('removes a symbol', () => {
    const watchlist = new DemoWatchlist(['NVQL', 'BRZL'])
    watchlist.remove('nvql')
    expect(watchlist.symbols).toEqual(['BRZL'])
  })
})
