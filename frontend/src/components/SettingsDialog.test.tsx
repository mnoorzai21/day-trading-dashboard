import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SettingsDialog } from './SettingsDialog'

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status })
}

const STORED = {
  stored_in: 'credential_store',
  keys: {
    schwab_app_key: true,
    schwab_app_secret: true,
    alpaca_api_key: false,
    alpaca_api_secret: false,
    massive_api_key: false,
    sec_user_agent: true,
  },
}

afterEach(() => vi.unstubAllGlobals())

describe('SettingsDialog', () => {
  it('shows which keys are saved, never their values', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json(STORED)))

    render(<SettingsDialog onClose={() => {}} />)

    expect(await screen.findByLabelText(/Schwab app key/)).toHaveValue('')
    expect(screen.getAllByText('saved ✓')).toHaveLength(3)
    expect(screen.getAllByText('not set')).toHaveLength(3)
  })

  it('saves only the keys you typed', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(STORED))
      .mockResolvedValueOnce(json({ ...STORED, keys: { ...STORED.keys, alpaca_api_key: true } }))
    vi.stubGlobal('fetch', fetchMock)
    render(<SettingsDialog onClose={() => {}} />)

    fireEvent.change(await screen.findByLabelText(/Alpaca key/), { target: { value: 'ak-123' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2))
    const [url, init] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(url).toBe('/api/settings/keys')
    expect(init.method).toBe('PUT')
    expect(JSON.parse(init.body as string)).toEqual({ values: { alpaca_api_key: 'ak-123' } })
    expect(await screen.findByText(/^Saved\./)).toBeInTheDocument()
  })

  it('is read-only in development', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ ...STORED, stored_in: 'env_file' })))

    render(<SettingsDialog onClose={() => {}} />)

    expect(await screen.findByLabelText(/Schwab app key/)).toBeDisabled()
    expect(screen.queryByRole('button', { name: 'Save' })).toBeNull()
  })
})
