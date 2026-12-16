import { describe, expect, it } from 'vitest'
import {
  formatPercent,
  formatPrice,
  formatRatio,
  formatSession,
  formatShortDate,
  formatVolume,
  trendClass,
} from './format'

describe('format', () => {
  it('formats prices to 2 decimals, or a dash when unknown', () => {
    expect(formatPrice('352.1234')).toBe('352.12')
    expect(formatPrice(null)).toBe('–')
  })

  it('formats percents with a sign', () => {
    expect(formatPercent('0.42')).toBe('+0.42%')
    expect(formatPercent('-2.53')).toBe('-2.53%')
    expect(formatPercent('0')).toBe('0.00%')
  })

  it('formats RVol as a multiple', () => {
    expect(formatRatio('1.65')).toBe('1.65x')
  })

  it('picks a trend color class from the sign', () => {
    expect(trendClass('0.5')).toBe('up')
    expect(trendClass('-0.5')).toBe('down')
    expect(trendClass('0')).toBe('')
    expect(trendClass(null)).toBe('')
  })

  it('labels sessions for display', () => {
    expect(formatSession('pre_market')).toBe('Pre-market')
    expect(formatSession('after_hours')).toBe('After-hours')
  })
})

describe('formatVolume', () => {
  it('always shows one decimal above 1,000', () => {
    expect(formatVolume(4_000_000)).toBe('4.0M')
    expect(formatVolume(12_345_678)).toBe('12.3M')
    expect(formatVolume(980_100)).toBe('980.1K')
    expect(formatVolume(1_500_000_000)).toBe('1.5B')
    expect(formatVolume(59)).toBe('59')
  })
})

describe('formatShortDate', () => {
  it('shows a trading date as month and day, in any time zone', () => {
    expect(formatShortDate('2026-12-15')).toBe('Dec 15')
    expect(formatShortDate('2026-01-02')).toBe('Jan 2')
  })
})
