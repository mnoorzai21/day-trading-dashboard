import { describe, expect, it } from 'vitest'
import { ALERT_PLAN, alertsAfter } from './alerts'
import { STOCKS } from './market'

const START = Date.parse('2026-12-17T14:00:00Z')
const SECOND = 1000

describe('demo alerts', () => {
  it('has nothing before the first alert is due', () => {
    expect(alertsAfter(0, START, START)).toEqual({ latest_id: 0, alerts: [] })
  })

  it('fires a 5 Pillars alert first, then an early mover', () => {
    const first = alertsAfter(0, START, START + 8 * SECOND)
    expect(first.alerts).toHaveLength(1)
    expect(first.alerts[0].kind).toBe('five_pillars')
    expect(first.alerts[0].title).toMatch(/^⭐ NVQL 5 Pillars \+\d+\.\d{2}%$/)

    const second = alertsAfter(first.latest_id, START, START + 40 * SECOND)
    expect(second.alerts).toHaveLength(1)
    expect(second.alerts[0].kind).toBe('early_mover')
    expect(second.alerts[0].title).toMatch(/^🟢 KYTR early mover/)
  })

  it('returns only alerts newer than after', () => {
    const now = START + 10 * 60 * SECOND
    const all = alertsAfter(0, START, now)
    expect(all.alerts.map((alert) => alert.id)).toEqual([1, 2, 3, 4])
    expect(alertsAfter(all.latest_id, START, now).alerts).toEqual([])
  })

  it('follows the real 5 Pillars rule: news 1 to 60 minutes old and not negative', () => {
    for (const plan of ALERT_PLAN.filter((p) => p.kind === 'five_pillars')) {
      const news = STOCKS.find((stock) => stock.symbol === plan.symbol)?.news
      expect(news).toBeTruthy()
      const ageMinutes = (news?.minutesAgo ?? 0) + plan.afterSeconds / 60
      expect(ageMinutes).toBeGreaterThanOrEqual(1)
      expect(ageMinutes).toBeLessThanOrEqual(60)
      expect(news?.tone).not.toBe('negative')
    }
  })
})
