import { useState } from 'react'
import { ChartPanel } from './components/ChartPanel'
import { DashboardLayout } from './components/DashboardLayout'
import { Level2 } from './components/Level2'
import { MarketBar } from './components/MarketBar'
import { Panel } from './components/Panel'
import { StatusBar } from './components/StatusBar'
import { TimeAndSales } from './components/TimeAndSales'
import { Watchlist } from './components/Watchlist'
import { useHealth } from './hooks/useHealth'
import { Scanner } from './components/Scanner'
import { useLiveConfig } from './hooks/useLiveConfig'
import { useLiveMetrics } from './hooks/useLiveMetrics'
import { useAlerts } from './hooks/useAlerts'
import { useWatchlist } from './hooks/useWatchlist'
import { useMarketClock } from './hooks/useMarketClock'
import { useFeedState } from './hooks/useFeedState'
import { useSchwabLogin } from './hooks/useSchwabLogin'
import { NewsPanel } from './components/NewsPanel'
import { PositionSize } from './components/PositionSize'
import { SettingsDialog } from './components/SettingsDialog'
import { pickRows } from './live/rows'

export default function App() {
  const health = useHealth()
  const live = useLiveMetrics()
  const config = useLiveConfig(live.status === 'open')
  // The config's list at first, then the backend's answer after each add or remove
  const watchlist = useWatchlist(config?.watchlist)
  const watched = watchlist.symbols
  // The session right now (the live metrics only know their last quote's session)
  const clock = useMarketClock()
  // Whether the backend's stream from Schwab works (the "Live" badge is browser ↔ backend)
  const feed = useFeedState()
  // The "Renew" button next to the Schwab badge
  const schwabLogin = useSchwabLogin()
  const [settingsOpen, setSettingsOpen] = useState(false)

  // The chart's symbol lives here, so the Level 2 panel can follow the chart.
  const [picked, setPicked] = useState<string | null>(null)
  // Alerts poll all the time, whatever tab is open; clicking one charts its stock
  const alerts = useAlerts(setPicked)
  const chartSymbol = picked ?? watched?.[0] ?? 'SPY'

  const watchlistRows = watched ? pickRows(live.rows, watched) : live.rows

  return (
    <div className="app">
      <header className="app-header">
        <h1 className="app-title">Day Trading Dashboard</h1>
        <div className="header-right">
          <StatusBar health={health} live={live.status} feed={feed} schwabLogin={schwabLogin} />
          <button
            type="button"
            className="settings-button"
            aria-label="Settings"
            title="Settings: API keys"
            onClick={() => setSettingsOpen(true)}
          >
            ⚙
          </button>
        </div>
      </header>
      {settingsOpen && <SettingsDialog onClose={() => setSettingsOpen(false)} />}
      <MarketBar symbols={config?.market_context ?? []} rows={live.rows} />
      <main className="layout">
        <DashboardLayout
          watchlist={
            <Panel title="Watchlist">
              <Watchlist
                rows={watchlistRows}
                status={live.status}
                symbols={watched}
                market={clock}
                onAdd={watchlist.add}
                onRemove={watchlist.remove}
                busy={watchlist.busy}
                error={watchlist.error}
              />
            </Panel>
          }
          chart={
            <Panel title="Chart">
              <ChartPanel
                symbols={watched ?? []}
                symbol={chartSymbol}
                onSymbolChange={setPicked}
                latest={live.rows[chartSymbol]?.metrics}
              />
            </Panel>
          }
          sizing={
            <Panel title={`Position size · ${chartSymbol}`}>
              <PositionSize symbol={chartSymbol} metrics={live.rows[chartSymbol]?.metrics} />
            </Panel>
          }
          scanner={
            <Panel title="Scanner">
              <Scanner
                selected={chartSymbol}
                onSelect={setPicked}
                watched={watched}
                onWatch={watchlist.add}
              />
            </Panel>
          }
          level2={
            <Panel title="Level 2">
              <Level2 symbol={chartSymbol} />
            </Panel>
          }
          tape={
            <Panel title="Time & Sales">
              <TimeAndSales symbol={chartSymbol} />
            </Panel>
          }
          news={
            <Panel title="News">
              <NewsPanel symbol={chartSymbol} onSelect={setPicked} alerts={alerts} />
            </Panel>
          }
        />
      </main>
    </div>
  )
}
