-- Price bars (open, high, low, close, volume): one row per symbol, timeframe, and bar start.
-- Prices are TEXT so exact decimal values are kept (no float rounding).
-- Times are UTC in a fixed format (2026-12-09T14:30:00Z), so text order = time order.
CREATE TABLE bars (
    symbol    TEXT    NOT NULL,
    timeframe TEXT    NOT NULL,
    start     TEXT    NOT NULL,
    open      TEXT    NOT NULL,
    high      TEXT    NOT NULL,
    low       TEXT    NOT NULL,
    close     TEXT    NOT NULL,
    volume    INTEGER NOT NULL CHECK (volume >= 0),
    PRIMARY KEY (symbol, timeframe, start)
) WITHOUT ROWID;