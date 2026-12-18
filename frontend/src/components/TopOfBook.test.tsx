import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { BookLevel } from '../api/book'
import { TopOfBook } from './TopOfBook'

function level(price: string, size: number): BookLevel {
  return { price, size, venues: ['NSDQ'] }
}

describe('TopOfBook', () => {
  it('shows the bid, midpoint and ask with sizes and the spread', () => {
    render(<TopOfBook bid={level('2.64', 600)} ask={level('2.67', 300)} />)

    expect(screen.getByText('2.64')).toBeInTheDocument()
    expect(screen.getByText('x600')).toBeInTheDocument()
    expect(screen.getByText('2.655')).toBeInTheDocument()
    expect(screen.getByText('Spread 0.03')).toBeInTheDocument()
    expect(screen.getByText('2.67')).toBeInTheDocument()
    expect(screen.getByText('x300')).toBeInTheDocument()
  })

  it('warns instead of showing a negative spread when the book is crossed', () => {
    render(<TopOfBook bid={level('3.50', 49)} ask={level('2.39', 3012)} />)

    expect(screen.getByText('Crossed')).toBeInTheDocument()
    expect(screen.queryByText(/Spread -/)).toBeNull()
  })
})
