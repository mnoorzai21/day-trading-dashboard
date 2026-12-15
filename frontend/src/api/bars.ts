// GET /api/bars: historical bars (see backend/app/api/bars.py). fill=true asks the backend to
// fetch missing or stale bars from Schwab first, so any symbol charts, even if never backfilled.
// Prices arrive as strings, e.g. "720.3427", so no precision is lost on the way.

export type Timeframe = '1m' | '5m' | '15m' | '1h' | '1d'

export interface Bar {
  symbol: string
  timeframe: Timeframe
  start: string // ISO time in UTC
  open: string
  high: string
  low: string
  close: string
  volume: number
}

export async function fetchBars(
  symbol: string,
  timeframe: Timeframe = '1m',
  signal?: AbortSignal,
): Promise<Bar[]> {
  const params = new URLSearchParams({ symbol, timeframe, fill: 'true' })
  const response = await fetch(`/api/bars?${params}`, { signal })
  if (!response.ok) {
    throw new Error(`Bars request failed with HTTP ${response.status}`)
  }
  const data: unknown = await response.json()
  if (!Array.isArray(data)) {
    throw new Error('Bars response was not a list')
  }
  return data as Bar[]
}
