import { describe, expect, it } from 'vitest'
import type { Trade } from '../api/tape'
import { tradeKeys } from './tape'

function print(time: string, price = '1.92', size = 100): Trade {
  return { symbol: 'SER', time, price, size, side: 'buy' }
}

describe('tradeKeys', () => {
  it('gives identical prints different keys', () => {
    const same = print('2026-12-18T15:01:27Z')
    const keys = tradeKeys([same, same, same])
    expect(new Set(keys).size).toBe(3)
  })

  it('keeps the keys of rows already shown when a new print arrives on top', () => {
    const older = [print('2026-12-18T15:01:27Z'), print('2026-12-18T15:01:27Z')]
    const before = tradeKeys(older)
    const after = tradeKeys([print('2026-12-18T15:01:27Z'), ...older]) // one more identical print
    expect(after.slice(1)).toEqual(before)
    expect(new Set(after).size).toBe(3)
  })

  it('leaves different prints with their plain content keys', () => {
    const keys = tradeKeys([print('2026-12-18T15:01:28Z', '1.93'), print('2026-12-18T15:01:27Z')])
    expect(keys).toEqual(['2026-12-18T15:01:28Z-1.93-100-0', '2026-12-18T15:01:27Z-1.92-100-0'])
  })
})
