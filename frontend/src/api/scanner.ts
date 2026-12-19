// The backend's scanner: its presets, and each preset's latest matches.

export type ScannerStatus = 'idle' | 'running' | 'error'

export interface ScannerRow {
  symbol: string
  last: string // decimals arrive as strings, so prices stay exact
  change_pct: string
  volume: number
  rvol: string | null
  spread_pct?: string | null
  change_5m_pct?: string | null // how much it moved in the last 5 minutes
  volume_5m?: number | null // shares traded in the last 5 minutes
  rvol_5m?: string | null // those 5 minutes vs. a normal 5 minutes
  float_shares?: number | null // null = unknown (shown as "?")
  country_code?: string | null // e.g. "CN"; null when there's no standard code
  country?: string | null // e.g. "China"; null until looked up
  news_at?: string | null // newest article in the last 3 days (ISO time)
  fresh_news?: boolean // that article is from today (since 4:00 AM ET)
  headline?: string | null
  news_source?: string | null // e.g. "benzinga"
  catalyst?: string | null // e.g. "FDA", "Offering"
  catalyst_tone?: 'positive' | 'neutral' | 'negative' | null
  miss?: string | null // near misses only: the missed pillar, e.g. "Float"
  miss_detail?: string | null // e.g. "Float 24.1M (max 20.0M)"
  dilution_form?: string | null // newest dilution filing in 90 days, e.g. "S-3", "424B5"
  dilution_filed?: string | null // its filing date, e.g. "2026-12-07"
  dilution_url?: string | null // the filing on sec.gov
}

export interface ScannerSnapshot {
  status: ScannerStatus
  preset: string
  updated_at: string | null
  scanned: number
  rows: ScannerRow[]
  near_misses?: ScannerRow[] // stocks missing one pillar by a little (5 Pillars)
}

export interface ScannerPreset {
  id: string
  name: string
  description: string
}

/** True when the JSON has the fields the scanner panel reads. */
function isSnapshot(value: unknown): value is ScannerSnapshot {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Partial<ScannerSnapshot>
  return Array.isArray(candidate.rows) && typeof candidate.scanned === 'number'
}

function isPresetList(value: unknown): value is ScannerPreset[] {
  return (
    Array.isArray(value) &&
    value.every((item: unknown) => {
      if (typeof item !== 'object' || item === null) return false
      const preset = item as Partial<ScannerPreset>
      return typeof preset.id === 'string' && typeof preset.name === 'string'
    })
  )
}

async function getJson(url: string, signal?: AbortSignal): Promise<unknown> {
  const response = await fetch(url, { signal })
  if (!response.ok) {
    throw new Error(`Request failed: ${url} (${response.status})`)
  }
  return (await response.json()) as unknown
}

export async function fetchScanner(preset: string, signal?: AbortSignal): Promise<ScannerSnapshot> {
  const body = await getJson(`/api/scanner?preset=${encodeURIComponent(preset)}`, signal)
  if (!isSnapshot(body)) {
    throw new Error('Scanner response has an unexpected shape')
  }
  return body
}

export async function fetchPresets(signal?: AbortSignal): Promise<ScannerPreset[]> {
  const body = await getJson('/api/scanner/presets', signal)
  if (!isPresetList(body)) {
    throw new Error('Presets response has an unexpected shape')
  }
  return body
}
