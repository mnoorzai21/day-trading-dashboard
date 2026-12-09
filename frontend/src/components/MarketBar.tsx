import { formatPercent, formatPrice, trendClass } from '../lib/format'
import type { LiveRows } from '../live/rows'

// For these, rising means fear in the market, so up is shown in red
const INVERTED = new Set(['$VIX'])

function invert(trend: string): string {
  return trend === 'up' ? 'down' : trend === 'down' ? 'up' : ''
}

export function MarketBar({ symbols, rows }: { symbols: string[]; rows: LiveRows }) {
  if (symbols.length === 0) return null

  return (
    <section className="market-bar" aria-label="Market context">
      {symbols.map((symbol) => {
        const metrics = rows[symbol]?.metrics
        const changePct = metrics?.change_pct ?? null
        const trend = trendClass(changePct)
        const color = INVERTED.has(symbol) ? invert(trend) : trend

        return (
          <div className="market-item" key={symbol}>
            <span className="market-symbol">{symbol.replace(/^\$/, '')}</span>
            <span className="market-last">{formatPrice(metrics?.last ?? null)}</span>
            <span className={`market-change ${color}`}>{formatPercent(changePct)}</span>
          </div>
        )
      })}
    </section>
  )
}
