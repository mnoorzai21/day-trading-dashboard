import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ScannerRow, ScannerSnapshot } from '../api/scanner'
import { Scanner } from './Scanner'

function row(symbol: string): ScannerRow {
  return { symbol, last: '3.19', change_pct: '203.86', volume: 97_000_000, rvol: '24.00' }
}

const SNAPSHOT: ScannerSnapshot = {
  status: 'running',
  preset: 'five-pillars',
  updated_at: null,
  scanned: 5851,
  rows: [row('JUNS'), row('BDRX')],
  near_misses: [],
}

function json(body: unknown): Response {
  return new Response(JSON.stringify(body))
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) =>
      Promise.resolve(
        json(
          String(input).includes('/presets')
            ? [{ id: 'five-pillars', name: '5 Pillars', description: '' }]
            : SNAPSHOT,
        ),
      ),
    ),
  )
})

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('adding a scanner stock to the watchlist', () => {
  it('adds it with "+" without charting it', async () => {
    const onWatch = vi.fn().mockResolvedValue(true)
    const onSelect = vi.fn()
    render(<Scanner watched={['JUNS']} onWatch={onWatch} onSelect={onSelect} />)

    fireEvent.click(await screen.findByRole('button', { name: 'Add BDRX to the watchlist' }))

    expect(onWatch).toHaveBeenCalledWith('BDRX')
    expect(onSelect).not.toHaveBeenCalled() // adding isn't charting
  })

  it('shows ✓ for a stock already on the watchlist', async () => {
    render(<Scanner watched={['JUNS']} onWatch={vi.fn()} />)

    expect(await screen.findByTitle('JUNS is on your watchlist')).toHaveTextContent('✓')
    expect(screen.queryByRole('button', { name: 'Add JUNS to the watchlist' })).toBeNull()
  })

  it('has no "+" unless the parent can add', async () => {
    render(<Scanner />)

    await screen.findByText('JUNS')
    expect(screen.queryByRole('button', { name: /to the watchlist/ })).toBeNull()
  })
})
