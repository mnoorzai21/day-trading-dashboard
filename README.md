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

Time handling: timestamps are stored in UTC, market sessions use New York time, and the screen shows your local time.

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