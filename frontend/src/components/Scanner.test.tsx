import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ScannerPreset, ScannerSnapshot } from '../api/scanner'
import { Scanner } from './Scanner'

const PRESETS: ScannerPreset[] = [
  { id: 'five-pillars', name: '5 Pillars', description: '$1-$20, up 20%+, RVol 5x+.' },
  { id: 'movers-10', name: '10% movers', description: '$1-$20, up 10%+.' },
  { id: 'early-movers', name: 'Early movers', description: 'Up 2%+ in 5 min.' },
]

const RUNNING: ScannerSnapshot = {
  status: 'running',
  preset: 'five-pillars',
  updated_at: '2026-12-15T18:50:57Z',
  scanned: 5856,
  rows: [
    { symbol: 'PPCB', last: '4.92', change_pct: '154.92', volume: 66_510_807, rvol: '9049.09' },
    { symbol: 'UCAR', last: '3.44', change_pct: '25.09', volume: 5_540_450, rvol: '33.40' },
  ],
}

/** Fake backend: the preset list, and `scanner` for every scanner request. */
function serve(scanner: unknown) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const body = String(input).includes('/presets') ? PRESETS : scanner
    return { ok: true, json: async () => body } as Response
  })
}

afterEach(() => {
  vi.restoreAllMocks()
  localStorage.clear()
})

describe('Scanner', () => {
  it('shows the matches with readable numbers', async () => {
    serve(RUNNING)
    render(<Scanner />)

    expect(await screen.findByText('PPCB')).toBeInTheDocument()
    expect(screen.getByText('+154.92%')).toBeInTheDocument()
    expect(screen.getByText('66.5M')).toBeInTheDocument()
    expect(screen.getByText('9,049x')).toBeInTheDocument()
    expect(screen.getByText('33.4x')).toBeInTheDocument()
    expect(screen.getByText(/2 matches · 5,856 scanned/)).toBeInTheDocument()
  })

  it('says when nothing matches', async () => {
    serve({ ...RUNNING, rows: [] })
    render(<Scanner />)

    expect(await screen.findByText('No stocks match right now.')).toBeInTheDocument()
  })

  it('says when the backend cannot be reached', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    render(<Scanner />)

    expect(await screen.findByText('Scanner offline.')).toBeInTheDocument()
  })

  it('treats an unexpected response as offline instead of crashing', async () => {
    serve({ status: 'ok', version: '0.1.0' })
    render(<Scanner />)

    expect(await screen.findByText('Scanner offline.')).toBeInTheDocument()
  })

  it('switches presets and remembers the choice', async () => {
    const fetchSpy = serve(RUNNING)
    render(<Scanner />)

    await screen.findByRole('option', { name: '10% movers' })
    fireEvent.change(screen.getByRole('combobox', { name: 'Scanner preset' }), {
      target: { value: 'movers-10' },
    })

    expect(await screen.findByText('$1-$20, up 10%+.')).toBeInTheDocument()
    expect(fetchSpy).toHaveBeenCalledWith('/api/scanner?preset=movers-10', expect.anything())
    expect(localStorage.getItem('scanner:preset')).toBe('movers-10')
  })

  it('picks a row for the chart and highlights the chart symbol', async () => {
    serve(RUNNING)
    const onSelect = vi.fn()
    render(<Scanner selected="UCAR" onSelect={onSelect} />)

    fireEvent.click(await screen.findByRole('button', { name: 'PPCB' }))

    expect(onSelect).toHaveBeenCalledWith('PPCB')
    expect(screen.getByText('UCAR').closest('tr')).toHaveClass('selected')
    expect(screen.getByText('PPCB').closest('tr')).not.toHaveClass('selected')
  })

  it('shows the 5-minute move only in Early movers', async () => {
    localStorage.setItem('scanner:preset', 'early-movers')
    serve({
      ...RUNNING,
      preset: 'early-movers',
      rows: [
        { ...RUNNING.rows[0], change_5m_pct: '2.73' },
        { ...RUNNING.rows[1], change_5m_pct: null },
      ],
    })
    render(<Scanner />)

    expect(await screen.findByText('+2.73%')).toBeInTheDocument()
    const ucarCells = screen.getByText('UCAR').closest('tr')?.querySelectorAll('td')
    expect(ucarCells?.[5]).toHaveTextContent('—') // the 5m column: no history yet
  })

  it('hides the 5-minute column in other presets', async () => {
    serve(RUNNING)
    render(<Scanner />)

    await screen.findByText('PPCB')
    expect(screen.queryByRole('columnheader', { name: '5m' })).not.toBeInTheDocument()
  })

  it('shows the float, or a flagged "?" when it is unknown', async () => {
    serve({
      ...RUNNING,
      rows: [
        { ...RUNNING.rows[0], float_shares: 6_914_616 },
        { ...RUNNING.rows[1], float_shares: null },
      ],
    })
    render(<Scanner />)

    expect(await screen.findByText('6.9M')).toBeInTheDocument()
    expect(screen.getByText('?')).toHaveAttribute('title', 'Float unknown: check it yourself')
  })

  it('shows the country code with the name on hover, or a dash before it is known', async () => {
    serve({
      ...RUNNING,
      rows: [
        { ...RUNNING.rows[0], country_code: 'CN', country: 'China' },
        { ...RUNNING.rows[1], country_code: null, country: null },
      ],
    })
    render(<Scanner />)

    expect(await screen.findByText('CN')).toHaveAttribute('title', 'China')
    expect(screen.queryByText('China')).not.toBeInTheDocument() // the name is only on hover
    const ucarSymbol = screen.getByText('UCAR').closest('td')
    expect(ucarSymbol?.querySelector('.country-code')).toBeNull() // unknown: just the symbol
    expect(screen.getByText('CN').closest('td')).toHaveClass('scanner-symbol') // next to PPCB
  })

  it('shows the name of a country without a code', async () => {
    serve({
      ...RUNNING,
      rows: [{ ...RUNNING.rows[0], country_code: null, country: 'Argentina' }],
    })
    render(<Scanner />)

    expect(await screen.findByText('Argentina')).toHaveClass('country-name')
  })

  it('shows the news age, green when fresh, with the headline on hover', async () => {
    const twoHoursAgo = new Date(Date.now() - 2 * 3600_000).toISOString()
    serve({
      ...RUNNING,
      rows: [
        {
          ...RUNNING.rows[0],
          news_at: twoHoursAgo,
          fresh_news: true,
          headline: 'PPCB Announces FDA Clearance',
          news_source: 'benzinga',
        },
      ],
    })
    render(<Scanner />)

    const age = await screen.findByText('2h')
    expect(age).toHaveClass('news-age', 'fresh')
    expect(age).toHaveAttribute('title', 'PPCB Announces FDA Clearance (benzinga)')
  })

  it('puts older-news stocks under their own divider in Early movers', async () => {
    localStorage.setItem('scanner:preset', 'early-movers')
    const yesterday = new Date(Date.now() - 26 * 3600_000).toISOString()
    serve({
      ...RUNNING,
      preset: 'early-movers',
      rows: [
        { ...RUNNING.rows[0], news_at: yesterday, fresh_news: false },
        { ...RUNNING.rows[1], news_at: new Date().toISOString(), fresh_news: true },
      ],
    })
    render(<Scanner />)

    const divider = await screen.findByText('Still running on older news (1–3 days)')
    const rows = screen.getAllByRole('row').map((row) => row.textContent ?? '')
    const dividerAt = rows.findIndex((text) => text.includes('older news'))
    expect(rows.findIndex((text) => text.includes('UCAR'))).toBeLessThan(dividerAt) // fresh first
    expect(rows.findIndex((text) => text.includes('PPCB'))).toBeGreaterThan(dividerAt)
    expect(divider).toBeInTheDocument()
  })

  it('lists near misses under their own divider, with the missed pillar', async () => {
    serve({
      ...RUNNING,
      rows: [],
      near_misses: [
        {
          ...RUNNING.rows[0],
          float_shares: 24_100_000,
          miss: 'Float',
          miss_detail: 'Float 24.1M (max 20.0M)',
        },
      ],
    })
    render(<Scanner />)

    expect(await screen.findByText('Near misses: 4 of 5 pillars')).toBeInTheDocument()
    expect(screen.getByText('Float', { selector: '.miss-tag' })).toHaveAttribute(
      'title',
      'Float 24.1M (max 20.0M)',
    )
    expect(screen.getByText(/0 matches · 1 near/)).toBeInTheDocument()
  })

  it('flags negative news with a warning and shows the catalyst on hover', async () => {
    serve({
      ...RUNNING,
      rows: [
        {
          ...RUNNING.rows[0],
          news_at: new Date(Date.now() - 12 * 60_000).toISOString(),
          fresh_news: true,
          headline: 'PPCB Announces Pricing of $5 Million Public Offering',
          news_source: 'benzinga',
          catalyst: 'Offering',
          catalyst_tone: 'negative',
        },
      ],
    })
    render(<Scanner />)

    const age = await screen.findByText('⚠ 12m')
    expect(age).toHaveClass('news-age', 'negative')
    expect(age).toHaveAttribute(
      'title',
      '[Offering] PPCB Announces Pricing of $5 Million Public Offering (benzinga)',
    )
  })
})
