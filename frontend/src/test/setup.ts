import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// Remove whatever each test rendered, so tests never affect each other.
afterEach(() => {
  cleanup()
})

// Every test gets the fake chart; the rest of lightweight-charts (enums, series types) stays real.
vi.mock('lightweight-charts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('lightweight-charts')>()
  const { fakeChart } = await import('./chartMock')
  return { ...actual, createChart: vi.fn(fakeChart) }
})
