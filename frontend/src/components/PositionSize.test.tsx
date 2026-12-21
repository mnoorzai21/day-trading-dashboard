import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import { PositionSize } from './PositionSize'

describe('PositionSize', () => {
  beforeEach(() => localStorage.clear())

  it('takes the entry from the live price and sizes once a stop is typed', () => {
    render(<PositionSize symbol="BDRX" last="2.39" />)

    expect(screen.getByLabelText('Entry')).toHaveProperty('value', '2.39')
    expect(screen.getByText('Enter your stop to size the trade')).toBeTruthy()

    fireEvent.change(screen.getByLabelText('Stop'), { target: { value: '2.19' } })

    expect(screen.getByText('250 sh')).toBeTruthy()
    expect(screen.getByText('2R 2.79')).toBeTruthy()
  })

  it('starts a new trade when the chart switches symbol', () => {
    const { rerender } = render(<PositionSize symbol="BDRX" last="2.39" />)
    fireEvent.change(screen.getByLabelText('Stop'), { target: { value: '2.19' } })

    rerender(<PositionSize symbol="SER" last="7.10" />)

    expect(screen.getByLabelText('Entry')).toHaveProperty('value', '7.10')
    expect(screen.getByLabelText('Stop')).toHaveProperty('value', '')
  })

  it('remembers the risk between visits', () => {
    const { unmount } = render(<PositionSize symbol="BDRX" last="2.39" />)
    fireEvent.change(screen.getByLabelText('Risk $'), { target: { value: '100' } })
    unmount()

    render(<PositionSize symbol="BDRX" last="2.39" />)

    expect(screen.getByLabelText('Risk $')).toHaveProperty('value', '100')
  })
})
