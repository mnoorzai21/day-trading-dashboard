import { describe, expect, it } from 'vitest'
import {
  formatPercent,
  formatPrice,
  formatRatio,
  formatSession,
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

  it('formats volume compactly', () => {
    expect(formatVolume(13_036_222)).toBe('13M')
    expect(formatVolume(5_200_000)).toBe('5.2M')
    expect(formatVolume(950)).toBe('950')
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
