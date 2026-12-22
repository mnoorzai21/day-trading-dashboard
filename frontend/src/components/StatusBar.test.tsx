import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { HealthResponse } from '../api/health'
import { StatusBar } from './StatusBar'

const DAY = 24 * 60 * 60_000

const healthy: HealthResponse = {
  status: 'ok',
  version: '0.1.0',
  database: 'ok',
  schwab: { logged_in: true, expires_at: new Date(Date.now() + 3 * DAY).toISOString() }, // always 3 days ahead
}

/** The healthy response with the Schwab login expiring `fromNow` ms from now. */
function expiringIn(fromNow: number): HealthResponse {
  return {
    ...healthy,
    schwab: { ...healthy.schwab, expires_at: new Date(Date.now() + fromNow).toISOString() },
  }
}

describe('StatusBar', () => {
  it('shows "Connecting…" while the first check is running', () => {
    render(<StatusBar health={{ kind: 'loading' }} />)
    expect(screen.getByText('Connecting…')).toBeInTheDocument()
  })

  it('shows API online and when the Schwab login expires', () => {
    render(<StatusBar health={{ kind: 'ok', data: healthy }} />)
    expect(screen.getByText('API online')).toBeInTheDocument()
    expect(screen.getByText(/^Schwab until /)).toBeInTheDocument()
  })

  it('turns amber in the login’s last day', () => {
    render(<StatusBar health={{ kind: 'ok', data: expiringIn(5 * 60 * 60_000) }} />)
    expect(screen.getByText(/^Schwab expires in [45]h/)).toBeInTheDocument()
  })

  it('turns red once the login expired', () => {
    render(<StatusBar health={{ kind: 'ok', data: expiringIn(-60_000) }} />)
    expect(screen.getByText('Schwab login expired')).toBeInTheDocument()
  })

  it('asks for a Schwab login when not logged in', () => {
    const data = { ...healthy, schwab: { logged_in: false, expires_at: null } }
    render(<StatusBar health={{ kind: 'ok', data }} />)
    expect(screen.getByText('Schwab login needed')).toBeInTheDocument()
  })

  it('warns when the API reports degraded', () => {
    render(<StatusBar health={{ kind: 'ok', data: { ...healthy, status: 'degraded' } }} />)
    expect(screen.getByText('API degraded')).toBeInTheDocument()
  })

  it('shows API offline when the backend cannot be reached', () => {
    render(<StatusBar health={{ kind: 'error', message: 'Failed to fetch' }} />)
    expect(screen.getByText('API offline')).toBeInTheDocument()
  })
})
