// The best bid, the midpoint and the best ask at a glance, above the Level 2 ladder.

import type { BookLevel } from '../api/book'
import { displayPrice, topOfBook } from '../lib/book'
import './TopOfBook.css'

const WARNINGS = {
  crossed: {
    text: 'Crossed',
    note: 'bid above ask',
    title: 'The bid is above the ask: common during a halt or with a stale quote.',
  },
  locked: {
    text: 'Locked',
    note: 'bid equals ask',
    title: 'The bid equals the ask: the market may be about to move.',
  },
}

function Side({ label, level }: { label: 'Bid' | 'Ask'; level?: BookLevel }) {
  return (
    <div className={`tob-cell tob-${label.toLowerCase()}`}>
      <span className="tob-label">{label}</span>
      <span className="tob-price">{level ? displayPrice(level.price) : '—'}</span>
      <span className="tob-size">{level ? `x${level.size.toLocaleString()}` : ''}</span>
    </div>
  )
}

export function TopOfBook({ bid, ask }: { bid?: BookLevel; ask?: BookLevel }) {
  const top = topOfBook(bid, ask)
  const warning = top && top.quality !== 'normal' ? WARNINGS[top.quality] : null

  return (
    <div className="top-of-book" aria-label="Top of book">
      <Side label="Bid" level={bid} />
      <div
        className={`tob-cell tob-mid${warning ? ` ${top?.quality}` : ''}`}
        title={warning?.title}
      >
        <span className="tob-label">Midpoint</span>
        <span className="tob-price">{warning ? warning.text : (top?.midpoint ?? '—')}</span>
        <span className="tob-size">
          {warning ? warning.note : top ? `Spread ${top.spread}` : ''}
        </span>
      </div>
      <Side label="Ask" level={ask} />
    </div>
  )
}
