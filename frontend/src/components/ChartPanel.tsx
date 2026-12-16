import { useMemo, useState } from 'react'
import type { Bar, Timeframe } from '../api/bars'
import type { SymbolMetrics } from '../api/live'
import { useLiveBars } from '../hooks/useLiveBars'
import { useBars } from '../hooks/useBars'
import { aggregate } from '../lib/aggregate'
import {
  EMA20_COLOR,
  EMA9_COLOR,
  MACD_COLOR,
  SIGNAL_COLOR,
  SMA200_COLOR,
  VWAP_COLOR,
} from '../lib/chartTheme'
import { computeIndicators } from '../lib/indicators'
import { trimBadPrints } from '../lib/badPrints'
import { NO_LEVELS, computeLevels } from '../lib/levels'
import { ChartErrorBoundary } from './ChartErrorBoundary'
import { PriceChart } from './PriceChart'

const TIMEFRAMES: Timeframe[] = ['1m', '5m', '1d']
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
  latest?: SymbolMetrics // the chart symbol's newest live quote, for live candles
}

export function ChartPanel({ symbols, symbol, onSymbolChange, latest }: ChartPanelProps) {
  const [timeframe, setTimeframe] = useState<Timeframe>('1m')
  const options = symbols.includes(symbol) ? symbols : [symbol, ...symbols]

  // 5-minute bars are built from the stored 1-minute bars, so they need no extra data.
  const source: Timeframe = timeframe === '5m' ? '1m' : timeframe
  const state = useBars(symbol, source)
  // Bad prints (lone odd trades far from the price) are trimmed before anything else sees them,
  // so the candles, key levels, VWAP and moving averages all use the cleaned bars.
  const fetched = useMemo(
    () => (state.status === 'ready' ? trimBadPrints(state.bars) : NO_BARS),
    [state],
  )
  const intraday = timeframe !== '1d'

  // Live quotes extend the 1m bars (and so the 5m bars built from them); daily bars stay as stored.
  const liveBars = useLiveBars(fetched, intraday ? latest : undefined)
  const bars = useMemo(
    () => (timeframe === '5m' ? aggregate(liveBars, 5, '5m') : liveBars),
    [liveBars, timeframe],
  )
  const viewKey = `${symbol}:${timeframe}`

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
      <ChartErrorBoundary resetKey={viewKey}>
        <PriceChart
          bars={bars}
          timeframe={timeframe}
          viewKey={viewKey}
          levels={levels}
          indicators={indicators}
        />
      </ChartErrorBoundary>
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
