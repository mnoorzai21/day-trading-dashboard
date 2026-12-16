import type { LiveStatus } from '../hooks/useLiveMetrics'
import {
  formatPercent,
  formatPrice,
  formatRatio,
  formatSession,
  formatShortDate,
  formatVolume,
  trendClass,
} from '../lib/format'
import type { LiveRow, LiveRows } from '../live/rows'

function WatchlistRow({ row }: { row: LiveRow }) {
  const m = row.metrics
  const flash = row.direction ? `flash-${row.direction}` : ''
  // Before today's regular session (overnight, pre-market), VWAP/HOD/LOD are the previous day's
  const carried = m.levels_from ? 'carried' : ''
  const carriedTitle = m.levels_from
    ? `From ${formatShortDate(m.levels_from)} (today's regular session hasn't opened yet)`
    : undefined

  return (
    <tr>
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
      <td>{formatSession(m.session)}</td>
    </tr>
  )
}

export function Watchlist({ rows, status }: { rows: LiveRows; status: LiveStatus }) {
  const list = Object.values(rows).sort((a, b) => a.metrics.symbol.localeCompare(b.metrics.symbol))

  if (list.length === 0) {
    return <p>{status === 'open' ? 'Waiting for live data…' : 'Connecting to live data…'}</p>
  }

  return (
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
        </tr>
      </thead>
      <tbody>
        {list.map((row) => (
          <WatchlistRow key={row.metrics.symbol} row={row} />
        ))}
      </tbody>
    </table>
  )
}
