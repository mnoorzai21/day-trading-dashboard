-- The ticker universe: every US common stock the scanner may watch.
CREATE TABLE tickers (
    symbol TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    exchange TEXT NOT NULL,
    updated_at TEXT NOT NULL
);