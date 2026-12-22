import type { FeedState } from '../api/liveStatus'
import type { HealthState } from '../hooks/useHealth'
import type { LiveStatus } from '../hooks/useLiveMetrics'
import { RENEW_HINT, formatLeft, loginState } from '../lib/schwabLogin'

type Tone = 'ok' | 'warn' | 'error' | 'idle'

function Badge({ tone, label, title }: { tone: Tone; label: string; title?: string }) {
  return (
    <span className="badge" title={title}>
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

/** The backend ↔ broker stream. Nothing while streaming; a warning otherwise. */
function FeedBadge({ feed }: { feed?: FeedState | null }) {
  if (!feed || feed.status === 'streaming') return null
  const reason = feed.error ?? undefined
  switch (feed.status) {
    case 'starting':
      return <Badge tone="idle" label="Feed starting…" />
    case 'reconnecting':
      return <Badge tone="warn" label="Feed reconnecting…" title={reason} />
    case 'error':
      return <Badge tone="error" label="Feed error" title={reason} />
    case 'stopped':
      return <Badge tone="idle" label="Feed off" title="The live feed isn't running." />
  }
}

/** The weekly Schwab login: green, amber in its last day, red once expired or missing. */
function SchwabBadge({ loggedIn, expiresAt }: { loggedIn: boolean; expiresAt?: string | null }) {
  if (!loggedIn || !expiresAt) {
    return <Badge tone="error" label="Schwab login needed" title={RENEW_HINT} />
  }
  const { tone, left } = loginState(expiresAt)
  if (tone === 'error') {
    return <Badge tone="error" label="Schwab login expired" title={RENEW_HINT} />
  }
  if (tone === 'warn') {
    return (
      <Badge
        tone="warn"
        label={`Schwab expires in ${formatLeft(left)}`}
        title={`Expires ${formatLocal(expiresAt)}. ${RENEW_HINT}`}
      />
    )
  }
  return <Badge tone="ok" label={`Schwab until ${formatLocal(expiresAt)}`} />
}

export function StatusBar({
  health,
  live,
  feed,
}: {
  health: HealthState
  live?: LiveStatus
  feed?: FeedState | null
}) {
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
      <FeedBadge feed={feed} />
      {status === 'ok' ? (
        <Badge tone="ok" label="API online" />
      ) : (
        <Badge tone="warn" label="API degraded" />
      )}
      <SchwabBadge loggedIn={schwab.logged_in} expiresAt={schwab.expires_at} />
    </div>
  )
}
