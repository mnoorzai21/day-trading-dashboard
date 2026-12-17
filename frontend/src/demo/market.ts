// A made-up market for demo mode. Every symbol, company and headline here is invented;
// any match with a real ticker is a coincidence. Prices move with the clock so the panels
// look live, but nothing is random: the same moment always gives the same numbers.

import type { ScannerPreset, ScannerRow, ScannerSnapshot } from '../api/scanner'

type PresetId = 'five-pillars' | 'early-movers' | 'gappers'
type Pillar = 'Price' | 'Gain' | 'RVol' | 'Float' | 'News'

interface DemoNews {
  minutesAgo: number // how long before the demo started it came out
  headline: string
  source: string
  catalyst: string
  tone: 'positive' | 'neutral' | 'negative'
}

interface DemoStock {
  symbol: string
  prevClose: number
  gainPct: number // today's move, before the wiggle
  volume: number // shares traded when the demo starts
  rvol: number // relative volume when the demo starts
  spreadPct: number
  float: number | null // null = unknown, shown as "?"
  countryCode: string
  country: string
  news: DemoNews | null
  presets: PresetId[]
  nearMiss?: Pillar // listed under 5 Pillars as a near miss on this pillar
}

export const DEMO_PRESETS: ScannerPreset[] = [
  {
    id: 'five-pillars',
    name: '5 Pillars',
    description: '$1–$20, up 20%+, RVol 5x+, float under 20M, news today',
  },
  {
    id: 'early-movers',
    name: 'Early movers',
    description: 'Up 10%+ with RVol 5x+, moving in the last 5 minutes',
  },
  { id: 'gappers', name: 'Gappers', description: 'Biggest gainers of the day' },
]

export const DEMO_WATCHLIST = ['NVQL', 'BRZL', 'KYTR', 'LUMX', 'ZPHL']

const DEFAULT_PRESET: PresetId = 'five-pillars'
const SCANNED = 5000
const WIGGLE = 0.01 // prices swing ±1% around their level
const WIGGLE_PERIOD_S = 600 // one full swing every 10 minutes
const MAX_VOLUME_GROWTH = 0.15 // volume grows up to 15%, quickly at first
const MINUTE_MS = 60_000
const DAY_MINUTES = 24 * 60

export const STOCKS: DemoStock[] = [
  // Pass all 5 pillars
  {
    symbol: 'NVQL',
    prevClose: 2.4,
    gainPct: 64,
    volume: 18_400_000,
    rvol: 18.2,
    spreadPct: 0.4,
    float: 6_200_000,
    countryCode: 'US',
    country: 'United States',
    news: {
      minutesAgo: 6,
      headline: 'Novaquill Therapeutics receives FDA Fast Track designation for NQ-101',
      source: 'demo-wire',
      catalyst: 'FDA',
      tone: 'positive',
    },
    presets: ['five-pillars', 'early-movers', 'gappers'],
  },
  {
    symbol: 'BRZL',
    prevClose: 5.1,
    gainPct: 38,
    volume: 9_600_000,
    rvol: 9.4,
    spreadPct: 0.3,
    float: 11_800_000,
    countryCode: 'US',
    country: 'United States',
    news: {
      minutesAgo: 25,
      headline: 'Brazelton Robotics wins $40M contract with a regional logistics carrier',
      source: 'demo-wire',
      catalyst: 'Contract',
      tone: 'positive',
    },
    presets: ['five-pillars', 'gappers'],
  },
  {
    symbol: 'KYTR',
    prevClose: 1.35,
    gainPct: 52,
    volume: 31_000_000,
    rvol: 12.6,
    spreadPct: 0.7,
    float: null,
    countryCode: 'CN',
    country: 'China',
    news: {
      minutesAgo: 48,
      headline: 'Kytera Energy reports record third-quarter revenue',
      source: 'demo-wire',
      catalyst: 'Earnings',
      tone: 'positive',
    },
    presets: ['five-pillars', 'early-movers', 'gappers'],
  },
  {
    symbol: 'LUMX',
    prevClose: 8.2,
    gainPct: 29,
    volume: 4_300_000,
    rvol: 6.8,
    spreadPct: 0.2,
    float: 14_500_000,
    countryCode: 'IL',
    country: 'Israel',
    news: {
      minutesAgo: 95,
      headline: 'Lumexa Bio signs development partnership with a European drugmaker',
      source: 'demo-wire',
      catalyst: 'Partnership',
      tone: 'positive',
    },
    presets: ['five-pillars', 'gappers'],
  },
  {
    symbol: 'ZPHL',
    prevClose: 3.75,
    gainPct: 26,
    volume: 7_200_000,
    rvol: 7.9,
    spreadPct: 0.5,
    float: 17_900_000,
    countryCode: 'US',
    country: 'United States',
    news: {
      minutesAgo: 15,
      headline: 'Zephyrine Labs announces $15M registered direct offering',
      source: 'demo-wire',
      catalyst: 'Offering',
      tone: 'negative',
    },
    presets: ['five-pillars', 'gappers'],
  },
  // Near misses: each misses one pillar by a little
  {
    symbol: 'FRVM',
    prevClose: 3.1,
    gainPct: 41,
    volume: 12_500_000,
    rvol: 7.7,
    spreadPct: 0.4,
    float: 24_100_000,
    countryCode: 'US',
    country: 'United States',
    news: {
      minutesAgo: 30,
      headline: 'Ferrovia Mining agrees to merge with a larger copper producer',
      source: 'demo-wire',
      catalyst: 'Merger',
      tone: 'positive',
    },
    presets: ['gappers'],
    nearMiss: 'Float',
  },
  {
    symbol: 'GLWV',
    prevClose: 17.6,
    gainPct: 24,
    volume: 3_900_000,
    rvol: 6.1,
    spreadPct: 0.2,
    float: 9_000_000,
    countryCode: 'US',
    country: 'United States',
    news: {
      minutesAgo: 40,
      headline: 'Glintwave raises its full-year revenue guidance',
      source: 'demo-wire',
      catalyst: 'Guidance',
      tone: 'positive',
    },
    presets: ['gappers'],
    nearMiss: 'Price',
  },
  {
    symbol: 'HLZN',
    prevClose: 4,
    gainPct: 33,
    volume: 2_800_000,
    rvol: 4.2,
    spreadPct: 0.6,
    float: 8_000_000,
    countryCode: 'US',
    country: 'United States',
    news: {
      minutesAgo: 55,
      headline: 'Halzon Quantum awarded a government research grant',
      source: 'demo-wire',
      catalyst: 'Grant',
      tone: 'positive',
    },
    presets: ['gappers'],
    nearMiss: 'RVol',
  },
  {
    symbol: 'OPLM',
    prevClose: 2.2,
    gainPct: 36,
    volume: 15_000_000,
    rvol: 12,
    spreadPct: 0.5,
    float: 5_000_000,
    countryCode: 'US',
    country: 'United States',
    news: null,
    presets: ['gappers'],
    nearMiss: 'News',
  },
  // Other presets only
  {
    symbol: 'QVRA',
    prevClose: 9.5,
    gainPct: 13,
    volume: 2_100_000,
    rvol: 6,
    spreadPct: 0.3,
    float: 17_000_000,
    countryCode: 'US',
    country: 'United States',
    news: {
      minutesAgo: 2900,
      headline: 'Quivera Systems to present at an investor conference',
      source: 'demo-wire',
      catalyst: 'Conference',
      tone: 'neutral',
    },
    presets: ['early-movers'],
  },
  {
    symbol: 'TRQA',
    prevClose: 26,
    gainPct: 18,
    volume: 5_500_000,
    rvol: 3.1,
    spreadPct: 0.1,
    float: 42_000_000,
    countryCode: 'US',
    country: 'United States',
    news: {
      minutesAgo: 120,
      headline: 'Tranquil Air adds five new routes for the spring season',
      source: 'demo-wire',
      catalyst: 'Expansion',
      tone: 'positive',
    },
    presets: ['gappers'],
  },
]

/** A fixed offset per symbol, so the stocks don't all swing together. */
function phaseOf(symbol: string): number {
  return [...symbol].reduce((sum, char) => sum + char.charCodeAt(0), 0)
}

function priceAt(stock: DemoStock, seconds: number): number {
  const angle = (2 * Math.PI * seconds) / WIGGLE_PERIOD_S + phaseOf(stock.symbol)
  return stock.prevClose * (1 + stock.gainPct / 100) * (1 + WIGGLE * Math.sin(angle))
}

function volumeAt(stock: DemoStock, seconds: number): number {
  const growth = MAX_VOLUME_GROWTH * (1 - Math.exp(-seconds / 3600))
  return Math.round(stock.volume * (1 + growth))
}

export function toRow(stock: DemoStock, start: number, now: number): ScannerRow {
  const seconds = (now - start) / 1000
  const last = priceAt(stock, seconds)
  const fiveMinutesAgo = priceAt(stock, seconds - 300)
  const volume = volumeAt(stock, Math.max(0, seconds))
  const rvol = (stock.rvol * volume) / stock.volume
  const { news } = stock
  return {
    symbol: stock.symbol,
    last: last.toFixed(2),
    change_pct: ((last / stock.prevClose - 1) * 100).toFixed(2),
    volume,
    rvol: rvol.toFixed(2),
    spread_pct: stock.spreadPct.toFixed(2),
    change_5m_pct: ((last / fiveMinutesAgo - 1) * 100).toFixed(2),
    float_shares: stock.float,
    country_code: stock.countryCode,
    country: stock.country,
    news_at: news ? new Date(start - news.minutesAgo * MINUTE_MS).toISOString() : null,
    fresh_news: news !== null && news.minutesAgo < DAY_MINUTES,
    headline: news?.headline ?? null,
    news_source: news?.source ?? null,
    catalyst: news?.catalyst ?? null,
    catalyst_tone: news?.tone ?? null,
  }
}

function missDetail(pillar: Pillar, row: ScannerRow): string {
  switch (pillar) {
    case 'Price':
      return `Price $${row.last} (max $20.00)`
    case 'Gain':
      return `Gain +${Number(row.change_pct).toFixed(1)}% (min 20%)`
    case 'RVol':
      return `RVol ${Number(row.rvol).toFixed(1)}x (min 5x)`
    case 'Float':
      return `Float ${((row.float_shares ?? 0) / 1_000_000).toFixed(1)}M (max 20.0M)`
    case 'News':
      return 'No news today'
  }
}

function byGain(rows: ScannerRow[]): ScannerRow[] {
  return [...rows].sort((a, b) => Number(b.change_pct) - Number(a.change_pct))
}

function isPresetId(value: string): value is PresetId {
  return DEMO_PRESETS.some((preset) => preset.id === value)
}

/** What GET /api/scanner would return for this preset at this moment. */
export function scannerSnapshot(preset: string, start: number, now: number): ScannerSnapshot {
  const id = isPresetId(preset) ? preset : DEFAULT_PRESET
  const rows = STOCKS.filter((stock) => stock.presets.includes(id)).map((stock) =>
    toRow(stock, start, now),
  )
  const nearMisses =
    id === 'five-pillars'
      ? STOCKS.flatMap((stock) => {
          const pillar = stock.nearMiss
          if (pillar === undefined) return []
          const row = toRow(stock, start, now)
          return [{ ...row, miss: pillar, miss_detail: missDetail(pillar, row) }]
        })
      : []
  return {
    status: 'running',
    preset: id,
    updated_at: new Date(now).toISOString(),
    scanned: SCANNED,
    rows: byGain(rows),
    near_misses: byGain(nearMisses),
  }
}
