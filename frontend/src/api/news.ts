// GET /api/news: one symbol's recent articles, or the newest for any symbol.

export type NewsStatus = 'idle' | 'catching_up' | 'streaming' | 'polling' | 'error'

export interface NewsItem {
  id: number
  headline: string
  source: string
  url: string | null
  created_at: string // ISO time in UTC
  symbols: string[]
  catalyst?: string // e.g. "FDA", "Offering", "Other"
  catalyst_tone?: 'positive' | 'neutral' | 'negative'
}

export interface NewsFeed {
  status: NewsStatus
  error: string | null
  items: NewsItem[]
}

function isNewsFeed(value: unknown): value is NewsFeed {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Partial<NewsFeed>
  return Array.isArray(candidate.items) && typeof candidate.status === 'string'
}

/** One symbol's news (last 72 hours), or the newest for any symbol when `symbol` is null. */
export async function fetchNews(symbol: string | null, signal?: AbortSignal): Promise<NewsFeed> {
  const params = new URLSearchParams({ limit: '50' })
  if (symbol) params.set('symbol', symbol)
  const response = await fetch(`/api/news?${params}`, { signal })
  if (!response.ok) {
    throw new Error(`News request failed: ${response.status}`)
  }
  const body: unknown = await response.json()
  if (!isNewsFeed(body)) {
    throw new Error('News response has an unexpected shape')
  }
  return body
}
