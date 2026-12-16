import { useState } from 'react'
import type { ScannerRow, ScannerSnapshot } from '../api/scanner'
import { useScanner, useScannerPresets } from '../hooks/useScanner'
import { formatAge, formatChange, formatRvol, formatVolume } from '../lib/scanner'

const DEFAULT_PRESET = 'five-pillars'
const EARLY_MOVERS = 'early-movers' // 5-minute rule, and news in two tiers (today / older)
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
      <ScannerBody
        snapshot={snapshot}
        offline={offline}
        selected={selected}
        onSelect={onSelect}
        earlyMovers={preset === EARLY_MOVERS}
      />
    </div>
  )
}

interface ScannerBodyProps extends ScannerProps {
  snapshot: ScannerSnapshot | null
  offline: boolean
  earlyMovers: boolean // adds the 5m column and splits the rows into news tiers
}

function ScannerBody({ snapshot, offline, selected, onSelect, earlyMovers }: ScannerBodyProps) {
  if (!snapshot) {
    return <p className="scanner-note">{offline ? 'Scanner offline.' : 'Loading scanner…'}</p>
  }
  if (snapshot.status === 'idle') {
    return <p className="scanner-note">Scanner is off (live feed disabled).</p>
  }

  const { rows, scanned, status } = snapshot
  const nearMisses = snapshot.near_misses ?? []
  // Early movers: today's news on top, then stocks still running on 1-3 day old news
  const fresh = earlyMovers ? rows.filter((row) => row.fresh_news) : rows
  const older = earlyMovers ? rows.filter((row) => !row.fresh_news) : []
  const columns = earlyMovers ? 8 : 7
  const rowProps = { selected, onSelect, showMomentum: earlyMovers }

  return (
    <>
      <p className="scanner-note">
        {rows.length} {rows.length === 1 ? 'match' : 'matches'}
        {nearMisses.length > 0 && ` · ${nearMisses.length} near`}
        {' · '}
        {scanned.toLocaleString('en-US')} scanned
        {status === 'error' && ' · error, retrying'}
        {offline && ' · offline'}
      </p>
      {rows.length === 0 && nearMisses.length === 0 ? (
        <p className="scanner-note">No stocks match right now.</p>
      ) : (
        <table className="scanner-table">
          <thead>
            <tr>
              <th title="Symbol and headquarters country">Symbol</th>
              <th>Last</th>
              <th>Chg%</th>
              <th>Volume</th>
              <th>RVol</th>
              {earlyMovers && <th title="Change over the last 5 minutes">5m</th>}
              <th>Float</th>
              <th title="Age of the newest article (hover for the headline)">News</th>
            </tr>
          </thead>
          <tbody>
            {fresh.map((row) => (
              <Row key={row.symbol} row={row} {...rowProps} />
            ))}
            {older.length > 0 && (
              <Divider columns={columns} label="Still running on older news (1–3 days)" />
            )}
            {older.map((row) => (
              <Row key={row.symbol} row={row} {...rowProps} />
            ))}
            {nearMisses.length > 0 && (
              <Divider columns={columns} label="Near misses: 4 of 5 pillars" />
            )}
            {nearMisses.map((row) => (
              <Row key={`near-${row.symbol}`} row={row} {...rowProps} />
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}

function Divider({ columns, label }: { columns: number; label: string }) {
  return (
    <tr className="scanner-tier">
      <td colSpan={columns}>{label}</td>
    </tr>
  )
}

interface RowProps extends ScannerProps {
  row: ScannerRow
  showMomentum: boolean
}

function Row({ row, selected, onSelect, showMomentum }: RowProps) {
  return (
    <tr
      className={row.symbol === selected ? 'scanner-row selected' : 'scanner-row'}
      onClick={() => onSelect?.(row.symbol)}
    >
      <td className="scanner-symbol">
        <button type="button" className="scanner-pick" title={`Chart ${row.symbol}`}>
          {row.symbol}
        </button>
        <Country row={row} />
        {row.miss && (
          <span className="miss-tag" title={row.miss_detail ?? row.miss}>
            {row.miss}
          </span>
        )}
      </td>
      <td>{row.last}</td>
      <td className="scanner-up">{formatChange(row.change_pct)}</td>
      <td>{formatVolume(row.volume)}</td>
      <td>{formatRvol(row.rvol)}</td>
      {showMomentum && <td>{row.change_5m_pct ? formatChange(row.change_5m_pct) : '—'}</td>}
      <td>
        {typeof row.float_shares === 'number' ? (
          formatVolume(row.float_shares)
        ) : (
          <span className="scanner-unknown" title="Float unknown: check it yourself">
            ?
          </span>
        )}
      </td>
      <td>
        <News row={row} />
      </td>
    </tr>
  )
}

/** Next to the symbol: the code badge (full name on hover), a short name, or nothing yet. */
function Country({ row }: { row: ScannerRow }) {
  if (!row.country) return null
  if (row.country_code) {
    return (
      <span className="country-code" title={row.country}>
        {row.country_code}
      </span>
    )
  }
  return (
    <span className="country-name" title={row.country}>
      {row.country}
    </span>
  )
}

/** The newest article's age: green today, amber older, red with ⚠ when the news is negative.
 *  Hover for the catalyst, headline and source. */
function News({ row }: { row: ScannerRow }) {
  if (!row.news_at) return <>—</>
  const source = row.news_source ? ` (${row.news_source})` : ''
  const catalyst = row.catalyst && row.catalyst !== 'Other' ? `[${row.catalyst}] ` : ''
  const negative = row.catalyst_tone === 'negative'
  const tone = negative ? 'negative' : row.fresh_news ? 'fresh' : ''
  return (
    <span className={`news-age ${tone}`} title={`${catalyst}${row.headline ?? 'News'}${source}`}>
      {negative && '⚠ '}
      {formatAge(row.news_at)}
    </span>
  )
}
