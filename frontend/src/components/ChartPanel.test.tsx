import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { createChart } from 'lightweight-charts'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Bar } from '../api/bars'
import { toCandles } from '../lib/candles'
import { toChartTime } from '../lib/chartTime'
import type { FakeChart } from '../test/chartMock'
import { ChartPanel } from './ChartPanel'

const BAR: Bar = {
  symbol: 'SPY',
  timeframe: '1m',
  start: '2026-12-09T14:30:00Z',
  open: '720.10',
  high: '720.55',
  low: '720.00',
  close: '720.3427',
  volume: 1479,
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status })
}

function latestChart(): FakeChart {
  return vi.mocked(createChart).mock.results.at(-1)?.value as unknown as FakeChart
}

function renderPanel(symbols: string[]) {
  return render(<ChartPanel symbols={symbols} symbol={symbols[0]} onSymbolChange={() => {}} />)
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers() // undo a pinned clock, if a test set one
})

describe('ChartPanel', () => {
  it('draws the bars for the first watchlist symbol', async () => {
    const fetchMock = vi.fn().mockResolvedValue(json([BAR]))
    vi.stubGlobal('fetch', fetchMock)

    renderPanel(['SPY', 'TSLA'])

    expect(screen.getByText('Loading…')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('Loading…')).not.toBeInTheDocument())
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/bars?symbol=SPY&timeframe=1m&fill=true',
      expect.anything(),
    )
    toCandles([BAR], (iso) => toChartTime(iso, '1m'))
  })

  it('refetches when the timeframe changes', async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json([BAR])))
    vi.stubGlobal('fetch', fetchMock)
    renderPanel(['SPY', 'TSLA'])
    fireEvent.click(screen.getByRole('button', { name: '1d' }))

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/bars?symbol=SPY&timeframe=1d&fill=true',
        expect.anything(),
      ),
    )
    expect(screen.getByRole('button', { name: '1d' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('tells the user to run the backfill when nothing is stored', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json([])))

    renderPanel(['SPY', 'TSLA'])
    expect(await screen.findByText('No stored bars. Run the backfill.')).toBeInTheDocument()
  })

  it('shows an error message', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({}, 500)))

    renderPanel(['SPY', 'TSLA'])

    expect(await screen.findByRole('alert')).toHaveTextContent('HTTP 500')
  })

  it('draws VWAP and the pre-market lines on 1m', async () => {
    // Which day's levels to draw depends on "now", so pin it to this test's day:
    // Dec 9, 11:00 AM ET (pre-market and the opening range are both done).
    // Only Date is faked: waitFor needs real timers.
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-12-09T16:00:00Z'))
    const bars: Bar[] = [
      { ...BAR, start: '2026-12-09T10:00:00Z', high: '721.00', low: '719.00', close: '720.00' },
      { ...BAR, start: '2026-12-09T14:30:00Z', high: '722.00', low: '720.00', close: '721.00' },
    ]
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json(bars)))

    renderPanel(['SPY', 'TSLA'])
    await waitFor(() => expect(screen.queryByText('Loading…')).not.toBeInTheDocument())

    // The levels are drawn just after the bars: wait for them, not only for "Loading…" to go
    await waitFor(() => {
      const [candles] = latestChart().series
      const titles = candles.createPriceLine.mock.calls.map(([options]) => options.title)
      expect(titles).toEqual(['PM High', 'PM Low', 'OR High', 'OR Low'])
    })
    const [, , vwap] = latestChart().series
    expect(vwap.setData).toHaveBeenLastCalledWith([
      { time: expect.any(Number), value: 721 }, // (722 + 720 + 721) / 3
    ])
  })

  it('draws moving averages and MACD in its own pane', async () => {
    const bars: Bar[] = Array.from({ length: 40 }, (_, i) => ({
      ...BAR,
      start: new Date(Date.UTC(2026, 11, 10, 15, i)).toISOString(),
      close: String(720 + i * 0.1),
      high: '730.00',
      low: '710.00',
    }))
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json(bars)))

    renderPanel(['SPY', 'TSLA'])
    await waitFor(() => expect(screen.queryByText('Loading…')).not.toBeInTheDocument())

    // The indicators are drawn just after the bars: wait for them, not only for "Loading…" to go
    await waitFor(() => {
      const [, , , ema9] = latestChart().series
      expect(ema9.setData.mock.lastCall?.[0]).toHaveLength(32)
    })
    const chart = latestChart()
    const [, , , , , sma200, histogram] = chart.series
    expect(sma200.setData.mock.lastCall?.[0]).toHaveLength(0)
    expect(histogram.setData.mock.lastCall?.[0]).toHaveLength(7)
    expect(chart.addSeries).toHaveBeenCalledWith(expect.anything(), expect.anything(), 1)
    expect(screen.getByRole('list', { name: 'Indicators' })).toHaveTextContent('EMA 9')
  })

  it('builds 5-minute candles from the 1-minute bars, without a new request', async () => {
    const bars: Bar[] = Array.from({ length: 6 }, (_, i) => ({
      ...BAR,
      start: new Date(Date.UTC(2026, 11, 9, 14, 30 + i)).toISOString(), // 14:30 … 14:35
    }))
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json(bars)))
    vi.stubGlobal('fetch', fetchMock)
    renderPanel(['SPY'])
    await waitFor(() => expect(screen.queryByText('Loading…')).not.toBeInTheDocument())

    fireEvent.click(screen.getByRole('button', { name: '5m' }))

    // 14:30–14:34 make one 5m bar, 14:35 starts the next.
    await waitFor(() => expect(latestChart().series[0].setData.mock.lastCall?.[0]).toHaveLength(2))
    expect(fetchMock).not.toHaveBeenCalledWith(
      expect.stringContaining('timeframe=5m'),
      expect.anything(),
    )
  })

  it('turns price auto-scale back on when the symbol changes', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(() => Promise.resolve(json([BAR]))),
    )
    const { rerender } = render(
      <ChartPanel symbols={['SPY', 'TSLA']} symbol="SPY" onSymbolChange={() => {}} />,
    )
    await waitFor(() => expect(screen.queryByText('Loading…')).not.toBeInTheDocument())

    rerender(<ChartPanel symbols={['SPY', 'TSLA']} symbol="TSLA" onSymbolChange={() => {}} />)

    await waitFor(() => {
      const [candles] = latestChart().series
      const autoScaleCalls = candles.priceScale.mock.results
        .flatMap((result) => result.value.applyOptions.mock.calls)
        .filter(([options]) => options.autoScale === true)
      expect(autoScaleCalls).toHaveLength(2) // once for SPY, once for TSLA
    })
  })
})
