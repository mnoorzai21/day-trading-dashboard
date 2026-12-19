// GET /api/live/status: whether the backend's stream from the broker is working
// (see backend/app/api/live.py). The "Live" badge only covers browser ↔ backend.

export type FeedStatus = 'stopped' | 'starting' | 'streaming' | 'reconnecting' | 'error'

export interface FeedState {
  status: FeedStatus
  error: string | null
}

function isFeedState(value: unknown): value is FeedState {
  if (typeof value !== 'object' || value === null) return false
  return typeof (value as Partial<FeedState>).status === 'string'
}

export async function fetchFeedState(signal?: AbortSignal): Promise<FeedState> {
  const response = await fetch('/api/live/status', { signal })
  if (!response.ok) {
    throw new Error(`Live status request failed: ${response.status}`)
  }
  const body: unknown = await response.json()
  if (!isFeedState(body)) {
    throw new Error('Live status response has an unexpected shape')
  }
  return { status: body.status, error: body.error ?? null }
}
