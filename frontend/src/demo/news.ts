// Demo news: each scanner stock's headline, a few older stories, and a couple that arrive
// a minute or two after the page opens, so the feed looks live. Every story is invented.

import type { NewsFeed, NewsItem } from '../api/news'
import { STOCKS } from './market'

const MINUTE_MS = 60_000

interface Story {
  symbols: string[]
  minutesAgo: number // before the demo started; negative = arrives after it started
  headline: string
  catalyst: string
  tone: 'positive' | 'neutral' | 'negative'
}

const EXTRA_STORIES: Story[] = [
  {
    symbols: ['SPY', 'QQQ', 'IWM'],
    minutesAgo: 20,
    headline: 'Stocks edge higher in early trading as small caps lead',
    catalyst: 'Other',
    tone: 'neutral',
  },
  {
    symbols: ['SPY', 'QQQ'],
    minutesAgo: 140,
    headline: "Futures steady ahead of this week's economic data",
    catalyst: 'Other',
    tone: 'neutral',
  },
  {
    symbols: ['NVQL'],
    minutesAgo: 2 * 24 * 60,
    headline: 'Novaquill Therapeutics to present Phase 2 data at a medical meeting',
    catalyst: 'Conference',
    tone: 'neutral',
  },
  {
    symbols: ['KYTR'],
    minutesAgo: 26 * 60,
    headline: 'Kytera Energy schedules its third-quarter earnings call',
    catalyst: 'Earnings',
    tone: 'neutral',
  },
  // These two arrive after the page opens
  {
    symbols: ['BRZL'],
    minutesAgo: -1,
    headline: 'Brazelton Robotics says the new contract runs through 2028',
    catalyst: 'Contract',
    tone: 'positive',
  },
  {
    symbols: ['IWM'],
    minutesAgo: -3,
    headline: 'Small-cap volume running well above average this morning',
    catalyst: 'Other',
    tone: 'neutral',
  },
]

const STOCK_STORIES: Story[] = STOCKS.flatMap((stock) =>
  stock.news
    ? [
        {
          symbols: [stock.symbol],
          minutesAgo: stock.news.minutesAgo,
          headline: stock.news.headline,
          catalyst: stock.news.catalyst,
          tone: stock.news.tone,
        },
      ]
    : [],
)

const STORIES = [...STOCK_STORIES, ...EXTRA_STORIES]

/** What GET /api/news would return: one symbol's stories, or all of them when symbol is null. */
export function newsFeed(
  symbol: string | null,
  limit: number,
  start: number,
  now: number,
): NewsFeed {
  const items: NewsItem[] = STORIES.map((story, index) => ({
    id: index + 1,
    headline: story.headline,
    source: 'demo-wire',
    url: null,
    created_at: new Date(start - story.minutesAgo * MINUTE_MS).toISOString(),
    symbols: story.symbols,
    catalyst: story.catalyst,
    catalyst_tone: story.tone,
  }))
    .filter((item) => Date.parse(item.created_at) <= now)
    .filter((item) => symbol === null || item.symbols.includes(symbol))
    .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))
    .slice(0, limit)
  return { status: 'streaming', error: null, items }
}
