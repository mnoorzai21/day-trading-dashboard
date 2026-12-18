import { useState } from 'react'
import { ALERT_KINDS, type Alert } from '../api/alerts'
import type { NewsFeed, NewsItem } from '../api/news'
import type { AlertsState } from '../hooks/useAlerts'
import { useNews } from '../hooks/useNews'
import { formatNewsTime } from '../lib/format'

type Tab = 'symbol' | 'market' | 'alerts'

const STATUS_LABELS: Record<string, string> = {
  streaming: 'Live',
  polling: 'Polling every 30 s',
  catching_up: 'Catching up…',
  idle: 'Off',
  error: 'Error',
}

// The tag at the end of each alert line
const KIND_TAGS: Record<Alert['kind'], string> = {
  five_pillars: '⭐ 5 Pillars',
  early_mover: '🟢 Early mover',
  momentum: '🚀 Momentum',
}

interface NewsPanelProps {
  symbol: string // the chart's symbol
  onSelect?: (symbol: string) => void // chart a symbol from its badge
  alerts?: AlertsState // adds the Alerts tab
}

export function NewsPanel({ symbol, onSelect, alerts }: NewsPanelProps) {
  const [tab, setTab] = useState<Tab>('symbol')
  const { feed, offline } = useNews(tab === 'symbol' ? symbol : null)

  function open(next: Tab) {
    setTab(next)
    if (next === 'alerts') alerts?.markSeen()
  }

  return (
    <div className="news">
      <div className="news-toolbar" role="tablist" aria-label="News">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'symbol'}
          onClick={() => open('symbol')}
        >
          {symbol}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'market'}
          onClick={() => open('market')}
        >
          Market
        </button>
        {alerts && (
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'alerts'}
            onClick={() => open('alerts')}
          >
            Alerts{alerts.unseen > 0 && tab !== 'alerts' ? ` (${alerts.unseen})` : ''}
          </button>
        )}
        {tab !== 'alerts' && <NewsStatusLabel feed={feed} offline={offline} />}
      </div>
      {tab === 'alerts' && alerts ? (
        <AlertList state={alerts} onSelect={onSelect} />
      ) : (
        <NewsList feed={feed} offline={offline} tab={tab} symbol={symbol} onSelect={onSelect} />
      )}
    </div>
  )
}

function NewsStatusLabel({ feed, offline }: { feed: NewsFeed | null; offline: boolean }) {
  if (offline) return <span className="news-status error">Offline</span>
  if (!feed) return null
  return (
    <span className={`news-status ${feed.status}`} title={feed.error ?? undefined}>
      {STATUS_LABELS[feed.status] ?? feed.status}
    </span>
  )
}

interface NewsListProps extends Pick<NewsPanelProps, 'onSelect'> {
  feed: NewsFeed | null
  offline: boolean
  tab: Tab
  symbol: string
}

function NewsList({ feed, offline, tab, symbol, onSelect }: NewsListProps) {
  if (!feed) {
    return <p className="news-note">{offline ? 'News offline.' : 'Loading news…'}</p>
  }
  if (feed.items.length === 0) {
    const empty = tab === 'symbol' ? `No news for ${symbol} in the last 3 days.` : 'No news yet.'
    return <p className="news-note">{empty}</p>
  }
  return (
    <ul className="news-list">
      {feed.items.map((item) => (
        <NewsRow key={item.id} item={item} onSelect={onSelect} />
      ))}
    </ul>
  )
}

function SymbolBadge({ symbol, onSelect }: { symbol: string; onSelect?: (s: string) => void }) {
  return (
    <button
      type="button"
      className="news-symbol"
      title={`Chart ${symbol}`}
      onClick={() => onSelect?.(symbol)}
    >
      {symbol}
    </button>
  )
}

function NewsRow({ item, onSelect }: { item: NewsItem; onSelect?: (symbol: string) => void }) {
  return (
    <li className="news-item">
      <time className="news-time" dateTime={item.created_at}>
        {formatNewsTime(item.created_at)}
      </time>
      <span className="news-symbols">
        {item.symbols.slice(0, 3).map((s) => (
          <SymbolBadge key={s} symbol={s} onSelect={onSelect} />
        ))}
      </span>
      {item.url ? (
        <a className="news-headline" href={item.url} target="_blank" rel="noreferrer noopener">
          {item.headline}
        </a>
      ) : (
        <span className="news-headline">{item.headline}</span>
      )}
      <span className="news-source">
        {item.catalyst && item.catalyst !== 'Other' && (
          <span className={`catalyst ${item.catalyst_tone ?? 'neutral'}`}>{item.catalyst}</span>
        )}
        {item.source}
      </span>
    </li>
  )
}

function AlertList({
  state,
  onSelect,
}: {
  state: AlertsState
  onSelect?: (symbol: string) => void
}) {
  return (
    <>
      <EnableAlerts state={state} />
      <div className="alert-kinds">
        <span>Alert me for:</span>
        {ALERT_KINDS.map(({ kind, label }) => (
          <label key={kind}>
            <input
              type="checkbox"
              checked={state.kinds[kind]}
              onChange={() => state.toggle(kind)}
            />
            {label}
          </label>
        ))}
      </div>
      {state.alerts.length === 0 ? (
        <p className="news-note">
          No alerts yet. They appear when a stock passes all 5 Pillars with positive news from the
          last hour, first enters Early movers with today's news, or spikes in Momentum spikes.
        </p>
      ) : (
        <ul className="news-list">
          {state.alerts.map((alert) => (
            <AlertRow key={alert.id} alert={alert} onSelect={onSelect} />
          ))}
        </ul>
      )}
    </>
  )
}

function EnableAlerts({ state }: { state: AlertsState }) {
  if (state.permission === 'granted') {
    return (
      <button type="button" className="alerts-enable" onClick={() => state.test()}>
        Send a test alert
      </button>
    )
  }
  if (state.permission === 'unsupported') {
    return <p className="news-note">Desktop notifications aren&apos;t available in this browser.</p>
  }
  if (state.permission === 'denied') {
    return (
      <p className="news-note">
        Notifications are blocked. Allow them for this site in the browser&apos;s settings.
      </p>
    )
  }
  return (
    <button type="button" className="alerts-enable" onClick={() => void state.enable()}>
      Enable alerts (sound + desktop notifications)
    </button>
  )
}

function AlertRow({ alert, onSelect }: { alert: Alert; onSelect?: (symbol: string) => void }) {
  return (
    <li className="news-item">
      <time className="news-time" dateTime={alert.created_at}>
        {formatNewsTime(alert.created_at)}
      </time>
      <span className="news-symbols">
        <SymbolBadge symbol={alert.symbol} onSelect={onSelect} />
      </span>
      <span className="news-headline" title={alert.body}>
        <strong>{alert.title}</strong> {alert.body}
      </span>
      <span className={`alert-kind ${alert.kind}`}>{KIND_TAGS[alert.kind]}</span>
    </li>
  )
}
