import type { HealthState } from '../hooks/useHealth'
import type { LiveStatus } from '../hooks/useLiveMetrics'

type Tone = 'ok' | 'warn' | 'error' | 'idle'

function Badge({ tone, label }: { tone: Tone; label: string }) {
  return (
    <span className="badge">
      <span className={`dot ${tone}`} aria-hidden="true" />
      {label}
    </span>
  )
}

/** Shows the time in this computer's time zone, e.g. "Tue, Dec 15, 11:01 AM". */
function formatLocal(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

const LIVE_BADGES: Record<LiveStatus, { tone: Tone; label: string }> = {
  connecting: { tone: 'idle', label: 'Live: connecting…' },
  open: { tone: 'ok', label: 'Live' },
  reconnecting: { tone: 'warn', label: 'Live: reconnecting…' },
}

export function StatusBar({ health, live }: { health: HealthState; live?: LiveStatus }) {
  const liveBadge = live ? <Badge {...LIVE_BADGES[live]} /> : null

  if (health.kind === 'loading') {
    return (
      <div className="status-bar" role="status">
        <Badge tone="idle" label="Connecting…" />
      </div>
    )
  }

  if (health.kind === 'error') {
    return (
      <div className="status-bar" role="status">
        <Badge tone="error" label="API offline" />
        {liveBadge}
      </div>
    )
  }

  const { status, schwab } = health.data
  return (
    <div className="status-bar" role="status">
      {liveBadge}
      {status === 'ok' ? (
        <Badge tone="ok" label="API online" />
      ) : (
        <Badge tone="warn" label="API degraded" />
      )}
      {schwab.logged_in && schwab.expires_at ? (
        <Badge tone="ok" label={`Schwab until ${formatLocal(schwab.expires_at)}`} />
      ) : (
        <Badge tone="error" label="Schwab login needed" />
      )}
    </div>
  )
}
