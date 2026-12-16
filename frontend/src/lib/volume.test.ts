import { describe, expect, it } from 'vitest'
import { capVolumes, volumeCap } from './volume'

describe('capVolumes', () => {
  it('cuts a giant bar (like the closing auction) and leaves normal bars alone', () => {
    const bars = [...Array.from({ length: 99 }, () => ({ value: 100 })), { value: 100_000 }]

    const capped = capVolumes(bars)

    expect(capped.at(-1)?.value).toBe(150) // 98th-percentile bar (100) x 1.5
    expect(capped.slice(0, 99).every((bar) => bar.value === 100)).toBe(true)
  })

  it('keeps every other field of a capped bar', () => {
    const bars = [
      ...Array.from({ length: 99 }, () => ({ value: 100, color: 'green' })),
      { value: 100_000, color: 'red' },
    ]
    expect(capVolumes(bars).at(-1)).toEqual({ value: 150, color: 'red' })
  })

  it('has nothing to cap when there are no bars or all are zero', () => {
    expect(volumeCap([])).toBe(Infinity)
    expect(capVolumes([{ value: 0 }, { value: 0 }])).toEqual([{ value: 0 }, { value: 0 }])
  })
})
