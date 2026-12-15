# Day Trading Dashboard

[![CI](https://github.com/mnoorzai21/day-trading-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/mnoorzai21/day-trading-dashboard/actions/workflows/ci.yml)

A private desktop dashboard for day trading: live market data, scanners, charts, Level 2, news and catalyst checks, risk-based orders, and a trade journal. Runs on Windows and macOS as an installable app, built entirely with free tools and data.

> **Status:** early development (Phase 1 of 9). Personal, educational project. Not financial advice.

## Planned features

- Live watchlist with VWAP, relative volume, and high/low of day
- Charts with automatic key levels (overnight, pre-market, previous day, opening range)
- Scanner with pre-market and overnight modes, plus alerts
- Level 2 and time & sales
- SEC filings watcher, catalyst scoring, and dilution flags
- Risk-based order sizing, bracket orders, and a daily loss lock
- Trade journal and performance stats

## Tech stack

| Layer | Tools |
| --- | --- |
| Backend | Python 3.11+, FastAPI, schwab-py |
| Data | SQLite, in-memory pub/sub |
| Frontend | React, Vite, TypeScript |
| Desktop | Tauri (Windows + macOS) |
| AI | Keyword rules + Ollama (local model) |
| CI | GitHub Actions |

## Project structure

```
backend/    Python backend: broker adapters, stream engine, scanner, risk engine
frontend/   React dashboard (Phase 2)
desktop/    Tauri desktop app and installers (Phase 8)
docs/       Architecture notes
```

## Getting started

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

Copy `.env.example` to `.env` and fill in your own values. Never commit `.env`.

## Configuration

Settings are loaded from environment variables or a `.env` file in the repo root (see `.env.example`).

| Setting | Default | Purpose |
| --- | --- | --- |
| `SCHWAB_APP_KEY`, `SCHWAB_APP_SECRET` | empty | Schwab Trader API credentials |
| `DATABASE_PATH` | `data/dashboard.sqlite3` | Local SQLite file (relative to repo root) |
| `DISPLAY_TIMEZONE` | empty | Empty = use this computer's local time zone |
| `RISK_PER_TRADE_PCT` | `0.5` | Account % risked per trade (must be > 0 and ≤ 5) |
| `MAX_DAILY_LOSS_R` | `3` | Daily loss limit in R before trading locks |
| `SCHWAB_REQUESTS_PER_MINUTE` | `110` | Max Schwab REST calls per minute (Schwab allows 120); extra calls wait their turn |
| `WATCHLIST` | `SPY,QQQ,AAPL,TSLA` | Symbols in the live watchlist |
| `MARKET_CONTEXT` | `SPY,QQQ,IWM,$VIX` | Symbols in the market context bar (`$` = index) |

Time handling: timestamps are stored in UTC, market sessions use New York time, and the screen shows your local time.

## Schwab login

The app uses the [Schwab Trader API](https://developer.schwab.com) (Individual). Create an app there with the callback URL `https://127.0.0.1:8182`, then put its Client ID and Client Secret in `.env` as `SCHWAB_APP_KEY` and `SCHWAB_APP_SECRET`.

```powershell
cd backend
python -m app.brokers.schwab.login           # log in once in the browser
python -m app.brokers.schwab.login --status  # see when the next login is needed
python -m app.brokers.schwab.quote AAPL MSFT SPY   # print live quotes
python -m app.brokers.schwab.stream AAPL SPY       # live metrics: % change, VWAP, HOD/LOD, RVol (Ctrl+C to stop)
```

- The access token (about 30 minutes) refreshes automatically.
- The refresh token lasts about 7 days. After that, run the login command again.
- The browser shows a certificate warning for `127.0.0.1:8182` during login. That's expected: it's your own computer receiving the login.
- The token is saved in `data/` (ignored by Git) and never committed.

## Run the API

```powershell
cd backend
uvicorn app.main:app --reload
```

The API runs only on this computer, at `http://127.0.0.1:8000`.

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | App, database, and Schwab login status |
| `GET /api/quotes?symbols=AAPL,MSFT` | Live quotes (up to 50 symbols; prices are exact decimal strings) |
| `GET /docs` | Interactive API documentation |
| `GET /api/live/status` | Live feed status (`streaming`, `error`, ...), watchlist, and subscriber count |
| `GET /api/live/snapshot` | Latest metrics for every watchlist symbol |
| `WS /ws/live` | WebSocket: a snapshot, then every metrics update in real time |
| `GET /api/live/config` | Which symbols are in the watchlist and in the market context bar |

The live feed starts with the API for the symbols in `WATCHLIST` (set `LIVE_FEED_ENABLED=false` to run without Schwab). Only origins in `ALLOWED_ORIGINS` may open the WebSocket.

## Run the dashboard

With the API running, in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The header shows live API, Schwab login, and live-data status, and the Watchlist updates in real time from `/ws/live` (prices flash green or red on each tick).

## Roadmap

| Phase | Scope |
| --- | --- |
| 1 | Setup, broker interface, Schwab auth |
| 2 | Market sessions, streaming, live watchlist |
| 3 | Charts, key levels, Level 2, time & sales |
| 4 | Scanner and alerts |
| 5 | News, catalysts, float, short interest |
| 6 | Orders and risk engine |
| 7 | Journal and stats |
| 8 | Polish, demo mode, desktop installers |
| 9 | Optional broker adapters (IBKR, Webull) |

## License

[MIT](LICENSE)

## Database

The backend stores market data in a local SQLite file (`backend/data/dashboard.sqlite3`).
It is created automatically and is never committed (`data/` is in `.gitignore`).

Schema changes are versioned SQL files in `backend/app/storage/migrations/`
(`0001_create_bars.sql`, `0002_...`). They run automatically when the API starts.
To run them by hand:

```powershell
cd backend
python -m app.storage.migrate
```
### Backfilling price history

Downloads 1-minute bars (last 10 days, including extended hours) and daily bars (last year)
for the watchlist and market context symbols:

```powershell
cd backend
python -m app.history.backfill
```

It is resumable: later runs only fetch bars newer than the last one stored.


After a backfill, the **Chart** panel shows candlesticks and volume for any watchlist symbol
(1m or 1d), read from the local database via `GET /api/bars`.

### Ticker universe

The scanner watches every US common stock. Refresh the list (about once a week, or after IPOs you care about) from the `backend` folder:

    python -m app.universe.refresh

### Float data

The 5 Pillars need each stock's float. Download it (about once a day; needs `MASSIVE_API_KEY` in `.env`) from the `backend` folder:

    python -m app.universe.floats

### Company country

The scanner shows each stock's headquarters country from SEC EDGAR (needs `SEC_USER_AGENT` in `.env`: your name and email, as the SEC asks). To look up symbols by hand, from the `backend` folder:

    python -m app.universe.countries NIO TEVA

## Credits

- Market data: [Charles Schwab Trader API](https://developer.schwab.com/)
- Charts: [TradingView Lightweight Charts™](https://www.tradingview.com/lightweight-charts/) (Apache 2.0)