import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { BookMessage } from '../api/book'
import type { LiveMessage } from '../api/live'
import type { TapeMessage } from '../api/tape'
import { LIVE_SYMBOLS } from './live'
import { createDemoWebSocket } from './socket'

const START = Date.parse('2026-12-17T15:00:00Z')

beforeEach(() => {
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
})

function open<M>(path: string, clock: () => number = () => START + 60_000) {
  const DemoSocket = createDemoWebSocket(START, clock)
  const socket = new DemoSocket(`ws://localhost${path}`)
  const messages: M[] = []
  const onopen = vi.fn()
  const onclose = vi.fn()
  socket.onopen = onopen
  socket.onclose = onclose
  socket.onmessage = (event) => {
    messages.push(JSON.parse(event.data) as M)
  }
  return { socket, messages, onopen, onclose }
}

describe('demo WebSocket', () => {
  it('streams a watchlist snapshot, then one update at a time', () => {
    const { messages, onopen } = open<LiveMessage>('/ws/live')
    expect(onopen).not.toHaveBeenCalled() // connects on the next turn, like a real socket
    vi.advanceTimersByTime(1)
    expect(onopen).toHaveBeenCalledOnce()
    const first = messages[0]
    expect(first.type).toBe('snapshot')
    if (first.type === 'snapshot') {
      expect(first.data.map((metrics) => metrics.symbol)).toEqual(LIVE_SYMBOLS)
    }
    vi.advanceTimersByTime(2000)
    expect(messages.slice(1).every((message) => message.type === 'update')).toBe(true)
    expect(messages.length).toBeGreaterThan(3)
  })

  it('streams recent trades oldest first, then new prints', () => {
    let now = START + 60_000
    const { messages } = open<TapeMessage>('/ws/tape/NVQL', () => now)
    vi.advanceTimersByTime(1)
    const first = messages[0]
    expect(first.type).toBe('snapshot')
    if (first.type === 'snapshot') {
      const times = first.data.map((trade) => Date.parse(trade.time))
      expect(times).toEqual([...times].sort((a, b) => a - b))
    }
    now += 2000
    vi.advanceTimersByTime(2000)
    expect(messages.some((message) => message.type === 'trade')).toBe(true)
  })

  it('never repeats or reorders prints, even when timers fire early or late', () => {
    let now = START + 60_000
    const { messages } = open<TapeMessage>('/ws/tape/NVQL', () => now)
    vi.advanceTimersByTime(1)
    for (const jitter of [-300, 250, -150, 400, 0, -390, 390, 10, -200, 5000]) {
      now += 800 + jitter
      vi.advanceTimersByTime(800)
    }
    const trades = messages.flatMap((message) =>
      message.type === 'snapshot' ? message.data : [message.data],
    )
    const times = trades.map((trade) => Date.parse(trade.time))
    times.slice(1).forEach((time, i) => expect(time - times[i]).toBe(800)) // every slot, once
  })

  it('streams Level 2 books for the symbol', () => {
    const { messages } = open<BookMessage>('/ws/book/kytr')
    vi.advanceTimersByTime(1001)
    expect(messages.length).toBeGreaterThanOrEqual(2)
    expect(messages.every((message) => message.data.symbol === 'KYTR')).toBe(true)
  })

  it('stops sending once closed', () => {
    const { socket, messages, onclose } = open<LiveMessage>('/ws/live')
    vi.advanceTimersByTime(1000)
    socket.close()
    const count = messages.length
    vi.advanceTimersByTime(5000)
    expect(messages).toHaveLength(count)
    expect(onclose).toHaveBeenCalledOnce()
    expect(socket.readyState).toBe(3)
  })

  it('closes right away for a URL it does not simulate', () => {
    const { onopen, onclose } = open<LiveMessage>('/ws/unknown')
    vi.advanceTimersByTime(1)
    expect(onopen).not.toHaveBeenCalled()
    expect(onclose).toHaveBeenCalledOnce()
  })
})
