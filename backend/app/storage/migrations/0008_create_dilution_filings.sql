-- Each scanned company's newest dilution filing from SEC EDGAR (S-1, S-3, F-1, F-3 or a 424B
-- prospectus) and when it was last checked. form is NULL when none was filed in the window.
CREATE TABLE dilution_filings (
    symbol TEXT PRIMARY KEY,
    form TEXT,
    filed_on TEXT,
    url TEXT,
    checked_at TEXT NOT NULL
);