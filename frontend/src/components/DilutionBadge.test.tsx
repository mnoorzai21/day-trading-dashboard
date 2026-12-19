import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { ScannerRow } from '../api/scanner'
import { daysSince, dilutionTitle } from '../lib/dilution'
import { DilutionBadge } from './DilutionBadge'

const NOW = new Date(2026, 11, 19, 10, 0) // Dec 19, 2026, local time

const ROW: ScannerRow = {
  symbol: 'BDRX',
  last: '2.39',
  change_pct: '143.46',
  volume: 16_100_000,
  rvol: '212.55',
  dilution_form: 'S-3',
  dilution_filed: '2026-12-07',
  dilution_url: 'https://www.sec.gov/x',
}

describe('DilutionBadge', () => {
  it('counts whole days since the filing', () => {
    expect(daysSince('2026-12-07', NOW)).toBe(12)
    expect(daysSince('2026-12-19', NOW)).toBe(0)
    expect(daysSince('not a date', NOW)).toBeNull()
  })

  it('describes the filing', () => {
    expect(dilutionTitle('S-3', '2026-12-07', NOW)).toBe(
      'S-3 filed 12d ago (2026-12-07): the company may sell new shares',
    )
    expect(dilutionTitle('424B5', '2026-12-19', NOW)).toContain('424B5 filed today')
  })

  it('shows nothing without a recent filing', () => {
    const { container } = render(<DilutionBadge row={{ ...ROW, dilution_form: null }} now={NOW} />)
    expect(container.firstChild).toBeNull()
  })

  it('links to the filing without selecting the row', () => {
    const onRowClick = vi.fn()
    render(
      <div onClick={onRowClick}>
        <DilutionBadge row={ROW} now={NOW} />
      </div>,
    )

    const link = screen.getByRole('link')
    expect(link.getAttribute('href')).toBe('https://www.sec.gov/x')
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('title')).toContain('S-3 filed 12d ago')

    fireEvent.click(link)
    expect(onRowClick).not.toHaveBeenCalled()
  })
})
