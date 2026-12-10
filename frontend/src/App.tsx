import { ChartPanel } from './components/ChartPanel'
import { MarketBar } from './components/MarketBar'
import { Panel } from './components/Panel'
import { StatusBar } from './components/StatusBar'
import { Watchlist } from './components/Watchlist'
import { useHealth } from './hooks/useHealth'
import { useLiveConfig } from './hooks/useLiveConfig'
import { useLiveMetrics } from './hooks/useLiveMetrics'
import { pickRows } from './live/rows'

export default function App() {
  const health = useHealth()
  const live = useLiveMetrics()
  const config = useLiveConfig(live.status === 'open')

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
          <ChartPanel symbols={config?.watchlist ?? []} />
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
