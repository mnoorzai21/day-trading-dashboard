// Demo alerts: the two real alert kinds, fired on a schedule after the page opens, so a
// visitor hears the chime and sees a notification within the first minute.

import type { Alert, AlertKind, AlertsResponse } from '../api/alerts'
import { STOCKS, toRow } from './market'

interface Planned {
  afterSeconds: number // after the page opens
  kind: AlertKind
  symbol: string
}

export const ALERT_PLAN: Planned[] = [
  { afterSeconds: 8, kind: 'five_pillars', symbol: 'NVQL' },
  { afterSeconds: 40, kind: 'early_mover', symbol: 'KYTR' },
  { afterSeconds: 180, kind: 'five_pillars', symbol: 'BRZL' },
  { afterSeconds: 360, kind: 'five_pillars', symbol: 'KYTR' },
]

function toAlert(plan: Planned, id: number, start: number): Alert {
  const at = start + plan.afterSeconds * 1000
  const stock = STOCKS.find((candidate) => candidate.symbol === plan.symbol)
  if (!stock) throw new Error(`Unknown demo symbol: ${plan.symbol}`)
  const change = `+${Number(toRow(stock, start, at).change_pct).toFixed(2)}%`
  const title =
    plan.kind === 'five_pillars'
      ? `⭐ ${plan.symbol} 5 Pillars ${change}`
      : `🟢 ${plan.symbol} early mover ${change}`
  const body = stock.news ? `${stock.news.catalyst}: ${stock.news.headline}` : 'No news'
  return {
    id,
    kind: plan.kind,
    symbol: plan.symbol,
    title,
    body,
    created_at: new Date(at).toISOString(),
  }
}

/** What GET /api/alerts?after= would return at this moment. */
export function alertsAfter(after: number, start: number, now: number): AlertsResponse {
  const fired = ALERT_PLAN.map((plan, index) => toAlert(plan, index + 1, start)).filter(
    (alert) => Date.parse(alert.created_at) <= now,
  )
  return {
    latest_id: Math.max(0, ...fired.map((alert) => alert.id)),
    alerts: fired.filter((alert) => alert.id > after),
  }
}
