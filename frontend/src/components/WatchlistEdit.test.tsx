import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { Watchlist } from './Watchlist'

function box(): HTMLInputElement {
  return screen.getByLabelText('Add a symbol')
}

describe('editing the watchlist', () => {
  it('adds a symbol in capitals and clears the box', async () => {
    const onAdd = vi.fn().mockResolvedValue(true)
    render(<Watchlist rows={{}} status="open" symbols={[]} onAdd={onAdd} onRemove={vi.fn()} />)
    fireEvent.change(box(), { target: { value: 'nvda' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add' }))
    await waitFor(() => expect(onAdd).toHaveBeenCalledWith('NVDA'))
    await waitFor(() => expect(box().value).toBe(''))
  })

  it('keeps the text when adding fails, so it can be fixed', async () => {
    const onAdd = vi.fn().mockResolvedValue(false)
    render(<Watchlist rows={{}} status="open" symbols={[]} onAdd={onAdd} onRemove={vi.fn()} />)
    fireEvent.change(box(), { target: { value: 'zzzz' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add' }))
    await waitFor(() => expect(onAdd).toHaveBeenCalled())
    expect(box().value).toBe('ZZZZ')
  })

  it("shows the backend's reason", () => {
    render(
      <Watchlist
        rows={{}}
        status="open"
        symbols={[]}
        onAdd={vi.fn()}
        onRemove={vi.fn()}
        error="Unknown symbol: ZZZZ"
      />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('Unknown symbol: ZZZZ')
  })

  it('shows a new symbol until its first quote, and can remove it', () => {
    const onRemove = vi.fn().mockResolvedValue(true)
    render(
      <Watchlist rows={{}} status="open" symbols={['NVDA']} onAdd={vi.fn()} onRemove={onRemove} />,
    )
    expect(screen.getByText('NVDA')).toBeInTheDocument()
    expect(screen.getByText(/Waiting for the first quote/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Remove NVDA' }))
    expect(onRemove).toHaveBeenCalledWith('NVDA')
  })

  it('says so when the watchlist is empty', () => {
    render(<Watchlist rows={{}} status="open" symbols={[]} onAdd={vi.fn()} onRemove={vi.fn()} />)
    expect(screen.getByText(/Your watchlist is empty/)).toBeInTheDocument()
  })

  it('has no editing controls unless asked', () => {
    render(<Watchlist rows={{}} status="open" />)
    expect(screen.queryByLabelText('Add a symbol')).toBeNull()
  })
})
