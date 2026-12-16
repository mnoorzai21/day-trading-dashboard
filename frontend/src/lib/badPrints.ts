// Bad prints: single odd trades far from the real price that draw a hairline wick (issue #36).
// The wick is trimmed back to the candle's body for display; the stored data is unchanged.
//
// A wick counts as a bad print only when all three are true:
//   1. it reaches past its own body AND both neighbours' highs/lows by more than
//      RANGE_MULTIPLE typical bar ranges,
//   2. by at least MIN_MOVE of the price,
//   3. on no more than VOLUME_MULTIPLE times the typical volume (a real news spike has volume).

import type { Bar } from '../api/bars'

const WINDOW = 10 // bars on each side used to judge what's "typical"
const RANGE_MULTIPLE = 6
const MIN_MOVE = 0.005 // 0.5% of the price
const VOLUME_MULTIPLE = 2

interface Prices {
  open: number
  high: number
  low: number
  close: number
  volume: number
}

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b)
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
}

/** The bars with bad-print wicks trimmed to the body; every other bar is returned unchanged. */
export function trimBadPrints(bars: readonly Bar[]): Bar[] {
  const prices: Prices[] = bars.map((bar) => ({
    open: Number(bar.open),
    high: Number(bar.high),
    low: Number(bar.low),
    close: Number(bar.close),
    volume: bar.volume,
  }))

  return bars.map((bar, i) => {
    const around = prices.slice(Math.max(0, i - WINDOW), i + WINDOW + 1)
    const typicalRange = median(around.map((p) => p.high - p.low))
    const typicalVolume = median(around.map((p) => p.volume))
    const p = prices[i]
    if (typicalRange <= 0 || p.volume > VOLUME_MULTIPLE * typicalVolume) return bar

    const bodyHigh = Math.max(p.open, p.close)
    const bodyLow = Math.min(p.open, p.close)
    const ceiling = Math.max(
      bodyHigh,
      prices[i - 1]?.high ?? bodyHigh,
      prices[i + 1]?.high ?? bodyHigh,
    )
    const floor = Math.min(bodyLow, prices[i - 1]?.low ?? bodyLow, prices[i + 1]?.low ?? bodyLow)
    const limit = Math.max(RANGE_MULTIPLE * typicalRange, MIN_MOVE * p.close)

    const badHigh = p.high - ceiling > limit
    const badLow = floor - p.low > limit
    if (!badHigh && !badLow) return bar

    // Keep the exact decimal strings: the trimmed end becomes the body's end.
    const topOfBody = p.open >= p.close ? bar.open : bar.close
    const bottomOfBody = p.open <= p.close ? bar.open : bar.close
    return {
      ...bar,
      high: badHigh ? topOfBody : bar.high,
      low: badLow ? bottomOfBody : bar.low,
    }
  })
}
