// Combines stored 1m bars with live quotes for the same symbol, so the chart moves by itself.

import { useState } from 'react'
import type { Bar } from '../api/bars'
import type { SymbolMetrics } from '../api/live'
import { applyTick } from '../lib/liveBars'

interface LiveBarsState {
  stored: Bar[] // the bars this state was built from
  latest: SymbolMetrics | undefined // the last quote applied
  bars: Bar[] // stored bars + live updates
  volume: number | null // the day's total volume at the last quote, to measure what traded since
}

function begin(stored: Bar[], latest: SymbolMetrics | undefined): LiveBarsState {
  return { stored, latest, bars: stored, volume: latest?.volume ?? null }
}

function advance(state: LiveBarsState, latest: SymbolMetrics | undefined): LiveBarsState {
  const sameSymbol = latest?.symbol === state.bars[0]?.symbol
  if (!latest || latest.last === null || !sameSymbol) return { ...state, latest }

  // Volume is the day's running total, so what traded since the last quote is the difference.
  // It drops back when a new trading day starts; never count that as negative volume.
  const traded = state.volume === null ? 0 : Math.max(0, latest.volume - state.volume)
  const bars = applyTick(state.bars, {
    time: latest.updated_at,
    price: latest.last,
    volume: traded,
  })
  return { ...state, latest, bars, volume: latest.volume }
}

/** `stored` must keep its identity until it really changes (a new fetch), as useBars' does. */
export function useLiveBars(stored: Bar[], latest: SymbolMetrics | undefined): Bar[] {
  const [state, setState] = useState(() => begin(stored, latest))

  // Adjust state while rendering when the inputs change (React's alternative to an effect here).
  if (stored !== state.stored) {
    const next = begin(stored, latest) // new data from the API: start over from it
    setState(next)
    return next.bars
  }
  if (latest !== state.latest) {
    const next = advance(state, latest)
    setState(next)
    return next.bars
  }
  return state.bars
}
