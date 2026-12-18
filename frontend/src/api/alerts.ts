// GET /api/alerts?after=<id>: alerts newer than the last one this page saw.

export type AlertKind = 'early_mover' | 'five_pillars' | 'momentum'

export const ALERT_KINDS: { kind: AlertKind; label: string }[] = [
  { kind: 'five_pillars', label: '⭐ 5 Pillars + fresh news' },
  { kind: 'early_mover', label: '🟢 Early movers' },
  { kind: 'momentum', label: '🚀 Momentum spikes' },
]

export interface Alert {
  id: number
  kind: AlertKind
  symbol: string
  title: string // e.g. "SPWH early mover +12.40%"
  body: string
  created_at: string // ISO time in UTC
  quiet?: boolean // already passing when the backend started: listed, but no sound
}

export interface AlertsResponse {
  latest_id: number
  alerts: Alert[]
}

function isAlertsResponse(value: unknown): value is AlertsResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Partial<AlertsResponse>
  return typeof candidate.latest_id === 'number' && Array.isArray(candidate.alerts)
}

export async function fetchAlerts(after: number, signal?: AbortSignal): Promise<AlertsResponse> {
  const response = await fetch(`/api/alerts?after=${after}`, { signal })
  if (!response.ok) {
    throw new Error(`Alerts request failed: ${response.status}`)
  }
  const body: unknown = await response.json()
  if (!isAlertsResponse(body)) {
    throw new Error('Alerts response has an unexpected shape')
  }
  return body
}
