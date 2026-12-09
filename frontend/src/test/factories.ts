import type { SymbolMetrics } from '../api/live'

export function makeMetrics(overrides: Partial<SymbolMetrics> = {}): SymbolMetrics {
  return {
    symbol: 'AAPL',
    trade_date: '2026-12-09',
    session: 'regular',
    last: '352.12',
    bid: '352.11',
    ask: '352.13',
    volume: 30_000_000,
    session_volume: 5_200_000,
    rvol: '0.6',
    previous_close: '354.07',
    change: '-1.95',
    change_pct: '-0.55',
    spread: '0.02',
    spread_pct: '0.01',
    vwap: '352.26',
    vwap_distance_pct: '-0.04',
    high: '353.85',
    low: '351.16',
    pre_market_high: null,
    pre_market_low: null,
    updated_at: '2026-12-09T16:45:00Z',
    ...overrides,
  }
}
