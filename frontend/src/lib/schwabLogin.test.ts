import { describe, expect, it } from 'vitest'
import { formatLeft, loginState } from './schwabLogin'

const EXPIRES = '2026-12-29T09:39:00Z'
const HOUR = 60 * 60_000

describe('Schwab login state', () => {
  it('is fine, then amber in its last day, then expired', () => {
    const at = Date.parse(EXPIRES)

    expect(loginState(EXPIRES, at - 25 * HOUR).tone).toBe('ok')
    expect(loginState(EXPIRES, at - 5 * HOUR).tone).toBe('warn')
    expect(loginState(EXPIRES, at).tone).toBe('error')
    expect(loginState(EXPIRES, at + HOUR).tone).toBe('error')
  })

  it('says how much time is left', () => {
    expect(formatLeft(5 * HOUR + 12 * 60_000)).toBe('5h 12m')
    expect(formatLeft(42 * 60_000)).toBe('42m')
    expect(formatLeft(-1)).toBe('0m')
  })
})
