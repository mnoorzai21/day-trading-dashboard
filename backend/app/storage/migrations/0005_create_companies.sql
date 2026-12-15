-- Facts about each company that rarely change, looked up once from SEC EDGAR.
CREATE TABLE companies (
    symbol TEXT PRIMARY KEY,
    cik TEXT,
    country_code TEXT,
    country TEXT,
    updated_at TEXT NOT NULL
);