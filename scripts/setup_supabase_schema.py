"""Print the SQL for creating the portfolio_positions table in Supabase.

Supabase doesn't expose a "create table" REST API for safety; you run the
SQL once in the SQL Editor (Supabase dashboard → SQL Editor → New query →
paste → Run). This script just prints the canonical SQL so you don't have
to remember the schema.

Usage:
    python scripts/setup_supabase_schema.py
"""
SQL = """\
-- Run this once in Supabase: Dashboard → SQL Editor → New query → paste → Run.
-- Idempotent: safe to re-run.

CREATE TABLE IF NOT EXISTS portfolio_positions (
    -- Mirror of core.portfolio.positions (SQLite). SQLite is source of truth;
    -- this table is the cloud mirror, written async after every local write.
    id              BIGINT PRIMARY KEY,             -- mirrors local positions.id
    code            TEXT    NOT NULL,
    lot             INTEGER NOT NULL,
    entry_price     NUMERIC NOT NULL,
    sl              NUMERIC,
    tp1             NUMERIC,
    tp2             NUMERIC,
    status          TEXT    NOT NULL DEFAULT 'open',
    exit_price      NUMERIC,
    date_open       TIMESTAMP NOT NULL,
    date_close      TIMESTAMP,
    notes           TEXT    DEFAULT '',
    -- Computed-on-write fields (P&L) for the Notion view; bot recomputes
    -- these locally each sync push.
    raw_pnl         NUMERIC,
    pct_pnl         NUMERIC,
    -- Bookkeeping
    synced_at       TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_portfolio_status ON portfolio_positions(status);
CREATE INDEX IF NOT EXISTS idx_portfolio_code   ON portfolio_positions(code);
"""


if __name__ == "__main__":
    print(SQL)
