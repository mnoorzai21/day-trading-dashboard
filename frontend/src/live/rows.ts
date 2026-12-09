import type { SymbolMetrics } from '../api/live'

export type Direction = 'up' | 'down' | null

/** One watchlist row: the latest metrics, plus which way the last price just moved. */
export interface LiveRow {
  metrics: SymbolMetrics
  direction: Direction
  tick: number // increases on every price change; used to restart the flash animation
}

export type LiveRows = Record<string, LiveRow>

export function fromSnapshot(list: SymbolMetrics[]): LiveRows {
  return Object.fromEntries(
    list.map((metrics) => [metrics.symbol, { metrics, direction: null, tick: 0 }]),
  )
}

function compare(previous: string | null, next: string | null): Direction {
  if (previous === null || next === null) return null
  const difference = Number(next) - Number(previous)
  return difference > 0 ? 'up' : difference < 0 ? 'down' : null
}

/** Returns new rows with one symbol updated (never changes the old object). */
export function withUpdate(rows: LiveRows, metrics: SymbolMetrics): LiveRows {
  const previous = rows[metrics.symbol]
  const direction = previous ? compare(previous.metrics.last, metrics.last) : null

  const row: LiveRow =
    direction === null
      ? { metrics, direction: previous?.direction ?? null, tick: previous?.tick ?? 0 }
      : { metrics, direction, tick: (previous?.tick ?? 0) + 1 }

  return { ...rows, [metrics.symbol]: row }
}

/** Only the rows for these symbols, in the given order (missing symbols are skipped). */
export function pickRows(rows: LiveRows, symbols: string[]): LiveRows {
  return Object.fromEntries(
    symbols.filter((symbol) => symbol in rows).map((symbol) => [symbol, rows[symbol]]),
  )
}
