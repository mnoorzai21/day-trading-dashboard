import { describe, expect, it } from 'vitest'
import type { BookLevel } from '../api/book'
import { topOfBook } from './book'

function level(price: string, size = 100): BookLevel {
  return { price, size, venues: ['NSDQ'] }
}

describe('topOfBook', () => {
  it('finds the midpoint and spread, with an extra decimal only when needed', () => {
    expect(topOfBook(level('2.64'), level('2.67'))).toEqual({
      midpoint: '2.655',
      spread: '0.03',
      quality: 'normal',
    })
    expect(topOfBook(level('2.64'), level('2.68'))?.midpoint).toBe('2.66')
  })

  it('calls a bid above the ask crossed, and an equal one locked', () => {
    expect(topOfBook(level('3.50'), level('2.39'))?.quality).toBe('crossed')
    expect(topOfBook(level('2.39'), level('2.39'))?.quality).toBe('locked')
  })

  it('has nothing to sum up when a side is empty', () => {
    expect(topOfBook(level('2.64'), undefined)).toBeNull()
    expect(topOfBook(undefined, level('2.67'))).toBeNull()
  })
})
