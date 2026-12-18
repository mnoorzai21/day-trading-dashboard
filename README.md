# Day Trading Dashboard

[![CI](https://github.com/mnoorzai21/day-trading-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/mnoorzai21/day-trading-dashboard/actions/workflows/ci.yml)

A real-time day trading dashboard for small-cap momentum stocks. It scans every US common stock every 30 seconds for the **5 Pillars** setup, streams live quotes, charts, Level 2 and Time & Sales from the Schwab Trader API, classifies breaking news, and alerts with sound and desktop notifications. Built with Python (FastAPI) and React (TypeScript), entirely with free tools and data.

**Live demo:** [day-trading-dashboard-three.vercel.app](https://day-trading-dashboard-three.vercel.app/) (runs in the browser on simulated data, no keys needed)

![The dashboard in demo mode: watchlist, chart with key levels, scanner, Level 2, Time & Sales and news](docs/screenshots/dashboard.png)

> Personal, educational project. Not financial advice.

## Features

- **5 Pillars scanner:** sweeps about 5,800 US stocks every 30 seconds for price $1–$20, up 20%+, relative volume 5x+, float under 20M and fresh news. Also shows **near misses** (one pillar missed by a little, with the reason) and an **Early movers** preset that catches stocks moving in the last 5 minutes.
- **Alerts:** a sound and a desktop notification when a stock passes all 5 Pillars with positive news 1–60 minutes old, or first shows up in Early movers. Each fires once per stock per day; checkboxes pick which ones you get.
- **News and catalysts:** a live news stream with REST catch-up. Headlines are tagged by catalyst (FDA, earnings, contract, offering...) and negative news is flagged ⚠.
- **Live watchlist:** last, change, VWAP and distance from VWAP, high/low of day, relative volume and session, updating in real time over a WebSocket.
- **Charts:** 1m, 5m and 1d candles with VWAP, EMA 9/20, SMA 200 and MACD, plus automatic levels (pre-market high/low, opening range). Bad prints are trimmed.
- **Level 2 and Time & Sales** for the focused symbol, with large prints highlighted.
- **Company data:** float shares and headquarters country (a badge next to the symbol; unknown floats show "?").
- **Demo mode:** the whole dashboard runs in the browser on simulated data, so it can be shown publicly without any API keys.

![5 Pillars scanner with near misses, and a news-driven move on the chart](docs/screenshots/scanner-chart.png)

## Architecture

```mermaid
flowchart LR
  subgraph Sources[Data sources]
    S[Schwab Trader API<br/>quotes, streaming, bars]
    A[Alpaca<br/>news stream]
    M[Massive<br/>float shares]
    E[SEC EDGAR<br/>company country]
  end
  subgraph Backend[FastAPI backend]
    L[Live feed<br/>metrics, tape, book]
    SC[Scanner<br/>every 30 s]
    N[News service<br/>catalyst tags]
    AL[Alert center]
    DB[(SQLite)]
  end
  subgraph Frontend[React dashboard]
    UI[Watchlist, chart, scanner,<br/>Level 2, Time & Sales, news]
  end
  S --> L
  S --> SC
  A --> N
  M --> DB
  E --> DB
  N --> DB
  DB --> SC
  SC --> AL
  N --> AL
  L -- WebSockets --> UI
  SC -- REST --> UI
  N -- REST --> UI
  AL -- REST --> UI
```

In demo mode, the frontend swaps the browser's `fetch` and `WebSocket` for in-browser simulators, so the same UI code runs with no backend at all.

## Engineering highlights

- **One Schwab stream, many uses.** Schwab allows one streaming connection. The live feed shares it between the watchlist and the focused symbol, adding and removing the focused symbol's Level 1 subscription without replacing the others.
- **Exact prices.** Prices travel as decimal strings from the broker to the screen, so nothing is lost to floating-point rounding.
- **Scanner presets are data.** Each preset is a set of criteria (unset = no filter), and every sweep builds its rows once and matches them against all presets.
- **Resilient news.** News streams over a WebSocket with a REST catch-up on start. If the connection limit is hit, it falls back to polling every 30 seconds and retries the stream every 5 minutes.
- **No duplicate alerts.** Alerts are primed on the first sweep (no flood at startup) and fire once per kind, stock and trading day.
- **Safe network boundaries.** The frontend checks every API response with type guards before using it. The backend reads keys as secret values and never logs request URLs that contain a key.
- **Testable by design.** Clocks, network calls and data sources are injected, so tests can control time and fake any service. The demo simulator is deterministic (seeded, clock-driven), so tests can check every candle and every 5 Pillars row.

## Tech stack

| Layer | Tools |
| --- | --- |
| Backend | Python 3.11, FastAPI, pydantic, schwab-py, websockets |
| Data | SQLite with versioned migrations |
| Frontend | React, TypeScript, Vite, TradingView Lightweight Charts, react-resizable-panels |
| Tests | pytest, ruff, Vitest, Testing Library, ESLint, Prettier |
| CI | GitHub Actions |
| Desktop (planned) | Tauri (Windows + macOS) |

## Try the demo locally

No keys and no backend needed:

```powershell
cd frontend
npm install
npm run dev:demo
```

Open http://localhost:5173. Prices move, news arrives, and two alerts fire within the first minute (click anywhere first so the browser allows the alert sound).

## Run it for real

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Copy `.env.example` to `.env` in the repo root and fill in your own values. Never commit `.env`.

### 2. Schwab login

The app uses the [Schwab Trader API](https://developer.schwab.com) (Individual). Create an app there with the callback URL `https://127.0.0.1:8182`, then put its Client ID and Client Secret in `.env` as `SCHWAB_APP_KEY` and `SCHWAB_APP_SECRET`.

```powershell
cd backend
python -m app.brokers.schwab.login           # log in once in the browser
python -m app.brokers.schwab.login --status  # see when the next login is needed
```

- The access token (about 30 minutes) refreshes automatically.
- The refresh token lasts about 7 days. After that, run the login command again.
- The browser shows a certificate warning for `127.0.0.1:8182` during login. That's expected: it's your own computer receiving the login.
- The token is saved in `data/` (ignored by Git) and never committed.

### 3. Data refreshes

From the `backend` folder:

```powershell
python -m app.universe.refresh       # ticker list: about once a week
python -m app.universe.floats        # float shares: once a day (needs MASSIVE_API_KEY)
python -m app.history.backfill       # price history; resumable
```

### 4. Start the API and the dashboard

```powershell
cd backend
uvicorn app.main:app --reload
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The API and the dashboard listen only on this computer.

## Configuration

Settings come from environment variables or the `.env` file in the repo root (see `.env.example`).

| Setting | Default | Purpose |
| --- | --- | --- |
| `SCHWAB_APP_KEY`, `SCHWAB_APP_SECRET` | empty | Schwab Trader API credentials |
| `ALPACA_API_KEY`, `ALPACA_API_SECRET` | empty | Alpaca news stream |
| `MASSIVE_API_KEY` | empty | Float shares |
| `SEC_USER_AGENT` | empty | Your name and email, as SEC EDGAR asks |
| `DATABASE_PATH` | `data/dashboard.sqlite3` | Local SQLite file (relative to repo root) |
| `DISPLAY_TIMEZONE` | empty | Empty = this computer's time zone |
| `SCHWAB_REQUESTS_PER_MINUTE` | `110` | Max Schwab REST calls per minute (Schwab allows 120) |
| `WATCHLIST` | `SPY,QQQ,AAPL,TSLA` | Symbols in the live watchlist |
| `MARKET_CONTEXT` | `SPY,QQQ,IWM,$VIX` | Symbols in the market context bar (`$` = index) |
| `LIVE_FEED_ENABLED` | `true` | `false` runs the API without the Schwab stream |
| `RISK_PER_TRADE_PCT` | `0.5` | Account % risked per trade (for the planned order tools) |
| `MAX_DAILY_LOSS_R` | `3` | Daily loss limit in R (for the planned order tools) |

Timestamps are stored in UTC, market sessions use New York time, and the screen shows your local time.

## API

Interactive docs at `http://127.0.0.1:8000/docs` while the API runs.

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | App, database and Schwab login status |
| `GET /api/live/config` | Watchlist and market context symbols |
| `WS /ws/live` | Live metrics: a snapshot, then every update |
| `WS /ws/tape/{symbol}` | Time & Sales for one symbol |
| `WS /ws/book/{symbol}` | Level 2 for one symbol |
| `GET /api/bars?symbol=&timeframe=&fill=` | Price history (`fill=true` fetches missing bars first) |
| `GET /api/scanner/presets` | Scanner presets |
| `GET /api/scanner?preset=` | A preset's latest matches and near misses |
| `GET /api/news?symbol=&limit=` | One symbol's news, or the newest for all |
| `GET /api/alerts?after=` | Alerts newer than an id |
| `GET /api/quotes?symbols=` | Quotes for up to 50 symbols |

## Tests

```powershell
cd backend; pytest; ruff check .
cd frontend; npm run lint; npm run typecheck; npm test
```

CI runs both on every pull request. `main` is protected: every change goes through a pull request.

## Database

Market data lives in a local SQLite file (`data/dashboard.sqlite3`), created automatically and never committed. Schema changes are versioned SQL files in `backend/app/storage/migrations/` that run when the API starts (or by hand with `python -m app.storage.migrate`).

## Roadmap

| Phase | Scope | Status |
| --- | --- | --- |
| 1 | Setup, broker interface, Schwab auth | Done |
| 2 | Market sessions, streaming, live watchlist | Done |
| 3 | Charts, key levels, Level 2, Time & Sales | Done |
| 4 | Scanner and alerts | Done |
| 5 | News, catalysts, float, country | Done |
| 6 | Orders and risk engine | Planned |
| 7 | Journal and stats | Planned |
| 8 | Polish, demo mode, desktop installers | Demo mode done; deploy and installers next |
| 9 | Optional broker adapters (IBKR, Webull) | Planned |

## License

[MIT](LICENSE)

## Credits

- Market data: [Charles Schwab Trader API](https://developer.schwab.com/)
- News: [Alpaca](https://alpaca.markets/)
- Float data: [Massive](https://massive.com/)
- Company data: [SEC EDGAR](https://www.sec.gov/edgar)
- Charts: [TradingView Lightweight Charts™](https://www.tradingview.com/lightweight-charts/) (Apache 2.0)