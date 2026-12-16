import { useState } from 'react'
import type { NewsFeed, NewsItem } from '../api/news'
import { useNews } from '../hooks/useNews'
import { formatNewsTime } from '../lib/format'

type Tab = 'symbol' | 'market'

const STATUS_LABELS: Record<string, string> = {
  streaming: 'Live',
  polling: 'Polling every 30 s',
  catching_up: 'Catching up…',
  idle: 'Off',
  error: 'Error',
}

interface NewsPanelProps {
  symbol: string // the chart's symbol
  onSelect?: (symbol: string) => void // chart a symbol from its badge
}

export function NewsPanel({ symbol, onSelect }: NewsPanelProps) {
  const [tab, setTab] = useState<Tab>('symbol')
  const { feed, offline } = useNews(tab === 'symbol' ? symbol : null)

  return (
    <div className="news">
      <div className="news-toolbar" role="tablist" aria-label="News">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'symbol'}
          onClick={() => setTab('symbol')}
        >
          {symbol}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'market'}
          onClick={() => setTab('market')}
        >
          Market
        </button>
        <NewsStatusLabel feed={feed} offline={offline} />
      </div>
      <NewsList feed={feed} offline={offline} tab={tab} symbol={symbol} onSelect={onSelect} />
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

function NewsRow({ item, onSelect }: { item: NewsItem; onSelect?: (symbol: string) => void }) {
  return (
    <li className="news-item">
      <time className="news-time" dateTime={item.created_at}>
        {formatNewsTime(item.created_at)}
      </time>
      <span className="news-symbols">
        {item.symbols.slice(0, 3).map((s) => (
          <button
            key={s}
            type="button"
            className="news-symbol"
            title={`Chart ${s}`}
            onClick={() => onSelect?.(s)}
          >
            {s}
          </button>
        ))}
      </span>
      {item.url ? (
        <a className="news-headline" href={item.url} target="_blank" rel="noreferrer noopener">
          {item.headline}
        </a>
      ) : (
        <span className="news-headline">{item.headline}</span>
      )}
      <span className="news-source">{item.source}</span>
    </li>
  )
}
