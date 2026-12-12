import type { UTCTimestamp } from 'lightweight-charts'
import { describe, expect, it } from 'vitest'
import { lastPerTime, toChartTime } from './chartTime'

describe('toChartTime', () => {
  it('shifts intraday times by the local UTC offset at that moment', () => {
    const iso = '2026-12-11T21:00:00Z'
    const ms = Date.parse(iso)
    const offsetSeconds = -new Date(ms).getTimezoneOffset() * 60

    // Works on any machine: on yours (PT) it's −8 hours, on CI (UTC) it's 0.
    expect(toChartTime(iso, '1m')).toBe(ms / 1000 + offsetSeconds)
  })

  it('puts a daily bar on its New York trading date at midnight', () => {
    // 05:00 UTC on Dec 10 is midnight in New York, so the trading date is Dec 10.
    expect(toChartTime('2026-12-10T05:00:00Z', '1d')).toBe(Date.UTC(2026, 11, 10) / 1000)
    // 03:00 UTC on Dec 10 is still Dec 9 in New York.
    expect(toChartTime('2026-12-10T03:00:00Z', '1d')).toBe(Date.UTC(2026, 11, 9) / 1000)
  })
})

describe('lastPerTime', () => {
  it('keeps the last point when two share a time', () => {
    const t = (seconds: number) => seconds as UTCTimestamp
    const points = [
      { time: t(1), value: 10 },
      { time: t(2), value: 20 },
      { time: t(2), value: 21 }, // e.g. a second row for the same trading day
      { time: t(3), value: 30 },
    ]

    expect(lastPerTime(points).map((p) => p.value)).toEqual([10, 21, 30])
  })
})
