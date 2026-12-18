import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ScannerSnapshot } from '../api/scanner'
import { Scanner } from './Scanner'

const PRESETS = [
  { id: 'five-pillars', name: '5 Pillars', description: '' },
  { id: 'momentum-spikes', name: 'Momentum spikes', description: 'Up 5%+ in 5 min' },
]

const SNAPSHOT: ScannerSnapshot = {
  status: 'running',
  preset: 'momentum-spikes',
  updated_at: null,
  scanned: 5851,
  rows: [
    {
      symbol: 'CNEY',
      last: '4.20',
      change_pct: '50.00',
      volume: 1_500_000,
      rvol: '0.19',
      change_5m_pct: '10.53',
      volume_5m: 500_000,
      rvol_5m: '5.00',
    },
  ],
  near_misses: [],
}

function json(body: unknown): Response {
  return new Response(JSON.stringify(body))
}

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('Momentum spikes in the scanner', () => {
  it("shows the last 5 minutes' columns instead of the whole day's", async () => {
    localStorage.setItem('scanner:preset', 'momentum-spikes')
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) =>
        Promise.resolve(json(String(input).includes('/presets') ? PRESETS : SNAPSHOT)),
      ),
    )

    render(<Scanner />)

    expect(await screen.findByText('5m RVol')).toBeInTheDocument()
    expect(screen.getByText('5m Vol')).toBeInTheDocument()
    expect(screen.queryByText('Volume')).toBeNull() // the whole day's columns step aside
    expect(screen.getByText('CNEY')).toBeInTheDocument()
  })
})
