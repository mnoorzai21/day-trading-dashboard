import { describe, expect, it } from 'vitest'
import { GONE_AFTER_MS, NEW_FOR_MS, newSymbols, trackSeen } from './newRows'

const T0 = 1_800_000_000_000
const POLL = 5_000

describe('new scanner rows', () => {
  it('does not light up the rows already there on the first poll', () => {
    const seen = trackSeen(null, ['SER', 'DOGZ'], T0)

    expect(newSymbols(seen, T0).size).toBe(0)
  })

  it('marks a symbol that enters the list as new for a minute', () => {
    let seen = trackSeen(null, ['SER'], T0)
    seen = trackSeen(seen, ['SER', 'DOGZ'], T0 + POLL)
    expect([...newSymbols(seen, T0 + POLL)]).toEqual(['DOGZ'])

    const later = T0 + POLL + NEW_FOR_MS
    seen = trackSeen(seen, ['SER', 'DOGZ'], later)
    expect(newSymbols(seen, later).size).toBe(0)
  })

  it('does not flash again for a quick drop out and back', () => {
    let seen = trackSeen(null, ['SER'], T0)
    seen = trackSeen(seen, ['SER', 'DOGZ'], T0 + POLL)
    seen = trackSeen(seen, ['SER'], T0 + 2 * POLL) // DOGZ dips out
    const back = T0 + NEW_FOR_MS + 3 * POLL
    seen = trackSeen(seen, ['SER', 'DOGZ'], back) // and back a minute later

    expect(newSymbols(seen, back).size).toBe(0)
  })

  it('counts a return after a long time away as a new move', () => {
    let seen = trackSeen(null, ['DOGZ'], T0)
    seen = trackSeen(seen, [], T0 + POLL) // DOGZ leaves
    const back = T0 + POLL + GONE_AFTER_MS + POLL
    seen = trackSeen(seen, ['DOGZ'], back)

    expect([...newSymbols(seen, back)]).toEqual(['DOGZ'])
  })
})
