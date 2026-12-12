import { useMemo, useState } from 'react'
import type { Bar, Timeframe } from '../api/bars'
import { useBars } from '../hooks/useBars'
import {
  EMA20_COLOR,
  EMA9_COLOR,
  MACD_COLOR,
  SIGNAL_COLOR,
  SMA200_COLOR,
  VWAP_COLOR,
} from '../lib/chartTheme'
import { computeIndicators } from '../lib/indicators'
import { NO_LEVELS, computeLevels } from '../lib/levels'
import { PriceChart } from './PriceChart'

// Only the timeframes the backfill stores today.
const TIMEFRAMES: Timeframe[] = ['1m', '1d']
const NO_BARS: Bar[] = []

const LEGEND: [label: string, color: string, intradayOnly: boolean][] = [
  ['VWAP', VWAP_COLOR, true],
  ['EMA 9', EMA9_COLOR, false],
  ['EMA 20', EMA20_COLOR, false],
  ['SMA 200', SMA200_COLOR, false],
  ['MACD', MACD_COLOR, false],
  ['Signal', SIGNAL_COLOR, false],
]

interface ChartPanelProps {
  symbols: string[]
  symbol: string // owned by App, so other panels (Level 2) can follow it
  onSymbolChange: (symbol: string) => void
}

export function ChartPanel({ symbols, symbol, onSymbolChange }: ChartPanelProps) {
  const [timeframe, setTimeframe] = useState<Timeframe>('1m')
  const options = symbols.includes(symbol) ? symbols : [symbol, ...symbols]
  const state = useBars(symbol, timeframe)
  const bars = state.status === 'ready' ? state.bars : NO_BARS
  const intraday = timeframe === '1m'

  // Intraday levels only make sense on intraday bars; moving averages work on any timeframe.
  const levels = useMemo(() => (intraday ? computeLevels(bars) : NO_LEVELS), [bars, intraday])
  const indicators = useMemo(() => computeIndicators(bars), [bars])

  return (
    <div className="chart-panel">
      <div className="chart-toolbar">
        <select
          aria-label="Symbol"
          value={symbol}
          onChange={(event) => onSymbolChange(event.target.value)}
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
        <ul className="chart-legend" aria-label="Indicators">
          {LEGEND.filter(([, , intradayOnly]) => intraday || !intradayOnly).map(
            ([label, color]) => (
              <li key={label}>
                <span className="legend-swatch" style={{ background: color }} />
                {label}
              </li>
            ),
          )}
        </ul>
      </div>
      <PriceChart
        bars={bars}
        timeframe={timeframe}
        viewKey={`${symbol}:${timeframe}`}
        levels={levels}
        indicators={indicators}
      />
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
