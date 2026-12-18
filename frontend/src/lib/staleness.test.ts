import { describe, expect, it } from 'vitest'
import { STALE_MS, formatQuiet, isStale, quoteAge } from './staleness'

const NOW = Date.parse('2026-12-18T15:00:00Z')

describe('quote staleness', () => {
  it('measures how old the last quote is', () => {
    expect(quoteAge('2026-12-18T14:50:00Z', NOW)).toBe(10 * 60_000)
    expect(quoteAge('not a time', NOW)).toBeNull()
    expect(quoteAge('2026-12-18T14:50:00Z', 0)).toBeNull() // the clock hasn't answered yet
  })

  it('is stale only when the market is open and quotes stopped for over 5 minutes', () => {
    expect(isStale(STALE_MS + 1, 'regular')).toBe(true)
    expect(isStale(STALE_MS, 'regular')).toBe(false)
    expect(isStale(STALE_MS * 10, 'closed')).toBe(false) // nothing trades: old is normal
    expect(isStale(null, 'regular')).toBe(false)
    expect(isStale(STALE_MS * 10, null)).toBe(false)
  })

  it('writes short ages', () => {
    expect(formatQuiet(7 * 60_000)).toBe('7m')
    expect(formatQuiet(220 * 60_000)).toBe('3h 40m')
    expect(formatQuiet(120 * 60_000)).toBe('2h')
  })
})
