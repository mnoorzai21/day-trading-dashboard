import { describe, expect, it } from 'vitest'
import { formatRatio, formatTick } from './format'

describe('price and ratio formats', () => {
  it('shows prices on the tick', () => {
    expect(formatTick('2.1598')).toBe('2.16')
    expect(formatTick('5.0')).toBe('5.00')
    expect(formatTick('0.51237')).toBe('0.5124')
    expect(formatTick(null)).toBe('–')
  })

  it('shows ratios like the scanner and alerts', () => {
    expect(formatRatio('5.98')).toBe('6.0x')
    expect(formatRatio('92.15')).toBe('92.2x')
    expect(formatRatio('2799.19')).toBe('2,799x')
    expect(formatRatio(null)).toBe('–')
  })
})
