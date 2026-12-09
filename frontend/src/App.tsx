import { Panel } from './components/Panel'
import { StatusBar } from './components/StatusBar'
import { Watchlist } from './components/Watchlist'
import { useHealth } from './hooks/useHealth'
import { useLiveMetrics } from './hooks/useLiveMetrics'

export default function App() {
  const health = useHealth()
  const live = useLiveMetrics()

  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">Day Trading Dashboard</h1>
        <StatusBar health={health} live={live.status} />
      </header>
      <main className="layout">
        <Panel title="Watchlist" area="watchlist">
          <Watchlist rows={live.rows} status={live.status} />
        </Panel>
        <Panel title="Chart" area="chart">
          Charts arrive in Phase 3.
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
