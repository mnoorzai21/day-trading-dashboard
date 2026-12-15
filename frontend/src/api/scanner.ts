// The backend's scanner results: the latest sweep's matches, biggest gainers first.

export type ScannerStatus = 'idle' | 'running' | 'error'

export interface ScannerRow {
  symbol: string
  last: string // decimals arrive as strings, so prices stay exact
  change_pct: string
  volume: number
  rvol: string | null
}

export interface ScannerSnapshot {
  status: ScannerStatus
  updated_at: string | null
  scanned: number
  rows: ScannerRow[]
}

/** True when the JSON has the fields the scanner panel reads. */
function isSnapshot(value: unknown): value is ScannerSnapshot {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Partial<ScannerSnapshot>
  return Array.isArray(candidate.rows) && typeof candidate.scanned === 'number'
}

export async function fetchScanner(signal?: AbortSignal): Promise<ScannerSnapshot> {
  const response = await fetch('/api/scanner', { signal })
  if (!response.ok) {
    throw new Error(`Scanner request failed: ${response.status}`)
  }
  const body: unknown = await response.json()
  if (!isSnapshot(body)) {
    throw new Error('Scanner response has an unexpected shape')
  }
  return body
}
