-- News articles from Alpaca (Benzinga), and which symbols each one is about.
CREATE TABLE news (
    id INTEGER PRIMARY KEY,  -- Alpaca's article id
    headline TEXT NOT NULL,
    source TEXT NOT NULL,
    url TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE news_symbols (
    news_id INTEGER NOT NULL,
    symbol TEXT NOT NULL,
    PRIMARY KEY (news_id, symbol)
);

CREATE INDEX news_symbols_by_symbol ON news_symbols (symbol);
CREATE INDEX news_by_time ON news (created_at);
