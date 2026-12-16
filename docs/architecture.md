# Architecture

## Data flow

1. **Sources:** Schwab streamer (live quotes, Level 2, time & sales), Schwab REST (history, orders), SEC EDGAR (filings, shares outstanding), FINRA (short interest)
2. **Backend (Python, FastAPI):** auth and token manager, stream engine, scanner, catalyst scoring, risk engine
3. **Storage:** in-memory live state with pub/sub, SQLite for history and the journal
4. **App:** React dashboard inside a Tauri desktop app for Windows and macOS

## Broker adapter

Every broker implements one interface, so the rest of the app doesn't depend on any single broker.
- **Interface:** `backend/app/brokers/base.py` (`BrokerAdapter`): `connect`, `close`, `get_quotes`, `get_quote`, `get_history`, `stream_quotes`, `place_order`, `cancel_order`, `get_positions`, `get_account`
- **Shared models:** `backend/app/brokers/models.py`: `Quote`, `Bar`, `OrderRequest`, `Order`, `Position`, `Account`. Prices use `Decimal`, timestamps are UTC, and models are immutable.
- **Trading rules enforced in the models:** limit and stop prices must match the order type, and extended-hours orders must be limit orders.
- **Rate limiting:** all Schwab REST calls share one sliding-window `RateLimiter` (`backend/app/brokers/rate_limit.py`, default 110 per minute). When the window is full, calls wait for a free slot instead of failing. Streaming isn't rate limited.

| Adapter | Role |
| --- | --- |
| Schwab | Main broker: data and live orders |
| Alpaca | Paper trading for order tests |
| Interactive Brokers | Optional |
| Webull | Optional |

## Live state and feed

`backend/app/live/`:

- `state.py`: `LiveState` keeps the latest metrics per symbol (`snapshot()` for new screens) and publishes every update to subscribers (in-memory pub/sub). Each subscriber has a bounded queue that drops the oldest updates if it falls behind, and `async with state.subscribe()` always unsubscribes on exit.
- `feed.py`: `prepare_metrics()` loads ~14 days of 1-minute bars to build RVol profiles and seed today's metrics; `run_feed()` connects broker stream → metrics engine → live state.
- `service.py`: `LiveService` runs the feed as a background task while the API runs (started and stopped by the FastAPI lifespan) and reports its status and last error.
- `api/live.py`: `WS /ws/live` sends a snapshot, then every update; rejects unknown browser origins (cross-site WebSocket hijacking protection) with close code 1008.

## Market sessions (23/5)

| Session | Eastern | Pacific |
| --- | --- | --- |
| Overnight | 9:00 PM – 4:00 AM | 6:00 PM – 1:00 AM |
| Pre-market | 4:00 – 9:30 AM | 1:00 – 6:30 AM |
| Regular | 9:30 AM – 4:00 PM | 6:30 AM – 1:00 PM |
| After-hours | 4:00 – 8:00 PM | 1:00 – 5:00 PM |
| Daily pause | 8:00 – 9:00 PM | 5:00 – 6:00 PM |

The trading day resets at 5:00 PM PT.

Implemented in `backend/app/market/`:

- `sessions.py`: `current_session()`, `trade_date()`, and `trade_date_window()`, all computed in New York time with daylight saving handled by `zoneinfo`
- `calendar.py`: market holidays for 2026–2027 (update yearly from the NYSE calendar). Early-close days are not yet modeled.
- `metrics.py`: running metrics per symbol: % change, spread %, VWAP (regular session, from new volume on each quote), distance from VWAP, high/low of day, and pre-market high/low. Can be seeded from 1-minute bars when starting mid-day; resets each trading day.
- `rvol.py`: time-of-day relative volume. Builds an average cumulative volume profile by minute for pre-market, regular, and after-hours sessions from ~10 days of 1-minute bars; RVol = today's session volume / normal volume by this minute. The overnight session is not profiled.

## Principles

- **Private by default:** live market data stays on this computer and is never redistributed.
- **No secrets in Git:** `.env` during development, the OS keychain in the desktop app.
- **Risk rules in code:** position sizing and the daily loss lock are enforced by the app.

## Frontend

`frontend/` (React + TypeScript + Vite):

- `api/`: TypeScript types that mirror the backend models (decimals arrive as strings) and small fetch helpers
- `hooks/useHealth.ts`: polls `/health` every 15 s
- `hooks/useLiveMetrics.ts`: WebSocket to `/ws/live`; applies the snapshot and updates, reconnects with backoff (1, 2, 5, 10 s)
- `live/rows.ts`: immutable row updates; tracks price direction and a tick counter that restarts the flash animation
- `components/`: `StatusBar`, `MarketBar` (SPY, QQQ, IWM, VIX; VIX colors inverted because rising VIX means fear), `Panel`, `Watchlist`
- `hooks/useLiveConfig.ts`: loads `/api/live/config` once the live connection is open; the backend decides which symbols go where
- In development, Vite proxies `/api`, `/health`, and `/ws` to the backend, so the browser talks to one origin.

## Storage

- **SQLite** in WAL mode, one local file, zero setup.
- **Migrations:** numbered SQL files (`NNNN_name.sql`), each applied once inside its own
  transaction and recorded in `schema_migrations`. A failed migration rolls back completely.
  They run on API startup, and running them again is a no-op.
- **Bars table:** primary key `(symbol, timeframe, start)`, `WITHOUT ROWID`.
  Prices are stored as TEXT so `Decimal` values round-trip exactly (no float rounding).
  Times are stored as UTC ISO strings, so they sort correctly as text.
- **BarStore:** `save()` upserts (a re-fetched bar replaces the old one), `load()` uses a
  half-open range `[start, end)`, and `latest_start()` tells the backfill job where to resume.

## History backfill

- `app/history/backfill.py` fetches bars through the `BrokerAdapter` interface, so it works
  with any broker and is tested with a fake one.
- **Resumable:** starts from `BarStore.latest_start()` and fetches that bar again, because it
  may have been saved before the minute closed. The upsert replaces it.
- **Range filter:** Schwab returns at least a full day of minute bars even for short requests,
  so only bars in `[start, now)` are kept.
- **Failure isolation:** one failing symbol is logged and reported, and the rest continue.
  The command exits with code 1 if anything failed.

## Chart panel

- **Backend:** `GET /api/bars?symbol=&timeframe=&start=&end=` reads `BarStore`. It is a plain
  `def` endpoint, so blocking SQLite runs in FastAPI's thread pool, not on the event loop that
  streams live quotes. Missing `start` defaults to a recent window per timeframe; times without a
  timezone are rejected.
- **Frontend:** `useBars` fetches with an `AbortController`, so switching symbols quickly can't
  draw stale data. `PriceChart` creates the lightweight-charts canvas once and only calls
  `setData` afterward. Prices stay exact strings in the API and become numbers only for drawing.
- **Tests:** jsdom has no canvas, so `createChart` is replaced by a fake that records calls;
  the rest of the library stays real.
  - **Levels** (`lib/levels.ts`): pre-market high/low (4:00–9:30 ET) and a cumulative VWAP over the
  regular session (9:30–16:00 ET), computed from 1m bars in New York time with
  `Intl.DateTimeFormat`, so they appear any time of day and handle daylight saving time.
  VWAP is a line series; pre-market levels are dashed price lines, removed and redrawn on change.
- **Indicators** (`lib/indicators.ts`): SMA (running sum, O(1) per bar), EMA seeded with the SMA
  of its first N values, and MACD (12, 26, 9). Results line up with the bars, with `null` during
  the warm-up so no line starts at a fake value. EMA 9/20 and SMA 200 overlay the price pane;
  MACD draws in a second pane of the same chart, so zoom and crosshair stay in sync.
  - **Key levels** (`lib/levels.ts`): previous day high/low/close (regular session of the latest
  earlier date with regular-session bars, so weekends and holidays need no calendar), overnight
  high/low (20:00 ET the evening before → 4:00 ET), pre-market high/low and a 5-minute opening
  range. The 1m window is 5 days so the previous trading day is always complete; the chart opens
  zoomed to the last ~600 bars.
  - **Chart times:** lightweight-charts has no time zones and starts days at UTC midnight, so the
  chart gets wall-clock times (`toChartTime`): intraday bars are shifted by the viewer's UTC offset
  (per bar, so daylight saving is handled), and daily bars sit at midnight of their New York trading
  date. The chart zooms once per symbol and timeframe, after every series has its data.
- **Daily bars:** Schwab stamps an unfinished day at midnight New York and a finished day at
  midnight Chicago, which created two rows per day. `parse_candles` now pins daily bars to midnight
  New York; migration `0002` deleted the old daily bars so the backfill reloaded a clean year.
  `lastPerTime` and `ChartErrorBoundary` keep any remaining bad data from crashing the dashboard.
  - **Live candles:** the chart symbol's quotes from `/ws/live` extend the stored 1m bars in the
  browser (`applyTick`): same minute → update high/low/close/volume; new minute → new bar; earlier
  minute → ignored. Volume per update is the change in the day's running total. 5m bars are built
  from the live 1m bars, so they move too; daily bars stay as stored. `useLiveBars` updates its
  state during render when its inputs change (React's alternative to an effect for this case).
- **Bad prints:** a lone odd trade far from the price (issue #36) is trimmed back to its
  candle's body for display, before the levels, VWAP and moving averages are computed. A wick
  counts as a bad print only when it reaches past its body and both neighbours by more than 6
  typical bar ranges and at least 0.5% of the price, on no more than 2× typical volume, so real
  news spikes (big volume) and moves the next bar confirms are kept. Stored bars are unchanged.

## Level 2 (order book)

Findings from live tests (Dec 10, 2026):

- Schwab streams **whole** book snapshots (`NASDAQ_BOOK`, `NYSE_BOOK`) about once per second, with
  ~10–15 price levels per side, each with total size (shares) and the venues quoting there.
- **Which book:** a symbol's real montage comes from its listing exchange. `NYSE_BOOK` sends nothing
  for Nasdaq-listed symbols (AAPL, TSLA); for NYSE Arca-listed SPY, `NASDAQ_BOOK` shows only Nasdaq
  plus far-away market makers. Rule: use `NYSE_BOOK` when it sends data for a symbol, else
  `NASDAQ_BOOK`.
- **One streaming connection per account:** a second login closes the first (`1000 (OK)`). Level 1
  and Level 2 must share the live service's single connection, and subscription changes are applied
  inside its read loop. Running `python -m app.brokers.schwab.stream` while the API server runs will
  disconnect the server's feed.
- `parse_book()` (`app/brokers/schwab/book.py`) turns one book entry into an `OrderBook`: exact
  `Decimal` prices via `str()`, uppercase venues, best prices first on both sides.
  - **Streaming design:** `SchwabBroker.stream_market(symbols, focus)` carries Level 1 quotes and
  Level 2 books on the one connection. `BookFocus` holds the wanted symbol; the WebSocket endpoint
  sets it, and only the stream loop acts on it (between messages), so no two tasks use the
  connection. Each connection tracks what it has subscribed, so after a reconnect the book is
  re-subscribed automatically. Late books for a previous symbol are dropped; `BookPicker` applies
  the NYSE-vs-NASDAQ rule.
- **`BookHub`** (`app/live/books.py`): books go to watchers of their symbol; the newest watcher sets
  the focus, which returns to the previous watcher (or clears) when it leaves. Queues hold 5
  snapshots and drop the oldest, since only the newest book matters.
- **Endpoint:** `/ws/book/{symbol}` (same origin allowlist as `/ws/live`) sends
  `{"type": "book", "data": OrderBook}` messages. `stream_quotes()` remains as a quotes-only
  wrapper for the CLI.
  - **Frontend panel:** `App` owns the chart's symbol (lifted state), so the chart and the
  `Level2` panel always show the same symbol. `useBook(symbol)` opens `/ws/book/{symbol}`,
  reconnects with the same backoff as `/ws/live`, and tags state with its URL, so a book for a
  previous symbol is never shown under a new one. The panel shows 10 levels per side with one size
  scale for both sides, highlights the inside market, and pads prices to 2 decimals without
  rounding sub-penny quotes.
  
## Time & Sales (approximate tape)

- Schwab's streamer has **no time-and-sales service** (schwab-py 1.x has no such stream), so trades
  are inferred from Level 1 quotes by `TapeBuilder` (`app/market/tape.py`): when a symbol's total
  volume rises, a trade happened, with size = the volume increase and price = the last price.
- **Side:** at or above the previous quote's ask = buy, at or below its bid = sell, otherwise mid.
  The previous quote is used because a lifted ask usually moves the next quote up.
- **Granularity:** Schwab sends Level 1 about once per second, so each print sums roughly one
  second of trading (verified live, Dec 11). It shows buying vs. selling pressure, not every tick.
- `TapeHub` (`app/live/tape.py`) keeps the last 200 prints per watchlist symbol;
  `/ws/tape/{symbol}` sends them as a snapshot, then each new trade.

  ## Dashboard layout

- **Resizable panels:** the dashboard uses `react-resizable-panels` (v4). Nested groups split the
  screen into rows (workspace / news), columns (left / right) and the panels inside each column.
  Every border between two panels can be dragged with the mouse, or focused and moved with the
  arrow keys.
- **Saved layout:** each group saves its sizes to `localStorage` (`dashboard:rows`,
  `dashboard:columns`, `dashboard:left`, `dashboard:right`), so the layout comes back after a
  reload. Clearing those keys restores the defaults.
- **Slots:** `DashboardLayout` only decides where things go. `App` passes each panel in as a
  prop, so App still owns all the data and the layout stays easy to test.
- **Sizing:** panels fill their slot (`height: 100%`, `min-height: 0`) and scroll inside when
  their content is taller, so the page itself never scrolls.

  ## Ticker universe

- **Source:** the free Nasdaq Trader symbol directory, `nasdaqlisted.txt` and `otherlisted.txt`,
  which together list every US-listed security and are refreshed each business day.
- **Filter:** only common stock is kept. ETFs, test issues, warrants, units, rights, preferreds
  and symbols with special characters (`BRK.A`, `ABC$A`) are dropped. About 5,900 stocks remain.
- **Storage:** the `tickers` table (migration 0003). Each refresh replaces the whole list in one
  transaction, so readers never see a half-written table.
- **Safety check:** a download that parses to fewer than 2,000 stocks is treated as broken, and
  the old list is kept.
- **Scope:** price, gain and relative volume change every second, so the scanner engine filters
  on those against live quotes. The universe only answers "which stocks exist?"

  ## Scanner

- **Sweep:** a background `ScannerService` quotes the whole ticker universe every 30 seconds in
  batches of 500 symbols (about 12 Schwab requests). Every call goes through the shared rate
  limiter, so the scanner can't starve the charts or the live feed.
- **Engine:** `scan(quotes, criteria)` is a pure function. `Criteria` fields set to `None` don't
  filter, so every preset is data rather than code. Matches are sorted biggest gain first.
- **Presets:** 5 Pillars (price $1–$20, up 20%+, RVol 5×+; the default), Early movers (the same
  pillars at the start of a move: up 10%+, plus 500K+ shares, a spread of 1% or less and up 2%+
  in the last 5 minutes) and Pre-market gappers ($1–$20, up 10%+, 100K+ shares). Each sweep
  fetches the quotes once and filters them with every preset, so presets cost no extra Schwab
  calls. `GET /api/scanner?preset=<id>` returns one preset's matches; `GET /api/scanner/presets`
  lists them. The panel remembers the last preset in `localStorage`.
- **5-minute move:** the service keeps the last ~20 minutes of sweeps (40 at most) and compares
  each stock's price with the newest sweep at least 5 minutes old. Early movers stays empty for
  the first 5 minutes after the backend starts.
- **Float:** 5 Pillars and Early movers need a float under 20M shares (from the `floats`
  table, read once per sweep). An **unknown** float passes and shows as an amber "?": many
  foreign small caps have no float data and are often the day's biggest movers, so they stay
  visible for the trader to check.
- **Spread:** (ask − bid) as a percent of the midpoint, so the 1% rule is fair at every price.
- **Scanner RVol:** today's volume ÷ the 10-day average daily volume from Schwab's quote
  response. It is a full-day ratio, so it runs low early in the session. The watchlist's
  time-of-day RVol needs stored history per symbol, which the scanner doesn't have for
  5,900 stocks.
- **API:** `GET /api/scanner` returns the latest sweep. The panel polls it every 5 seconds
  (REST, because the data changes only every 30 seconds) and checks the response shape before
  using it, so a bad response shows "offline" instead of crashing the dashboard.
- **Failure handling:** if a sweep fails, the status turns `error`, the reason is logged and
  the scanner retries after 30 seconds. The last good results stay on screen.
- **Near misses (5 Pillars):** a stock that fails exactly one pillar, by a little: price within
  25% outside $1–$20, a gain of at least 15%, RVol of at least 3.75x, or a float up to 25M. An
  unknown float never counts as a miss; missing news counts only when the stock is up 30%+.
  `near_miss()` is pure; the rows are built once per sweep and shared by every preset's
  matches and near misses. The panel lists them under their own divider with an amber tag for
  the missed pillar and the detail on hover.

## Click to chart

- **Scanner → chart:** clicking a scanner row sets the chart symbol, so the chart, Level 2 and
  Time & Sales all follow it. The row for the chart's symbol is highlighted.
- **One extra stream symbol:** the stream always carries the watchlist. When the focused symbol
  isn't on it, the stream loop ADDs that one symbol to Level 1 and UNSUBSCRIBEs it when the
  focus moves on (never SUBS, which would replace the whole watchlist). After a reconnect it is
  added again, like the book.
- **Bars on demand:** `/api/bars?fill=true` fetches missing or stale bars from Schwab before
  answering (only the part after the newest stored bar) and saves them. A symbol that was never
  backfilled still charts, and watchlist charts get their small gaps filled. If Schwab fails,
  the stored bars are returned and a warning is logged.

## Float data

- **Source:** Massive's (formerly Polygon.io) float endpoint, free Basic plan. Every listed
  security comes in 5,000-row pages (about 7,000 rows, 2 calls), with a 13-second pause between
  pages for the free plan's 5 calls per minute.
- **Storage:** the `floats` table (migration 0004), separate from `tickers`, so each refreshes on
  its own schedule. Each refresh replaces the whole set in one transaction.
- **Safety check:** a download with fewer than 2,000 floats is treated as broken, and the old
  floats are kept.
- **Key safety:** Massive takes the API key in the URL, so request errors are re-raised with only
  the status code (`from None`); the URL with the key never reaches the terminal or a log.

## Company country

- **Source:** SEC EDGAR, free and keyless. Every US-listed company, foreign ones included, files
  with the SEC. SEC's ticker list maps a symbol to its CIK; the company's record holds its
  business address (the mailing address is the fallback). Requests send `SEC_USER_AGENT`, as
  the SEC asks, and pause 0.2 s apart (the SEC allows 10 per second).
- **Two address formats:** older records keep the place in `stateOrCountry` /
  `stateOrCountryDescription`, newer ones in `countryCode` / `country`. Both are read. Two-letter
  codes are US states; EDGAR's foreign codes contain a digit (`F4` = China). Common countries get
  an ISO badge (`CN`, `HK`, `IL`...); others show their name only.
- **Storage:** the `companies` table (migration 0005), one row per symbol, looked up once. An
  unknown country is retried after 7 days. `python -m app.universe.countries NIO TEVA` looks
  symbols up again by hand.
- **In the scanner:** after each sweep, the countries of new matches (from any preset, 5 Pillars
  first) are looked up, at most 10 per sweep, in a worker thread (`asyncio.to_thread`) so the
  event loop never waits on the SEC. A failed lookup never stops the scan. The API joins the
  stored country onto each row; the engine stays pure (quotes in, matches out).

## News

- **Source:** Alpaca's news (Benzinga and other sources), free with an Alpaca account. Keys come
  from `.env` and travel only in request headers or the stream's auth message, never in a URL.
- **Storage:** `news` (one row per article, keyed by Alpaca's id, so a repeat is an update) and
  `news_symbols` (one row per article and symbol, indexed by symbol), migration 0006.
- **Catch-up then stream:** on start and after any disconnect, REST pages (50 at a time) fill in
  everything since the newest stored article (at most 3 days back); then the WebSocket stream
  delivers new articles live. The stream login follows Alpaca's order: `connected`, auth,
  `authenticated`, then subscribe to all symbols (`*`).
- **One stream per account:** if another program holds it (error 406), the service polls REST
  every 30 s and tries the stream again every 5 minutes, so news is at most ~30 s late instead
  of missing. Other failures back off 1, 2, 5, 10, 30, then 60 s; a good login resets that.
- **API:** `GET /api/news?symbol=PPCB&hours=72` returns a symbol's recent articles; without a
  symbol, the newest articles for any symbol. Both include the service status.
- **Known limit:** worldwide sources can reuse a US ticker for an unrelated foreign company, so a
  headline's source is shown alongside it (next PR).
- **The 5th pillar:** each sweep reads every symbol's newest article time from the last 3 days
  in one `GROUP BY` query, so the engine checks news for all ~5,900 stocks at once. "Today"
  starts at 4:00 AM New York time. 5 Pillars needs news from today; Early movers accepts up to
  3 days and splits its rows into today's news, then "Still running on older news". Only
  matched symbols get their headline text looked up. The panel's News column shows the
  article's age (green today, amber older) with the headline and source on hover.
- **News panel:** two tabs, the chart symbol's news (last 3 days) and the market's newest, polled
  every 15 s with the same type-guarded fetch as the scanner. Headlines open the article in a new
  tab (`rel="noreferrer noopener"`); a symbol badge charts that stock. The status shows Live,
  Polling (the 406 fallback) or Error with the reason on hover.
- **Catalyst classifier:** each headline gets a catalyst type and tone from keyword phrases
  (whole words, case-insensitive), computed on the fly, so new keywords apply to every stored
  article. Negative rules (offering, dilution, reverse split, delisting, bankruptcy, lawsuit...)
  are checked first, so "Offering to Fund FDA Trial" counts as an offering. The scanner flags
  negative news with a red ⚠; the News panel tags each headline by tone. The alerts skip
  negative news.

## Watchlist across the day

- **Rollover at 8:00 PM ET:** overnight trading belongs to the next trading day, so the metrics
  start fresh then (issue #14).
- **Carry-over:** until the new day's regular session trades (overnight and pre-market), the
  watchlist shows the previous trading day's regular-session VWAP, high and low, dimmed and
  italic, with a "From Dec 15" tooltip (`levels_from`). The live feed replays the previous
  trading day's bars at startup, so this works even when the backend starts before the open.
- **RVol:** empty ("–") until the current session has volume, instead of "0.00x".

## Alerts

- **Two kinds:** **🟢 Early mover**, when a stock first enters Early movers with today's news,
  and **⭐ 5 Pillars**, when a stock passes all 5 pillars with news at most 60 minutes old. Both
  skip negative news (the catalyst classifier). A 5 Pillars stock with older news isn't
  recorded, so fresh news later that day still alerts. (The earlier "news on a 3-pillar stock"
  alert was removed for simplicity.)
- **Checkboxes:** the Alerts tab has one checkbox per kind (saved in `localStorage`); every alert
  is listed, but only checked kinds chime and pop up.
- **No noise:** once per (kind, symbol, trading day); the first sweep after startup only records
  what's already there, so opening the app doesn't fire a burst.
- **Delivery:** the backend keeps the last 200 alerts with increasing ids; the dashboard asks
  `GET /api/alerts?after=<last id>` and shows only new ones. `latest_id` lets a new client start
  from "now".
- **In the dashboard:** `useAlerts` (in App, so it runs whatever tab is open) polls every 5 s and
  starts from `latest_id`, so opening the page never replays old alerts. Each new alert plays a
  two-note chime (Web Audio, generated in code) and shows a desktop notification; clicking it
  focuses the dashboard and charts the stock. Browsers allow sound and notifications only after
  a click, so the Alerts tab has an "Enable alerts" button, then "Send a test alert". Identical
  titles replace each other (`tag`) instead of stacking.