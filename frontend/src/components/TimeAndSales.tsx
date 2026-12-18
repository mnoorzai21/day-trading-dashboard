// Time & Sales for the chart's symbol: newest print on top, colored by side, large prints bold.

import { useMemo } from 'react'
import { useTape } from '../hooks/useTape'
import { displayPrice } from '../lib/book'
import { formatTradeTime, largeThreshold, tradeKeys } from '../lib/tape'

interface TimeAndSalesProps {
  symbol: string
}

export function TimeAndSales({ symbol }: TimeAndSalesProps) {
  const { trades, status } = useTape(symbol)
  const threshold = useMemo(() => largeThreshold(trades), [trades])
  // Identical prints are common, so keys need a counter to stay unique
  const keys = useMemo(() => tradeKeys(trades), [trades])

  if (trades.length === 0) {
    const text = status === 'reconnecting' ? 'Reconnecting…' : `Waiting for ${symbol} trades…`
    return <p className="tape-message">{text}</p>
  }

  return (
    <div className="tape">
      <div className="tape-header">
        <strong>{symbol}</strong>
        <span title="Built from Level 1 quotes: each print sums about one second of trades.">
          Approximate · 1s prints
        </span>
        <span>Large ≥ {threshold.toLocaleString()}</span>
        {status === 'reconnecting' && <span className="tape-stale">Reconnecting…</span>}
      </div>
      <div className="tape-scroll">
        <table className="tape-table" aria-label="Time and sales">
          <thead>
            <tr>
              <th>Time</th>
              <th>Price</th>
              <th>Size</th>
            </tr>
          </thead>
          <tbody>
            {trades.map((trade, index) => (
              <tr
                key={keys[index]}
                className={`tape-${trade.side}${trade.size >= threshold ? ' tape-large' : ''}`}
              >
                <td>{formatTradeTime(trade.time)}</td>
                <td>{displayPrice(trade.price)}</td>
                <td>{trade.size.toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
