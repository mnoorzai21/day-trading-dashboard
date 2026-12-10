// Candlestick chart with volume, VWAP and pre-market levels, drawn by lightweight-charts.
// The chart is created once; new bars or levels only replace the data.

import { useEffect, useRef } from 'react'
import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  LineSeries,
  LineStyle,
  createChart,
  type IChartApi,
  type IPriceLine,
  type ISeriesApi,
} from 'lightweight-charts'
import type { Bar } from '../api/bars'
import { DOWN_COLOR, UP_COLOR, toCandles, toTime, toVolume } from '../lib/candles'
import { formatCrosshair, formatTick } from '../lib/chartTime'
import type { Levels } from '../lib/levels'

// Same values as index.css (--panel, --panel-border, --text-muted, --warn).
const PANEL = '#121722'
const BORDER = '#1f2633'
const MUTED = '#8a93a6'
const VWAP_COLOR = '#f5a524'

interface ChartHandles {
  chart: IChartApi
  candles: ISeriesApi<'Candlestick'>
  volume: ISeriesApi<'Histogram'>
  vwap: ISeriesApi<'Line'>
}

interface PriceChartProps {
  bars: Bar[]
  levels: Levels
}

export function PriceChart({ bars, levels }: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const handlesRef = useRef<ChartHandles | null>(null)
  const priceLinesRef = useRef<IPriceLine[]>([])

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
    const vwap = chart.addSeries(LineSeries, {
      color: VWAP_COLOR,
      lineWidth: 2,
      priceLineVisible: false,
      title: 'VWAP',
    })

    handlesRef.current = { chart, candles, volume, vwap }
    return () => {
      handlesRef.current = null
      priceLinesRef.current = []
      chart.remove()
    }
  }, [])

  // Replace the candles and volume whenever new bars arrive.
  useEffect(() => {
    const handles = handlesRef.current
    if (!handles) return
    handles.candles.setData(toCandles(bars))
    handles.volume.setData(toVolume(bars))
    handles.chart.timeScale().fitContent()
  }, [bars])

  // Redraw VWAP and the pre-market lines whenever the levels change.
  useEffect(() => {
    const handles = handlesRef.current
    if (!handles) return
    handles.vwap.setData(levels.vwap.map((p) => ({ time: toTime(p.start), value: p.value })))

    for (const line of priceLinesRef.current) handles.candles.removePriceLine(line)
    const lines: IPriceLine[] = []
    const addLine = (price: number | null, title: string) => {
      if (price === null) return
      lines.push(
        handles.candles.createPriceLine({
          price,
          title,
          color: MUTED,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
        }),
      )
    }
    addLine(levels.preMarketHigh, 'PM High')
    addLine(levels.preMarketLow, 'PM Low')
    priceLinesRef.current = lines
  }, [levels])

  return <div ref={containerRef} className="price-chart" data-testid="price-chart" />
}
