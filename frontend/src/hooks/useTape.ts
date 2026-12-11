// Time & Sales for one symbol, newest trade first. Built on useSocketState, so it reconnects
// and switches symbols the same way as the Level 2 book.

import { tapeUrl, type TapeMessage, type Trade } from '../api/tape'
import type { LiveStatus } from './useLiveMetrics'
import { useSocketState } from './useSocketState'

export const TAPE_LIMIT = 200 // matches the backend's history size

const NO_TRADES: Trade[] = []

function reduceTape(current: Trade[], message: TapeMessage): Trade[] {
  if (message.type === 'snapshot') {
    // The server sends history oldest first; the panel shows newest first.
    // A snapshot replaces the list, so a reconnect never duplicates trades.
    return [...message.data].reverse().slice(0, TAPE_LIMIT)
  }
  return [message.data, ...current].slice(0, TAPE_LIMIT)
}

export function useTape(
  symbol: string,
  url: string = tapeUrl(symbol),
): { trades: Trade[]; status: LiveStatus } {
  const { value, status } = useSocketState(url, NO_TRADES, reduceTape)
  return { trades: value, status }
}
