import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { DashboardLayout } from './DashboardLayout'

describe('DashboardLayout', () => {
  it('places every panel and a draggable border between neighbours', () => {
    render(
      <DashboardLayout
        watchlist={<p>watchlist</p>}
        chart={<p>chart</p>}
        sizing={<div>Position size</div>}
        scanner={<p>scanner</p>}
        level2={<p>level2</p>}
        tape={<p>tape</p>}
        news={<p>news</p>}
      />,
    )

    for (const name of ['watchlist', 'chart', 'scanner', 'level2', 'tape', 'news']) {
      expect(screen.getByText(name)).toBeInTheDocument()
    }
    // 1 news border + 1 column border + 2 left-column borders + 2 right-column borders
    expect(screen.getAllByRole('separator')).toHaveLength(6)
  })
})
