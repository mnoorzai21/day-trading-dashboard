// Candlestick chart with volume, drawn by lightweight-charts on a canvas.
// The chart is created once; new bars only replace the data.

import { useEffect, useRef } from 'react'
import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  createChart,
  type IChartApi,
  type ISeriesApi,
} from 'lightweight-charts'
import type { Bar } from '../api/bars'
import { DOWN_COLOR, UP_COLOR, toCandles, toVolume } from '../lib/candles'
import { formatCrosshair, formatTick } from '../lib/chartTime'

// Same values as index.css (--panel, --panel-border, --text-muted).
const PANEL = '#121722'
const BORDER = '#1f2633'
const MUTED = '#8a93a6'

interface ChartHandles {
  chart: IChartApi
  candles: ISeriesApi<'Candlestick'>
  volume: ISeriesApi<'Histogram'>
}

interface PriceChartProps {
  bars: Bar[]
}

export function PriceChart({ bars }: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const handlesRef = useRef<ChartHandles | null>(null)

  // Create the chart once, and remove it when the component goes away.
  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const chart = createChart(container, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: PANEL }, textColor: MUTED },
      grid: { vertLines: { color: BORDER }, horzLines: { color: BORDER } },
      rightPriceScale: { borderColor: BORDER },
      timeScale: { borderColor: BORDER, timeVisible: true, tickMarkFormatter: formatTick },
      localization: { timeFormatter: formatCrosshair },
    })
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: UP_COLOR,
      downColor: DOWN_COLOR,
      wickUpColor: UP_COLOR,
      wickDownColor: DOWN_COLOR,
      borderVisible: false,
    })
    // Volume shares the chart but has its own scale, squeezed into the bottom 20%.
    const volume = chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' },
      priceScaleId: '',
    })
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } })

    handlesRef.current = { chart, candles, volume }
    return () => {
      handlesRef.current = null
      chart.remove()
    }
  }, [])

  // Replace the data whenever new bars arrive.
  useEffect(() => {
    const handles = handlesRef.current
    if (!handles) return
    handles.candles.setData(toCandles(bars))
    handles.volume.setData(toVolume(bars))
    handles.chart.timeScale().fitContent()
  }, [bars])

  return <div ref={containerRef} className="price-chart" data-testid="price-chart" />
}
