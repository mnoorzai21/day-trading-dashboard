import type { HealthState } from '../hooks/useHealth'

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

export function StatusBar({ health }: { health: HealthState }) {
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
      </div>
    )
  }

  const { status, schwab } = health.data
  return (
    <div className="status-bar" role="status">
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
