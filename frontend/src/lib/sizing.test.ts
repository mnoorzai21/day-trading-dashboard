import { describe, expect, it } from 'vitest'
import { formatMoney, formatPrice, parseAmount, sizePosition, toTick } from './sizing'

describe('sizePosition', () => {
  it('sizes a trade so the loss at the stop equals the risk', () => {
    const result = sizePosition({ risk: 50, entry: 2.39, stop: 2.19 })

    expect(result.ok && result.shares).toBe(250)
    if (!result.ok) return
    expect(result.cost).toBeCloseTo(597.5)
    expect(result.actualRisk).toBeCloseTo(50)
    expect(result.target2R).toBeCloseTo(2.79)
    expect(result.target3R).toBeCloseTo(2.99)
    expect(result.cappedByMax).toBe(false)
  })

  it('rounds down to whole shares', () => {
    const result = sizePosition({ risk: 50, entry: 10, stop: 9.7 })

    expect(result.ok && result.shares).toBe(166)
    expect(result.ok && result.actualRisk).toBeCloseTo(49.8)
  })

  it('caps the position at Max $', () => {
    const result = sizePosition({ risk: 50, entry: 2.39, stop: 2.19, maxPosition: 300 })

    expect(result.ok && result.shares).toBe(125)
    expect(result.ok && result.cappedByMax).toBe(true)
  })

  it('explains what is missing or wrong', () => {
    const reason = (input: Parameters<typeof sizePosition>[0]) => {
      const result = sizePosition(input)
      return result.ok ? null : result.reason
    }

    expect(reason({ risk: 50, entry: 2.39, stop: null })).toContain('stop')
    expect(reason({ risk: 50, entry: 2.39, stop: 2.5 })).toContain('below the entry')
    expect(reason({ risk: 50, entry: 2.39, stop: 2.19, maxPosition: 1 })).toContain('Max $')
    expect(reason({ risk: 0.1, entry: 2.39, stop: 2.19 })).toContain('Risk $')
  })
})

describe('helpers', () => {
  it('parses typed amounts', () => {
    expect(parseAmount('$1,000')).toBe(1000)
    expect(parseAmount(' 2.39 ')).toBe(2.39)
    expect(parseAmount('')).toBeNull()
    expect(parseAmount('abc')).toBeNull()
  })

  it('formats prices and money', () => {
    expect(formatPrice(2.79)).toBe('2.79')
    expect(formatPrice(0.5123)).toBe('0.5123')
    expect(formatMoney(1597.5)).toBe('$1,597.50')
  })

  it('rounds prices to the tick', () => {
    expect(toTick('393.5414')).toBe('393.54')
    expect(toTick('392.9169', 'down')).toBe('392.91')
    expect(toTick('0.51237')).toBe('0.5124')
    expect(toTick('abc')).toBe('abc')
  })
})
