import { useState, type FormEvent } from 'react'
import type { Session } from '../api/live'
import type { LiveStatus } from '../hooks/useLiveMetrics'
import type { MarketClockState } from '../hooks/useMarketClock'
import {
  formatPercent,
  formatPrice,
  formatRatio,
  formatSession,
  formatShortDate,
  formatVolume,
  trendClass,
} from '../lib/format'
import { formatQuiet, isStale, quoteAge } from '../lib/staleness'
import type { LiveRow, LiveRows } from '../live/rows'
import './Watchlist.css'

type Change = (symbol: string) => Promise<boolean>

function RemoveButton({ symbol, onRemove }: { symbol: string; onRemove: Change }) {
  return (
    <td className="watchlist-remove-cell">
      <button
        type="button"
        className="watchlist-remove"
        aria-label={`Remove ${symbol}`}
        title={`Remove ${symbol} from the watchlist`}
        onClick={() => void onRemove(symbol)}
      >
        ✕
      </button>
    </td>
  )
}

/**
 * The current session, or a warning: "⏸ Halted" (the broker says so, shown at once), or
 * "⏸ 3h 40m" when this symbol's quotes stopped (halted, or not trading in this session).
 */
function SessionCell({
  session,
  age,
  stale,
  halted,
}: {
  session: Session
  age: number | null
  stale: boolean
  halted: boolean
}) {
  if (halted) {
    return (
      <td className="session-halted" title="Trading in this stock is halted.">
        ⏸ Halted
      </td>
    )
  }
  if (stale && age !== null) {
    return (
      <td
        className="session-stale"
        title={`No new quotes for ${formatQuiet(age)}. The stock may be halted, or not trading in this session.`}
      >
        ⏸ {formatQuiet(age)}
      </td>
    )
  }
  return <td>{formatSession(session)}</td>
}

function WatchlistRow({
  row,
  market,
  onRemove,
}: {
  row: LiveRow
  market?: MarketClockState
  onRemove?: Change
}) {
  const m = row.metrics
  const flash = row.direction ? `flash-${row.direction}` : ''
  // Before today's regular session (overnight, pre-market), VWAP/HOD/LOD are the previous day's
  const carried = m.levels_from ? 'carried' : ''
  const carriedTitle = m.levels_from
    ? `From ${formatShortDate(m.levels_from)} (today's regular session hasn't opened yet)`
    : undefined
  // The metrics carry the session of their last quote; the clock says what session it is now
  const session = market?.session ?? m.session
  const age = market ? quoteAge(m.updated_at, market.now) : null
  const stale = isStale(age, market?.session ?? null)
  const halted = m.halted === true

  return (
    <tr className={halted || stale ? 'stale' : undefined}>
      <th scope="row">{m.symbol}</th>
      {/* A new key on each price change restarts the flash animation */}
      <td key={row.tick} className={`num ${flash}`}>
        {formatPrice(m.last)}
      </td>
      <td className={`num ${trendClass(m.change_pct)}`}>{formatPercent(m.change_pct)}</td>
      <td className={`num ${carried}`} title={carriedTitle}>
        {formatPrice(m.vwap)}
      </td>
      <td className={`num ${trendClass(m.vwap_distance_pct)} ${carried}`} title={carriedTitle}>
        {formatPercent(m.vwap_distance_pct)}
      </td>
      <td className={`num ${carried}`} title={carriedTitle}>
        {formatPrice(m.high)}
      </td>
      <td className={`num ${carried}`} title={carriedTitle}>
        {formatPrice(m.low)}
      </td>
      <td className="num">{formatRatio(m.rvol)}</td>
      <td className="num">{formatVolume(m.session_volume)}</td>
      <SessionCell session={session} age={age} stale={stale} halted={halted} />
      {onRemove && <RemoveButton symbol={m.symbol} onRemove={onRemove} />}
    </tr>
  )
}

/** A symbol just added, before its first quote arrives. */
function PendingRow({ symbol, onRemove }: { symbol: string; onRemove?: Change }) {
  return (
    <tr className="pending">
      <th scope="row">{symbol}</th>
      <td colSpan={9}>Waiting for the first quote…</td>
      {onRemove && <RemoveButton symbol={symbol} onRemove={onRemove} />}
    </tr>
  )
}

function AddSymbol({ onAdd, busy, error }: { onAdd: Change; busy: boolean; error: string | null }) {
  const [text, setText] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const symbol = text.trim()
    if (symbol && (await onAdd(symbol))) setText('') // keep the text if it failed, to fix it
  }

  return (
    <form className="watchlist-add" onSubmit={(event) => void submit(event)}>
      <input
        aria-label="Add a symbol"
        placeholder="Add symbol"
        value={text}
        maxLength={13}
        spellCheck={false}
        autoComplete="off"
        onChange={(event) => setText(event.target.value.toUpperCase())}
      />
      <button type="submit" disabled={busy || text.trim() === ''}>
        Add
      </button>
      {error && (
        <span className="watchlist-error" role="alert">
          {error}
        </span>
      )}
    </form>
  )
}

interface WatchlistProps {
  rows: LiveRows
  status: LiveStatus
  symbols?: string[] | null // the watchlist's symbols, if known; null = not loaded yet
  market?: MarketClockState // the session right now, to show it and spot stale quotes
  onAdd?: Change // editing shows only when these are given
  onRemove?: Change
  busy?: boolean
  error?: string | null
}

export function Watchlist({
  rows,
  status,
  symbols = null,
  market,
  onAdd,
  onRemove,
  busy = false,
  error = null,
}: WatchlistProps) {
  const list = Object.values(rows).sort((a, b) => a.metrics.symbol.localeCompare(b.metrics.symbol))
  const pending = (symbols ?? []).filter((symbol) => !(symbol in rows)).sort()
  const form = onAdd ? <AddSymbol onAdd={onAdd} busy={busy} error={error} /> : null

  if (list.length === 0 && pending.length === 0) {
    const message =
      status !== 'open'
        ? 'Connecting to live data…'
        : onAdd && symbols?.length === 0
          ? 'Your watchlist is empty: add a symbol above.'
          : 'Waiting for live data…'
    return (
      <>
        {form}
        <p>{message}</p>
      </>
    )
  }

  return (
    <>
      {form}
      <table className="watchlist">
        <thead>
          <tr>
            <th scope="col">Symbol</th>
            <th scope="col">Last</th>
            <th scope="col">Chg%</th>
            <th scope="col">VWAP</th>
            <th scope="col">vs VWAP</th>
            <th scope="col">HOD</th>
            <th scope="col">LOD</th>
            <th scope="col">RVol</th>
            <th scope="col">Sess Vol</th>
            <th scope="col">Session</th>
            {onRemove && (
              <th scope="col">
                <span className="visually-hidden">Remove</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {list.map((row) => (
            <WatchlistRow key={row.metrics.symbol} row={row} market={market} onRemove={onRemove} />
          ))}
          {pending.map((symbol) => (
            <PendingRow key={symbol} symbol={symbol} onRemove={onRemove} />
          ))}
        </tbody>
      </table>
    </>
  )
}
