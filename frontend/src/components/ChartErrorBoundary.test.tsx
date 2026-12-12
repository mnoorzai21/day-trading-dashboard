import { render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ChartErrorBoundary } from './ChartErrorBoundary'

function Broken(): never {
  throw new Error('data must be asc ordered by time')
}

beforeEach(() => {
  // React logs caught errors; keep the test output clean.
  vi.spyOn(console, 'error').mockImplementation(() => {})
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ChartErrorBoundary', () => {
  it('shows the error in the panel instead of crashing the app', () => {
    render(
      <ChartErrorBoundary resetKey="SPY:1d">
        <Broken />
      </ChartErrorBoundary>,
    )

    expect(screen.getByRole('alert')).toHaveTextContent('data must be asc ordered by time')
  })

  it('tries again when the symbol or timeframe changes', () => {
    const { rerender } = render(
      <ChartErrorBoundary resetKey="SPY:1d">
        <Broken />
      </ChartErrorBoundary>,
    )

    rerender(
      <ChartErrorBoundary resetKey="SPY:1m">
        <p>chart ok</p>
      </ChartErrorBoundary>,
    )

    expect(screen.getByText('chart ok')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
