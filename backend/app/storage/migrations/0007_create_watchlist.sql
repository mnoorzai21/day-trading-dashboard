-- The live watchlist, in the order symbols were added. Edited from the dashboard.
CREATE TABLE watchlist (
    symbol TEXT PRIMARY KEY,
    position INTEGER NOT NULL,
    added_at TEXT NOT NULL
);

-- Small app-wide flags, e.g. whether the watchlist was filled from the WATCHLIST setting yet.
CREATE TABLE app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);