// GET /api/live/config: which symbols are in the watchlist vs. the market context bar

export interface LiveConfig {
  watchlist: string[]
  market_context: string[]
}

export async function fetchLiveConfig(signal?: AbortSignal): Promise<LiveConfig> {
  const response = await fetch('/api/live/config', { signal })
  if (!response.ok) {
    throw new Error(`Live config request failed with HTTP ${response.status}`)
  }
  return (await response.json()) as LiveConfig
}
