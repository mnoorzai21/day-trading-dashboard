// GET, POST and DELETE /api/watchlist: the editable watchlist (see backend/app/api/watchlist.py).

export interface WatchlistResponse {
  symbols: string[]
}

/** A change the backend refused, with its message for the user, e.g. "Unknown symbol: ZZZZ". */
export class WatchlistError extends Error {}

function isWatchlist(value: unknown): value is WatchlistResponse {
  if (typeof value !== 'object' || value === null) return false
  const symbols = (value as Partial<WatchlistResponse>).symbols
  return Array.isArray(symbols) && symbols.every((symbol) => typeof symbol === 'string')
}

function detailOf(body: unknown): string | null {
  if (typeof body !== 'object' || body === null) return null
  const detail = (body as { detail?: unknown }).detail
  return typeof detail === 'string' ? detail : null
}

async function symbolsFrom(response: Response): Promise<string[]> {
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    throw new WatchlistError(detailOf(body) ?? `Request failed (${response.status})`)
  }
  if (!isWatchlist(body)) {
    throw new Error('Watchlist response has an unexpected shape')
  }
  return body.symbols
}

/** Add a symbol; returns the whole watchlist. Throws WatchlistError with the reason if refused. */
export async function addToWatchlist(symbol: string): Promise<string[]> {
  const response = await fetch('/api/watchlist', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ symbol }),
  })
  return symbolsFrom(response)
}

/** Remove a symbol; returns the whole watchlist. */
export async function removeFromWatchlist(symbol: string): Promise<string[]> {
  const response = await fetch(`/api/watchlist/${encodeURIComponent(symbol)}`, {
    method: 'DELETE',
  })
  return symbolsFrom(response)
}
