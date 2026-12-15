import { useState } from 'react'
import type { ScannerSnapshot } from '../api/scanner'
import { useScanner, useScannerPresets } from '../hooks/useScanner'
import { formatChange, formatRvol, formatVolume } from '../lib/scanner'

const DEFAULT_PRESET = 'five-pillars'
const STORAGE_KEY = 'scanner:preset'

function loadPreset(): string {
  try {
    return localStorage.getItem(STORAGE_KEY) ?? DEFAULT_PRESET
  } catch {
    return DEFAULT_PRESET
  }
}

function savePreset(id: string) {
  try {
    localStorage.setItem(STORAGE_KEY, id)
  } catch {
    // storage blocked: the choice lasts for this visit only
  }
}

interface ScannerProps {
  selected?: string // the chart's symbol, highlighted when it's in the list
  onSelect?: (symbol: string) => void
}

export function Scanner({ selected, onSelect }: ScannerProps) {
  const [chosen, setChosen] = useState(loadPreset)
  const presets = useScannerPresets()
  // A saved preset that no longer exists falls back to the default
  const known = presets.length === 0 || presets.some((p) => p.id === chosen)
  const preset = known ? chosen : DEFAULT_PRESET
  const { snapshot, offline } = useScanner(preset)
  const description = presets.find((p) => p.id === preset)?.description

  function choose(id: string) {
    setChosen(id)
    savePreset(id)
  }

  return (
    <div className="scanner">
      {presets.length > 0 && (
        <div className="scanner-toolbar">
          <select
            aria-label="Scanner preset"
            value={preset}
            onChange={(event) => choose(event.target.value)}
          >
            {presets.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          {description && <span className="scanner-note">{description}</span>}
        </div>
      )}
      <ScannerBody snapshot={snapshot} offline={offline} selected={selected} onSelect={onSelect} />
    </div>
  )
}

interface ScannerBodyProps extends ScannerProps {
  snapshot: ScannerSnapshot | null
  offline: boolean
}

function ScannerBody({ snapshot, offline, selected, onSelect }: ScannerBodyProps) {
  if (!snapshot) {
    return <p className="scanner-note">{offline ? 'Scanner offline.' : 'Loading scanner…'}</p>
  }
  if (snapshot.status === 'idle') {
    return <p className="scanner-note">Scanner is off (live feed disabled).</p>
  }

  const { rows, scanned, status } = snapshot
  return (
    <>
      <p className="scanner-note">
        {rows.length} {rows.length === 1 ? 'match' : 'matches'} · {scanned.toLocaleString('en-US')}{' '}
        scanned
        {status === 'error' && ' · error, retrying'}
        {offline && ' · offline'}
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
              <th title="Change over the last 5 minutes">5m</th>
              <th>Float</th>
              <th>Country</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={row.symbol}
                className={row.symbol === selected ? 'scanner-row selected' : 'scanner-row'}
                onClick={() => onSelect?.(row.symbol)}
              >
                <td className="scanner-symbol">
                  <button type="button" className="scanner-pick" title={`Chart ${row.symbol}`}>
                    {row.symbol}
                  </button>
                </td>
                <td>{row.last}</td>
                <td className="scanner-up">{formatChange(row.change_pct)}</td>
                <td>{formatVolume(row.volume)}</td>
                <td>{formatRvol(row.rvol)}</td>
                <td>{row.change_5m_pct ? formatChange(row.change_5m_pct) : '—'}</td>
                <td>
                  {typeof row.float_shares === 'number' ? (
                    formatVolume(row.float_shares)
                  ) : (
                    <span className="scanner-unknown" title="Float unknown: check it yourself">
                      ?
                    </span>
                  )}
                </td>
                <td className="scanner-country">
                  {row.country ? (
                    <>
                      {row.country_code && <span className="country-code">{row.country_code}</span>}
                      {row.country}
                    </>
                  ) : (
                    '—'
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
