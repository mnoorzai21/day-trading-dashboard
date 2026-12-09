import { Panel } from './components/Panel'
import { StatusBar } from './components/StatusBar'
import { useHealth } from './hooks/useHealth'

export default function App() {
  const health = useHealth()

  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">Day Trading Dashboard</h1>
        <StatusBar health={health} />
      </header>
      <main className="layout">
        <Panel title="Watchlist" area="watchlist">
          Live watchlist arrives in PR 16.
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
