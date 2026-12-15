import { useState } from 'react'
import { ChartPanel } from './components/ChartPanel'
import { Level2 } from './components/Level2'
import { MarketBar } from './components/MarketBar'
import { Panel } from './components/Panel'
import { StatusBar } from './components/StatusBar'
import { TimeAndSales } from './components/TimeAndSales'
import { Watchlist } from './components/Watchlist'
import { useHealth } from './hooks/useHealth'
import { useLiveConfig } from './hooks/useLiveConfig'
import { useLiveMetrics } from './hooks/useLiveMetrics'
import { pickRows } from './live/rows'

export default function App() {
  const health = useHealth()
  const live = useLiveMetrics()
  const config = useLiveConfig(live.status === 'open')

  // The chart's symbol lives here, so the Level 2 panel can follow the chart.
  const [picked, setPicked] = useState<string | null>(null)
  const chartSymbol = picked ?? config?.watchlist[0] ?? 'SPY'

  const watchlistRows = config ? pickRows(live.rows, config.watchlist) : live.rows

  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">Day Trading Dashboard</h1>
        <StatusBar health={health} live={live.status} />
      </header>
      <MarketBar symbols={config?.market_context ?? []} rows={live.rows} />
      <main className="layout">
        <Panel title="Watchlist" area="watchlist">
          <Watchlist rows={watchlistRows} status={live.status} />
        </Panel>
        <Panel title="Chart" area="chart">
          <ChartPanel
            symbols={config?.watchlist ?? []}
            symbol={chartSymbol}
            onSymbolChange={setPicked}
            latest={live.rows[chartSymbol]?.metrics}
          />
        </Panel>
        <Panel title="Level 2" area="level2">
          <Level2 symbol={chartSymbol} />
        </Panel>
        <Panel title="Time & Sales" area="tape">
          <TimeAndSales symbol={chartSymbol} />
        </Panel>
        <Panel title="Scanner" area="scanner">
          Scanner arrives in Phase 4.
        </Panel>
        <Panel title="News" area="news">
          News and catalysts arrive in Phase 5.
        </Panel>
      </main>
    </div>
  )
}
