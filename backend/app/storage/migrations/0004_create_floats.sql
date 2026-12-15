-- Free float per stock (shares available to trade), from Massive. Refreshed about once a day.
CREATE TABLE floats (
    symbol TEXT PRIMARY KEY,
    float_shares INTEGER NOT NULL,
    effective_date TEXT,
    updated_at TEXT NOT NULL
);