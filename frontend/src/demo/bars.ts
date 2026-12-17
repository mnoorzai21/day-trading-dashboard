// Demo chart bars. Each stock's candles follow its scanner story: quiet trading near the
// previous close, a fast move when its news came out, then the same prices the scanner shows.
// Invented data from the clock and a seeded random, so a moment always draws the same chart.

import type { Bar, Timeframe } from '../api/bars'
import { STOCKS, toRow } from './market'

const MINUTE_MS = 60_000
const DAY_MS = 24 * 60 * MINUTE_MS
const TIMEFRAME_MS: Record<Timeframe, number> = {
  '1m': MINUTE_MS,
  '5m': 5 * MINUTE_MS,
  '15m': 15 * MINUTE_MS,
  '1h': 60 * MINUTE_MS,
  '1d': DAY_MS,
}
export const INTRADAY_BARS = 390 // enough for SMA 200
export const DAILY_BARS = 260 // about a year of weekdays
const MOVE_MINUTES = 8 // how long a news move takes to play out
const QUIET_SWING = 0.006 // ±0.6% before the move

// Index ETFs drift up slowly all day instead of jumping on news
const MARKET: Record<string, { prevClose: number; gainPct: number; dailyVolume: number }> = {
  SPY: { prevClose: 598.4, gainPct: 0.42, dailyVolume: 62_000_000 },
  QQQ: { prevClose: 521.7, gainPct: 0.65, dailyVolume: 38_000_000 },
  IWM: { prevClose: 231.2, gainPct: 1.1, dailyVolume: 29_000_000 },
}

interface Profile {
  symbol: string
  prevClose: number
  dailyVolume: number // average shares per day
  todayVolume: number
  moveAt: number // when today's move began (ms)
  moveMinutes: number
  levelAfter: (time: number) => number // the price once the move is done
}

/** A stable number for any text (FNV-1a), used as a seed and a phase. */
function hash(text: string): number {
  let value = 2166136261
  for (const char of text) {
    value ^= char.charCodeAt(0)
    value = Math.imul(value, 16777619)
  }
  return value >>> 0
}

/** A "random" number from 0 to 1 that is always the same for the same symbol and key. */
function random(symbol: string, key: number): number {
  return hash(`${symbol}:${key}`) / 4294967296
}

function profileFor(symbol: string, start: number, now: number): Profile {
  const stock = STOCKS.find((candidate) => candidate.symbol === symbol)
  if (stock) {
    const news = stock.news && stock.news.minutesAgo < 24 * 60 ? stock.news : null
    return {
      symbol,
      prevClose: stock.prevClose,
      dailyVolume: stock.volume / stock.rvol,
      todayVolume: toRow(stock, start, now).volume,
      moveAt: start - (news ? news.minutesAgo : 120) * MINUTE_MS,
      moveMinutes: Math.min(MOVE_MINUTES, news ? news.minutesAgo : MOVE_MINUTES), // done by page load
      levelAfter: (time) => Number(toRow(stock, start, time).last),
    }
  }
  const market = MARKET[symbol] ?? {
    prevClose: 10 + (hash(symbol) % 4000) / 100, // a made-up $10–$50 stock
    gainPct: 2,
    dailyVolume: 3_000_000,
  }
  const target = market.prevClose * (1 + market.gainPct / 100)
  const phase = hash(symbol)
  return {
    symbol,
    prevClose: market.prevClose,
    dailyVolume: market.dailyVolume,
    todayVolume: Math.round(market.dailyVolume * 0.6),
    moveAt: start - 6 * 60 * MINUTE_MS,
    moveMinutes: 6 * 60,
    levelAfter: (time) =>
      target * (1 + 0.002 * Math.sin((2 * Math.PI * time) / (45 * MINUTE_MS) + phase)),
  }
}

function priceAt(profile: Profile, time: number): number {
  const angle = (2 * Math.PI * time) / (30 * MINUTE_MS) + hash(profile.symbol)
  const quiet = profile.prevClose * (1 + QUIET_SWING * Math.sin(angle))
  const progress = Math.min(
    1,
    Math.max(0, (time - profile.moveAt) / (profile.moveMinutes * MINUTE_MS)),
  )
  if (progress === 0) return quiet
  if (progress === 1) return profile.levelAfter(time)
  const eased = progress * progress * (3 - 2 * progress) // smooth start and finish
  return quiet + (profile.levelAfter(time) - quiet) * eased
}

function toBar(
  profile: Profile,
  timeframe: Timeframe,
  start: number,
  prices: { open: number; close: number; wick: number },
  volume: number,
): Bar {
  const key = start / MINUTE_MS
  const { open, close, wick } = prices
  return {
    symbol: profile.symbol,
    timeframe,
    start: new Date(start).toISOString(),
    open: open.toFixed(4),
    high: (Math.max(open, close) * (1 + wick * random(profile.symbol, key))).toFixed(4),
    low: (Math.min(open, close) * (1 - wick * random(profile.symbol, key + 0.5))).toFixed(4),
    close: close.toFixed(4),
    volume: Math.round(volume),
  }
}

function intradayBars(profile: Profile, timeframe: Timeframe, now: number): Bar[] {
  const length = TIMEFRAME_MS[timeframe]
  const minutes = length / MINUTE_MS
  const latest = Math.floor(now / length) * length
  const bars: Bar[] = []
  for (let back = INTRADAY_BARS - 1; back >= 0; back--) {
    const start = latest - back * length
    const end = Math.min(start + length, now) // the newest bar is still forming
    const sinceMove = (start - profile.moveAt) / MINUTE_MS
    const spike = sinceMove >= 0 ? 1 + 12 * Math.exp(-sinceMove / 20) : 1 // volume surges on news
    const volume =
      (profile.dailyVolume / 390) * minutes * spike * (0.5 + random(profile.symbol, start + 1))
    const prices = {
      open: priceAt(profile, start),
      close: priceAt(profile, end),
      wick: 0.003 * Math.sqrt(minutes),
    }
    bars.push(toBar(profile, timeframe, start, prices, volume))
  }
  return bars
}

function dailyBars(profile: Profile, now: number): Bar[] {
  const days: number[] = []
  for (let day = Math.floor(now / DAY_MS) * DAY_MS; days.length < DAILY_BARS; day -= DAY_MS) {
    const weekday = new Date(day).getUTCDay()
    if (weekday !== 0 && weekday !== 6) days.push(day) // weekdays only
  }
  days.reverse()
  const phase = hash(profile.symbol)
  // A slow swing over the past year that lands exactly on the previous close yesterday
  const closeFor = (back: number) =>
    back === 0
      ? priceAt(profile, now)
      : profile.prevClose * (1 + 0.08 * (Math.sin(back / 9 + phase) - Math.sin(1 / 9 + phase)))
  return days.map((day, index) => {
    const back = days.length - 1 - index
    const jitter = 0.01 * (random(profile.symbol, back) - 0.5)
    const open = back === 0 ? profile.prevClose : closeFor(back + 1) * (1 + jitter)
    const volume =
      back === 0
        ? profile.todayVolume
        : profile.dailyVolume * (0.6 + 0.8 * random(profile.symbol, -back))
    return toBar(profile, '1d', day, { open, close: closeFor(back), wick: 0.02 }, volume)
  })
}

export function parseTimeframe(value: string | null): Timeframe {
  return value !== null && value in TIMEFRAME_MS ? (value as Timeframe) : '1m'
}

/** What GET /api/bars would return for this symbol and timeframe at this moment. */
export function demoBars(symbol: string, timeframe: Timeframe, start: number, now: number): Bar[] {
  const profile = profileFor(symbol.toUpperCase(), start, now)
  return timeframe === '1d' ? dailyBars(profile, now) : intradayBars(profile, timeframe, now)
}
