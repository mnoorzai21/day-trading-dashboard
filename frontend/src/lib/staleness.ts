// When a symbol's quotes stop (halted, or not trading in this session), its last metrics
// stay on screen. These helpers tell how old they are, so the dashboard can say so.

import type { Session } from '../api/live'

export const STALE_MS = 5 * 60_000 // no quote for 5 minutes while the market is open

/** How long ago the last quote was (ms), or null if unknown. */
export function quoteAge(updatedAt: string, now: number): number | null {
  const time = Date.parse(updatedAt)
  if (!now || Number.isNaN(time)) return null
  return Math.max(0, now - time)
}

/** True when the market is open but this symbol's last quote is older than STALE_MS. */
export function isStale(age: number | null, session: Session | null): boolean {
  return age !== null && session !== null && session !== 'closed' && age > STALE_MS
}

/** A short age, e.g. "7m" or "3h 40m". */
export function formatQuiet(ms: number): string {
  const minutes = Math.floor(ms / 60_000)
  if (minutes < 60) return `${minutes}m`
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return rest ? `${hours}h ${rest}m` : `${hours}h`
}
