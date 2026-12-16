// Candlestick chart drawn by lightweight-charts: volume, VWAP, key levels and moving averages on
// the price pane, MACD in its own pane below. The chart is created once; new data only replaces
// what each series shows.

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
  type LineSeriesPartialOptions,
} from 'lightweight-charts'
import type { Bar, Timeframe } from '../api/bars'
import { DOWN_COLOR, UP_COLOR, toCandles, toVolume } from '../lib/candles'
import { capVolumes } from '../lib/volume'
import {
  BORDER,
  EMA20_COLOR,
  EMA9_COLOR,
  MACD_COLOR,
  MACD_DOWN,
  MACD_UP,
  MUTED,
  OPENING_RANGE_COLOR,
  OVERNIGHT_COLOR,
  PANEL,
  PREVIOUS_DAY_COLOR,
  SIGNAL_COLOR,
  SMA200_COLOR,
  VWAP_COLOR,
} from '../lib/chartTheme'
import { formatCrosshair, formatTick, lastPerTime, toChartTime } from '../lib/chartTime'
import type { ChartIndicators, LinePoint } from '../lib/indicators'
import type { Levels } from '../lib/levels'

const MACD_PANE = 1
const MACD_PANE_HEIGHT = 120
// Open zoomed to roughly the last trading day; scroll left for the rest.
const VISIBLE_BARS = 600
const RIGHT_PADDING = 5

interface ChartHandles {
  chart: IChartApi
  candles: ISeriesApi<'Candlestick'>
  volume: ISeriesApi<'Histogram'>
  vwap: ISeriesApi<'Line'>
  ema9: ISeriesApi<'Line'>
  ema20: ISeriesApi<'Line'>
  sma200: ISeriesApi<'Line'>
  histogram: ISeriesApi<'Histogram'>
  macd: ISeriesApi<'Line'>
  signal: ISeriesApi<'Line'>
}

interface PriceChartProps {
  bars: Bar[]
  timeframe: Timeframe
  viewKey: string // changes when the symbol or timeframe changes; the chart re-zooms then
  levels: Levels
  indicators: ChartIndicators
}

/** A thin line with no price label, so the overlays don't crowd the price axis. */
function quietLine(color: string): LineSeriesPartialOptions {
  return {
    color,
    lineWidth: 1,
    priceLineVisible: false,
    lastValueVisible: false,
    crosshairMarkerVisible: false,
  }
}

export function PriceChart({ bars, timeframe, viewKey, levels, indicators }: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const handlesRef = useRef<ChartHandles | null>(null)
  const priceLinesRef = useRef<IPriceLine[]>([])
  const zoomedKeyRef = useRef<string | null>(null)

  const time = (iso: string) => toChartTime(iso, timeframe)
  const toLine = (points: LinePoint[]) =>
    lastPerTime(points.map((p) => ({ time: time(p.start), value: p.value })))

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

    // Price pane
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: UP_COLOR,
      downColor: DOWN_COLOR,
      wickUpColor: UP_COLOR,
      wickDownColor: DOWN_COLOR,
      borderVisible: false,
    })
    // Volume shares the price pane but has its own scale, squeezed into the bottom 20%.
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
    const ema9 = chart.addSeries(LineSeries, quietLine(EMA9_COLOR))
    const ema20 = chart.addSeries(LineSeries, quietLine(EMA20_COLOR))
    const sma200 = chart.addSeries(LineSeries, quietLine(SMA200_COLOR))

    // MACD pane: histogram first, so the two lines draw on top of it.
    const histogram = chart.addSeries(
      HistogramSeries,
      { priceLineVisible: false, lastValueVisible: false },
      MACD_PANE,
    )
    const macd = chart.addSeries(LineSeries, quietLine(MACD_COLOR), MACD_PANE)
    const signal = chart.addSeries(LineSeries, quietLine(SIGNAL_COLOR), MACD_PANE)
    chart.panes()[MACD_PANE]?.setHeight(MACD_PANE_HEIGHT)

    handlesRef.current = {
      chart,
      candles,
      volume,
      vwap,
      ema9,
      ema20,
      sma200,
      histogram,
      macd,
      signal,
    }
    return () => {
      handlesRef.current = null
      priceLinesRef.current = []
      zoomedKeyRef.current = null
      chart.remove()
    }
  }, [])

  // Replace the candles and volume whenever new bars arrive.
  useEffect(() => {
    const handles = handlesRef.current
    if (!handles) return
    handles.candles.setData(lastPerTime(toCandles(bars, time)))
    handles.volume.setData(capVolumes(lastPerTime(toVolume(bars, time))))
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `time` only depends on timeframe
  }, [bars, timeframe])

  // Moving averages and MACD.
  useEffect(() => {
    const handles = handlesRef.current
    if (!handles) return
    handles.ema9.setData(toLine(indicators.ema9))
    handles.ema20.setData(toLine(indicators.ema20))
    handles.sma200.setData(toLine(indicators.sma200))
    handles.macd.setData(toLine(indicators.macd))
    handles.signal.setData(toLine(indicators.signal))
    handles.histogram.setData(
      lastPerTime(
        indicators.histogram.map((p) => ({
          time: time(p.start),
          value: p.value,
          color: p.value >= 0 ? MACD_UP : MACD_DOWN,
        })),
      ),
    )
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `time` only depends on timeframe
  }, [indicators, timeframe])

  // Redraw VWAP and the key levels whenever they change.
  useEffect(() => {
    const handles = handlesRef.current
    if (!handles) return
    handles.vwap.setData(toLine(levels.vwap))

    for (const line of priceLinesRef.current) handles.candles.removePriceLine(line)
    const lines: IPriceLine[] = []
    const addLine = (price: number | undefined, title: string, color: string, style: LineStyle) => {
      if (price === undefined) return
      lines.push(
        handles.candles.createPriceLine({
          price,
          title,
          color,
          lineWidth: 1,
          lineStyle: style,
          axisLabelVisible: true,
        }),
      )
    }
    const { previousDay, overnight, preMarket, openingRange } = levels
    addLine(previousDay?.high, 'PD High', PREVIOUS_DAY_COLOR, LineStyle.Solid)
    addLine(previousDay?.low, 'PD Low', PREVIOUS_DAY_COLOR, LineStyle.Solid)
    addLine(previousDay?.close, 'PD Close', PREVIOUS_DAY_COLOR, LineStyle.Dotted)
    addLine(overnight?.low, 'ON Low', OVERNIGHT_COLOR, LineStyle.Dotted)
    addLine(preMarket?.high, 'PM High', MUTED, LineStyle.Dashed)
    addLine(preMarket?.low, 'PM Low', MUTED, LineStyle.Dashed)
    addLine(openingRange?.high, 'OR High', OPENING_RANGE_COLOR, LineStyle.LargeDashed)
    addLine(openingRange?.low, 'OR Low', OPENING_RANGE_COLOR, LineStyle.LargeDashed)
    priceLinesRef.current = lines
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `time` only depends on timeframe
  }, [levels, timeframe])

  // Zoom LAST, after every series has its data, and only once per symbol + timeframe,
  // so later updates never reset what the user is looking at.
  useEffect(() => {
    const handles = handlesRef.current
    if (!handles || bars.length === 0 || zoomedKeyRef.current === viewKey) return
    zoomedKeyRef.current = viewKey
    // A price axis dragged by hand stops auto-scaling and would stay on the previous
    // symbol's prices, leaving the new candles off screen; turn auto-scale back on.
    handles.candles.priceScale().applyOptions({ autoScale: true })
    const timeScale = handles.chart.timeScale()
    if (bars.length > VISIBLE_BARS) {
      timeScale.setVisibleLogicalRange({
        from: bars.length - VISIBLE_BARS,
        to: bars.length + RIGHT_PADDING,
      })
    } else {
      timeScale.fitContent()
    }
  }, [bars, viewKey])

  return <div ref={containerRef} className="price-chart" data-testid="price-chart" />
}
