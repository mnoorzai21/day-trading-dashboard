import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { HealthState } from '../hooks/useHealth'
import { StatusBar } from './StatusBar'

const HEALTHY = {
  kind: 'ok',
  data: {
    status: 'ok',
    version: '1',
    database: 'ok',
    schwab: { logged_in: true, expires_at: '2026-12-22T06:11:00Z' },
  },
} as HealthState

describe('the feed badge', () => {
  it('stays out of the way while streaming', () => {
    render(<StatusBar health={HEALTHY} live="open" feed={{ status: 'streaming', error: null }} />)
    expect(screen.queryByText(/Feed/)).toBeNull()
  })

  it('warns while the backend reconnects to the broker, with the reason on hover', () => {
    const reason = 'schwab: stream lost and reconnect failed (no data for 60s)'
    render(
      <StatusBar health={HEALTHY} live="open" feed={{ status: 'reconnecting', error: reason }} />,
    )
    expect(screen.getByText('Feed reconnecting…').closest('.badge')).toHaveAttribute(
      'title',
      reason,
    )
  })

  it('says when the feed stopped with an error', () => {
    render(
      <StatusBar
        health={HEALTHY}
        live="open"
        feed={{ status: 'error', error: 'Schwab login expired' }}
      />,
    )
    expect(screen.getByText('Feed error')).toBeInTheDocument()
  })
})
