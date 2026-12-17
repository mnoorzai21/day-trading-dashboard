import { describe, expect, it } from 'vitest'
import { DEMO_PRESETS, scannerSnapshot } from './market'

const START = Date.parse('2026-12-17T14:00:00Z')
const MINUTE = 60_000
// Check many moments, since prices and volume change with the clock
const MOMENTS = [0, 1, 3, 7, 12, 30, 90, 240, 600].map((minutes) => START + minutes * MINUTE)

describe('demo scanner', () => {
  it('5 Pillars rows pass all five pillars at every moment', () => {
    for (const now of MOMENTS) {
      const { rows } = scannerSnapshot('five-pillars', START, now)
      expect(rows.length).toBeGreaterThan(0)
      for (const row of rows) {
        expect(Number(row.last)).toBeGreaterThanOrEqual(1)
        expect(Number(row.last)).toBeLessThanOrEqual(20)
        expect(Number(row.change_pct)).toBeGreaterThanOrEqual(20)
        expect(Number(row.rvol)).toBeGreaterThan(5)
        if (row.float_shares != null) expect(row.float_shares).toBeLessThan(20_000_000)
        expect(row.fresh_news).toBe(true)
      }
    }
  })

  it('near misses name their pillar and keep missing it at every moment', () => {
    for (const now of MOMENTS) {
      const near = scannerSnapshot('five-pillars', START, now).near_misses ?? []
      expect(near.length).toBeGreaterThan(0)
      for (const row of near) {
        expect(row.miss).toBeTruthy()
        expect(row.miss_detail).toBeTruthy()
      }
      const byMiss = (pillar: string) => near.find((row) => row.miss === pillar)
      expect(Number(byMiss('Price')?.last)).toBeGreaterThan(20)
      expect(Number(byMiss('RVol')?.rvol)).toBeLessThanOrEqual(5)
      expect(byMiss('Float')?.float_shares).toBeGreaterThan(20_000_000)
      expect(byMiss('News')?.fresh_news).toBe(false)
    }
  })

  it('shows near misses only under 5 Pillars', () => {
    expect(scannerSnapshot('early-movers', START, START).near_misses).toEqual([])
    expect(scannerSnapshot('gappers', START, START).near_misses).toEqual([])
  })

  it('has rows for every preset it lists', () => {
    for (const preset of DEMO_PRESETS) {
      expect(scannerSnapshot(preset.id, START, START).rows.length).toBeGreaterThan(0)
    }
  })

  it('sorts rows by gain, biggest first', () => {
    const gains = scannerSnapshot('gappers', START, START).rows.map((row) => Number(row.change_pct))
    expect(gains).toEqual([...gains].sort((a, b) => b - a))
  })

  it('moves prices over time', () => {
    const prices = (now: number) =>
      scannerSnapshot('gappers', START, now)
        .rows.map((row) => `${row.symbol}:${row.last}`)
        .sort()
    expect(prices(START + 2 * MINUTE)).not.toEqual(prices(START))
  })

  it('falls back to 5 Pillars for an unknown preset', () => {
    expect(scannerSnapshot('nope', START, START).preset).toBe('five-pillars')
  })
})
