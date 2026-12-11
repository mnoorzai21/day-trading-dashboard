// Level 2 order book for the chart's symbol: bids left, asks right, best prices on top.

import type { BookLevel } from '../api/book'
import { useBook } from '../hooks/useBook'
import { displayPrice, spread, venueLabel } from '../lib/book'

const DEPTH = 10 // price levels shown per side

interface SideProps {
  label: 'Bids' | 'Asks'
  levels: BookLevel[]
  maxSize: number
}

function Side({ label, levels, maxSize }: SideProps) {
  // Always DEPTH rows, so the panel keeps its size as levels come and go.
  const rows: (BookLevel | undefined)[] = Array.from({ length: DEPTH }, (_, i) => levels[i])

  return (
    <table className={`level2-side level2-${label.toLowerCase()}`} aria-label={label}>
      <thead>
        <tr>
          <th>Venue</th>
          <th>{label === 'Bids' ? 'Bid' : 'Ask'}</th>
          <th>Size</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((level, i) =>
          level ? (
            <tr key={level.price} className={i === 0 ? 'level2-inside' : undefined}>
              <td title={level.venues.join(', ')}>{venueLabel(level.venues)}</td>
              <td className="level2-price">{displayPrice(level.price)}</td>
              <td className="level2-size">
                <span
                  className="level2-bar"
                  style={{ width: `${(level.size / maxSize) * 100}%` }}
                />
                <span className="level2-size-value">{level.size.toLocaleString()}</span>
              </td>
            </tr>
          ) : (
            // A blank placeholder row keeps the height; hidden from screen readers.
            <tr key={`empty-${i}`} className="level2-empty" aria-hidden="true">
              <td colSpan={3}>&nbsp;</td>
            </tr>
          ),
        )}
      </tbody>
    </table>
  )
}

interface Level2Props {
  symbol: string
}

export function Level2({ symbol }: Level2Props) {
  const { book, status } = useBook(symbol)

  if (!book) {
    const text = status === 'reconnecting' ? 'Reconnecting…' : `Waiting for ${symbol} book…`
    return <p className="level2-message">{text}</p>
  }

  const bids = book.bids.slice(0, DEPTH)
  const asks = book.asks.slice(0, DEPTH)
  // One scale for both sides, so a big bid and a big ask bar mean the same size.
  const maxSize = Math.max(1, ...bids.map((l) => l.size), ...asks.map((l) => l.size))
  const bestBid = bids[0]?.price
  const bestAsk = asks[0]?.price

  return (
    <div className="level2">
      <div className="level2-header">
        <strong>{book.symbol}</strong>
        <span>{book.book}</span>
        {bestBid && bestAsk && <span>Spread {spread(bestBid, bestAsk)}</span>}
        {status === 'reconnecting' && <span className="level2-stale">Reconnecting…</span>}
      </div>
      <div className="level2-sides">
        <Side label="Bids" levels={bids} maxSize={maxSize} />
        <Side label="Asks" levels={asks} maxSize={maxSize} />
      </div>
    </div>
  )
}
