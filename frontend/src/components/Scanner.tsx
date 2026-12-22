import { useState } from 'react'
import type { ScannerRow, ScannerSnapshot } from '../api/scanner'
import { useScanner, useScannerPresets } from '../hooks/useScanner'
import { formatAge, formatChange, formatRvol, formatVolume } from '../lib/scanner'
import { formatTick } from '../lib/format'
import { DilutionBadge } from './DilutionBadge'
import './ScannerWatch.css'
import './ScannerNew.css'

const DEFAULT_PRESET = 'five-pillars'
const EARLY_MOVERS = 'early-movers' // 5-minute rule, and news in two tiers (today / older)
const MOMENTUM_SPIKES = 'momentum-spikes' // the last 5 minutes instead of the whole day
const STORAGE_KEY = 'scanner:preset'

/**
 * Which columns a preset needs:
 * - standard: volume and RVol for the whole day
 * - early: adds the 5-minute change, and splits rows by news age
 * - momentum: the last 5 minutes' change, volume and RVol replace the whole day's
 */
type Mode = 'standard' | 'early' | 'momentum'

function modeOf(preset: string): Mode {
  if (preset === EARLY_MOVERS) return 'early'
  if (preset === MOMENTUM_SPIKES) return 'momentum'
  return 'standard'
}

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
  watched?: string[] | null // the watchlist's symbols: they show ✓ instead of +
  onWatch?: (symbol: string) => Promise<boolean> // adds a "+" to each row
}

export function Scanner({ selected, onSelect, watched, onWatch }: ScannerProps) {
  const [chosen, setChosen] = useState(loadPreset)
  const presets = useScannerPresets()
  // A saved preset that no longer exists falls back to the default
  const known = presets.length === 0 || presets.some((p) => p.id === chosen)
  const preset = known ? chosen : DEFAULT_PRESET
  const { snapshot, offline, fresh } = useScanner(preset)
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
        watched={watched}
        onWatch={onWatch}
        mode={modeOf(preset)}
        fresh={fresh}
      />
    </div>
  )
}

interface ScannerBodyProps extends ScannerProps {
  snapshot: ScannerSnapshot | null
  offline: boolean
  mode: Mode
  fresh: ReadonlySet<string>
}

function ScannerBody({
  snapshot,
  offline,
  selected,
  onSelect,
  watched,
  onWatch,
  mode,
  fresh,
}: ScannerBodyProps) {
  if (!snapshot) {
    return <p className="scanner-note">{offline ? 'Scanner offline.' : 'Loading scanner…'}</p>
  }
  if (snapshot.status === 'idle') {
    return <p className="scanner-note">Scanner is off (live feed disabled).</p>
  }

  const { rows, scanned, status } = snapshot
  const nearMisses = snapshot.near_misses ?? []
  const early = mode === 'early'
  // Early movers: today's news on top, then stocks still running on 1-3 day old news
  const freshNews = early ? rows.filter((row) => row.fresh_news) : rows
  const older = early ? rows.filter((row) => !row.fresh_news) : []
  const columns = mode === 'standard' ? 7 : 8
  const rowProps = { selected, onSelect, watched, onWatch, mode, fresh }

  return (
    <>
      <p className="scanner-note">
        {rows.length} {rows.length === 1 ? 'match' : 'matches'}
        {fresh.size > 0 && ` · ${fresh.size} new`}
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
              <th title="Symbol, headquarters country, and 🔻 for a recent dilution filing">
                Symbol
              </th>
              <th>Last</th>
              <th>Chg%</th>
              {mode === 'momentum' ? (
                <>
                  <th title="Change over the last 5 minutes">5m</th>
                  <th title="Shares traded in the last 5 minutes">5m Vol</th>
                  <th title="The last 5 minutes' volume vs. a normal 5 minutes for this stock">
                    5m RVol
                  </th>
                </>
              ) : (
                <>
                  <th>Volume</th>
                  <th>RVol</th>
                  {early && <th title="Change over the last 5 minutes">5m</th>}
                </>
              )}
              <th>Float</th>
              <th title="Age of the newest article (hover for the headline)">News</th>
            </tr>
          </thead>
          <tbody>
            {freshNews.map((row) => (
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

function fiveMinuteChange(value: string | null | undefined): string {
  return value ? formatChange(value) : '—'
}

interface RowProps extends ScannerProps {
  row: ScannerRow
  mode: Mode
  fresh: ReadonlySet<string>
}

function Row({ row, selected, onSelect, watched, onWatch, mode, fresh }: RowProps) {
  const isNew = fresh.has(row.symbol)
  const classes = ['scanner-row']
  if (row.symbol === selected) classes.push('selected')
  if (isNew) classes.push('new')
  return (
    <tr className={classes.join(' ')} onClick={() => onSelect?.(row.symbol)}>
      <td className="scanner-symbol">
        <button type="button" className="scanner-pick" title={`Chart ${row.symbol}`}>
          {row.symbol}
        </button>
        {isNew && (
          <span className="new-tag" title="Just entered this list">
            NEW
          </span>
        )}
        <WatchButton symbol={row.symbol} watched={watched} onWatch={onWatch} />
        <Country row={row} />
        <DilutionBadge row={row} />
        {row.miss && (
          <span className="miss-tag" title={row.miss_detail ?? row.miss}>
            {row.miss}
          </span>
        )}
      </td>
      <td>{formatTick(row.last)}</td>
      <td className="scanner-up">{formatChange(row.change_pct)}</td>
      {mode === 'momentum' ? (
        <>
          <td className="scanner-up">{fiveMinuteChange(row.change_5m_pct)}</td>
          <td>{typeof row.volume_5m === 'number' ? formatVolume(row.volume_5m) : '—'}</td>
          <td>{formatRvol(row.rvol_5m ?? null)}</td>
        </>
      ) : (
        <>
          <td>{formatVolume(row.volume)}</td>
          <td>{formatRvol(row.rvol)}</td>
          {mode === 'early' && <td>{fiveMinuteChange(row.change_5m_pct)}</td>}
        </>
      )}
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

/** "+" adds the row's stock to the watchlist; "✓" when it's already there. */
function WatchButton({
  symbol,
  watched,
  onWatch,
}: {
  symbol: string
  watched?: string[] | null
  onWatch?: (symbol: string) => Promise<boolean>
}) {
  if (!onWatch) return null
  if (watched?.includes(symbol)) {
    return (
      <span className="scanner-watched" title={`${symbol} is on your watchlist`}>
        ✓
      </span>
    )
  }
  return (
    <button
      type="button"
      className="scanner-watch"
      aria-label={`Add ${symbol} to the watchlist`}
      title={`Add ${symbol} to the watchlist`}
      onClick={(event) => {
        event.stopPropagation() // adding isn't charting: the row's click stays out of it
        void onWatch(symbol)
      }}
    >
      +
    </button>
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
