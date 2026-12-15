import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ScannerSnapshot } from '../api/scanner'
import { Scanner } from './Scanner'

function answer(snapshot: ScannerSnapshot) {
  return vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValue({ ok: true, json: async () => snapshot } as Response)
}

const RUNNING: ScannerSnapshot = {
  status: 'running',
  updated_at: '2026-12-15T18:50:57Z',
  scanned: 5856,
  rows: [
    { symbol: 'PPCB', last: '4.92', change_pct: '154.92', volume: 66_510_807, rvol: '9049.09' },
    { symbol: 'UCAR', last: '3.44', change_pct: '25.09', volume: 5_540_450, rvol: '33.40' },
  ],
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('Scanner', () => {
  it('shows the matches with readable numbers', async () => {
    answer(RUNNING)
    render(<Scanner />)

    expect(await screen.findByText('PPCB')).toBeInTheDocument()
    expect(screen.getByText('+154.92%')).toBeInTheDocument()
    expect(screen.getByText('66.5M')).toBeInTheDocument()
    expect(screen.getByText('9,049x')).toBeInTheDocument()
    expect(screen.getByText('33.4x')).toBeInTheDocument()
    expect(screen.getByText(/2 matches · 5,856 scanned/)).toBeInTheDocument()
  })

  it('says when nothing matches', async () => {
    answer({ ...RUNNING, rows: [] })
    render(<Scanner />)

    expect(await screen.findByText('No stocks match right now.')).toBeInTheDocument()
  })

  it('says when the backend cannot be reached', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    render(<Scanner />)

    expect(await screen.findByText('Scanner offline.')).toBeInTheDocument()
  })

  it('treats an unexpected response as offline instead of crashing', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'ok', version: '0.1.0' }),
    } as Response)
    render(<Scanner />)

    expect(await screen.findByText('Scanner offline.')).toBeInTheDocument()
  })
})
