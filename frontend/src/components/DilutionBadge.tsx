import type { ScannerRow } from '../api/scanner'
import { dilutionTitle } from '../lib/dilution'
import './DilutionBadge.css'

/** 🔻 when the stock filed to sell new shares recently; links to the filing on sec.gov. */
export function DilutionBadge({ row, now }: { row: ScannerRow; now?: Date }) {
  if (!row.dilution_form || !row.dilution_filed) return null
  const title = dilutionTitle(row.dilution_form, row.dilution_filed, now)
  if (!row.dilution_url) {
    return (
      <span className="dilution-tag" title={title} aria-label={title}>
        🔻
      </span>
    )
  }
  return (
    <a
      className="dilution-tag"
      href={row.dilution_url}
      target="_blank"
      rel="noreferrer"
      title={`${title} · click to open the filing`}
      aria-label={title}
      onClick={(event) => event.stopPropagation()} // opening the filing isn't charting
    >
      🔻
    </a>
  )
}
