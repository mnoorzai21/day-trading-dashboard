// Dilution filings: how long ago a company filed to sell new shares.

const DAY_MS = 86_400_000

/** Whole days from a filing date ("2026-12-07") to `now`, by the local calendar; null if invalid. */
export function daysSince(filed: string, now: Date = new Date()): number | null {
  const filedDay = new Date(`${filed}T00:00:00`) // no offset: read as local midnight
  if (Number.isNaN(filedDay.getTime())) return null
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.max(0, Math.round((today.getTime() - filedDay.getTime()) / DAY_MS))
}

/** "S-3 filed 12d ago (2026-12-07): the company may sell new shares" */
export function dilutionTitle(form: string, filed: string, now: Date = new Date()): string {
  const days = daysSince(filed, now)
  const when = days === null ? '' : days === 0 ? ' today' : ` ${days}d ago`
  return `${form} filed${when} (${filed}): the company may sell new shares`
}
