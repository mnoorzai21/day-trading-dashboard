// Stand-in for lightweight-charts' createChart: jsdom has no canvas.
// Records the calls so tests can check what would have been drawn.

import { vi } from 'vitest'

export function fakeSeries() {
  return {
    setData: vi.fn(),
    priceScale: vi.fn(() => ({ applyOptions: vi.fn() })),
    createPriceLine: vi.fn((options: { title?: string; price: number }) => options),
    removePriceLine: vi.fn(),
  }
}

export function fakeChart() {
  const series: ReturnType<typeof fakeSeries>[] = []
  return {
    series,
    addSeries: vi.fn(() => {
      const created = fakeSeries()
      series.push(created)
      return created
    }),
    timeScale: vi.fn(() => ({ fitContent: vi.fn() })),
    remove: vi.fn(),
  }
}

export type FakeChart = ReturnType<typeof fakeChart>
