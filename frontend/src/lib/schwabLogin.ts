// How the weekly Schwab login stands, so it never runs out by surprise.

export const WARN_BEFORE_MS = 24 * 60 * 60_000 // amber during the last day
export const RENEW_HINT = 'Renew: in backend (venv active), run python -m app.brokers.schwab.login'

export type LoginTone = 'ok' | 'warn' | 'error'

/** Fine, expiring within a day, or expired; with the time left in ms. */
export function loginState(
  expiresAt: string,
  now: number = Date.now(),
): { tone: LoginTone; left: number } {
  const left = Date.parse(expiresAt) - now
  const tone = left <= 0 ? 'error' : left < WARN_BEFORE_MS ? 'warn' : 'ok'
  return { tone, left }
}

/** Time left, short: "5h 12m", "42m". */
export function formatLeft(ms: number): string {
  const minutes = Math.max(0, Math.floor(ms / 60_000))
  const hours = Math.floor(minutes / 60)
  return hours > 0 ? `${hours}h ${minutes % 60}m` : `${minutes}m`
}
