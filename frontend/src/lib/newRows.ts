// Which scanner rows just entered the list, so a new runner stands out.

export const NEW_FOR_MS = 60_000 // a new row is highlighted this long
export const GONE_AFTER_MS = 5 * 60_000 // away longer than this, a return counts as new

/** When a symbol first entered the list (0 = already there when we started) and was last seen. */
export interface Seen {
  first: number
  last: number
}

/**
 * Updates the record after a poll. `previous` null = the first poll (opening the app or a new
 * preset): its rows count as already there, so nothing lights up. A symbol that leaves and comes
 * back within GONE_AFTER_MS keeps its first time, so a flickering row doesn't flash again.
 */
export function trackSeen(
  previous: ReadonlyMap<string, Seen> | null,
  symbols: readonly string[],
  now: number,
): Map<string, Seen> {
  const next = new Map<string, Seen>()
  if (previous) {
    for (const [symbol, seen] of previous) {
      if (now - seen.last <= GONE_AFTER_MS) next.set(symbol, seen)
    }
  }
  for (const symbol of symbols) {
    const first = next.get(symbol)?.first ?? (previous === null ? 0 : now)
    next.set(symbol, { first, last: now })
  }
  return next
}

/** Symbols in the list right now that entered it less than NEW_FOR_MS ago. */
export function newSymbols(seen: ReadonlyMap<string, Seen>, now: number): Set<string> {
  const fresh = new Set<string>()
  for (const [symbol, { first, last }] of seen) {
    if (first > 0 && last === now && now - first < NEW_FOR_MS) fresh.add(symbol)
  }
  return fresh
}
