-- Daily bars were stored at two different times per day: Schwab stamps an unfinished day at
-- midnight New York and a finished day at midnight Chicago, so each day could get two rows.
-- Daily bars are now normalized when parsed; drop the old ones so the backfill reloads a clean year.
DELETE FROM bars WHERE timeframe = '1d';