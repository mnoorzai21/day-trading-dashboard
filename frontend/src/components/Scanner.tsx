import { useScanner } from '../hooks/useScanner'
import { formatChange, formatRvol, formatVolume } from '../lib/scanner'

export function Scanner() {
  const { snapshot, offline } = useScanner()

  if (!snapshot) {
    return <p className="scanner-note">{offline ? 'Scanner offline.' : 'Loading scanner…'}</p>
  }
  if (snapshot.status === 'idle') {
    return <p className="scanner-note">Scanner is off (live feed disabled).</p>
  }

  const { rows, scanned, status } = snapshot
  return (
    <div className="scanner">
      <p className="scanner-note">
        {rows.length} {rows.length === 1 ? 'match' : 'matches'} · {scanned.toLocaleString('en-US')}{' '}
        scanned
        {status === 'error' && ' · error, retrying'}
        {offline && ' · offline'} · Float and news in Phase 5
      </p>
      {rows.length === 0 ? (
        <p className="scanner-note">No stocks match right now.</p>
      ) : (
        <table className="scanner-table">
          <thead>
            <tr>
              <th>Symbol</th>
              <th>Last</th>
              <th>Chg%</th>
              <th>Volume</th>
              <th>RVol</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.symbol}>
                <td className="scanner-symbol">{row.symbol}</td>
                <td>{row.last}</td>
                <td className="scanner-up">{formatChange(row.change_pct)}</td>
                <td>{formatVolume(row.volume)}</td>
                <td>{formatRvol(row.rvol)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
