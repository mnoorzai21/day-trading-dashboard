// Small formatting helpers for the Level 2 panel.

import type { BookLevel } from '../api/book'

function decimals(price: string): number {
  const dot = price.indexOf('.')
  return dot === -1 ? 0 : price.length - dot - 1
}

/** Ask − bid, printed with as many decimals as the prices have (at least 2), e.g. "0.03". */
export function spread(bid: string, ask: string): string {
  const places = Math.max(decimals(bid), decimals(ask), 2)
  return (Number(ask) - Number(bid)).toFixed(places)
}

/** "NSDQ" for one venue, "NSDQ +2" for three. The full list shows on hover. */
export function venueLabel(venues: string[]): string {
  if (venues.length <= 1) return venues[0] ?? ''
  return `${venues[0]} +${venues.length - 1}`
}

/** "709.4" → "709.40", "700" → "700.00"; longer prices keep their digits ("1.2345"). */
export function displayPrice(price: string): string {
  const missing = 2 - decimals(price)
  if (missing <= 0) return price
  return price.includes('.') ? price + '0'.repeat(missing) : `${price}.00`
}

/** normal: bid below ask. locked: bid equals ask. crossed: bid above ask (halts, bad quotes). */
export type BookQuality = 'normal' | 'locked' | 'crossed'

export interface TopOfBook {
  midpoint: string // e.g. "2.655": one more decimal than the prices only when needed
  spread: string // ask − bid, e.g. "0.03"
  quality: BookQuality
}

/** The best bid and ask summed up, or null when a side is empty. */
export function topOfBook(bid?: BookLevel, ask?: BookLevel): TopOfBook | null {
  if (!bid || !ask) return null
  const places = Math.max(decimals(bid.price), decimals(ask.price), 2)
  let midpoint = ((Number(bid.price) + Number(ask.price)) / 2).toFixed(places + 1)
  if (midpoint.endsWith('0')) midpoint = midpoint.slice(0, -1) // "2.660" → "2.66"
  const difference = Number(ask.price) - Number(bid.price)
  const quality: BookQuality = difference > 0 ? 'normal' : difference === 0 ? 'locked' : 'crossed'
  return { midpoint, spread: spread(bid.price, ask.price), quality }
}
