import { useMemo, useState } from 'react'
import type { Bar, Timeframe } from '../api/bars'
import { useBars } from '../hooks/useBars'
import { NO_LEVELS, computeLevels } from '../lib/levels'
import { PriceChart } from './PriceChart'

// Only the timeframes the backfill stores today.
const TIMEFRAMES: Timeframe[] = ['1m', '1d']
const NO_BARS: Bar[] = []

interface ChartPanelProps {
  symbols: string[]
}

export function ChartPanel({ symbols }: ChartPanelProps) {
  const [picked, setPicked] = useState<string | null>(null)
  const [timeframe, setTimeframe] = useState<Timeframe>('1m')
  const symbol = picked ?? symbols[0] ?? 'SPY'
  const options = symbols.includes(symbol) ? symbols : [symbol, ...symbols]
  const state = useBars(symbol, timeframe)
  const bars = state.status === 'ready' ? state.bars : NO_BARS

  // Intraday levels only make sense on intraday bars.
  const levels = useMemo(
    () => (timeframe === '1m' ? computeLevels(bars) : NO_LEVELS),
    [bars, timeframe],
  )

  return (
    <div className="chart-panel">
      <div className="chart-toolbar">
        <select
          aria-label="Symbol"
          value={symbol}
          onChange={(event) => setPicked(event.target.value)}
        >
          {options.map((option) => (
            <option key={option}>{option}</option>
          ))}
        </select>
        <div role="group" aria-label="Timeframe" className="chart-timeframes">
          {TIMEFRAMES.map((option) => (
            <button
              key={option}
              type="button"
              aria-pressed={option === timeframe}
              onClick={() => setTimeframe(option)}
            >
              {option}
            </button>
          ))}
        </div>
      </div>
      <PriceChart bars={bars} levels={levels} />
      {state.status === 'loading' && <p className="chart-message">Loading…</p>}
      {state.status === 'error' && (
        <p className="chart-message" role="alert">
          {state.message}
        </p>
      )}
      {state.status === 'ready' && state.bars.length === 0 && (
        <p className="chart-message">No stored bars. Run the backfill.</p>
      )}
    </div>
  )
}
