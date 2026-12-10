// Stand-in for lightweight-charts' createChart: jsdom has no canvas.
// Records the calls so tests can check what would have been drawn.

import { vi } from 'vitest'

export function fakeSeries() {
  return {
    setData: vi.fn((data: unknown[]) => data),
    priceScale: vi.fn(() => ({ applyOptions: vi.fn() })),
    createPriceLine: vi.fn((options: { title?: string; price: number }) => options),
    removePriceLine: vi.fn(),
  }
}

export function fakeChart() {
  const series: ReturnType<typeof fakeSeries>[] = []
  const panes = [{ setHeight: vi.fn() }, { setHeight: vi.fn() }]
  return {
    series,
    addSeries: vi.fn(() => {
      const created = fakeSeries()
      series.push(created)
      return created
    }),
    panes: vi.fn(() => panes),
    timeScale: vi.fn(() => ({ fitContent: vi.fn(), setVisibleLogicalRange: vi.fn() })),
    remove: vi.fn(),
  }
}

export type FakeChart = ReturnType<typeof fakeChart>
