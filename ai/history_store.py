"""ai.history_store — Centralized chat history backed by SQLite.

Replaces per-agent in-memory `_histories: dict[int, list] = {}` patterns
in agent.py, research_agent.py, portfolio_agent.py, content_agent.py.

Why centralize:
  - Survives Railway redeploys (was wiped on every restart).
  - Single shape (`{role, content}` dicts) — kills portfolio_agent's
    mingled-shape bug where freemodel-style dicts coexisted with Gemini
    SDK Content objects in the same list.
  - Token-aware truncation (by char budget) instead of fixed message count.
  - SQLite atomic INSERT — safe under concurrent run_in_executor calls
    for the same uid.

Public API:
    append(agent, uid, role, content)         add 1 message
    get(agent, uid, max_chars=32000)          chronological tail under budget
    clear(agent, uid)                         wipe one agent/uid
    record_turn(agent, uid, user, assistant)  convenience for the common pattern
    stats(agent, uid)                         debug: count + total chars

`agent` is a short namespace string (e.g. "orion", "research", "portfolio",
"content") — keeps each agent's history separate.
"""
from __future__ import annotations

import logging
import sqlite3

from core.migrations import run_migrations
from core.paths import db_path, open_db

logger = logging.getLogger(__name__)

_DB_FILENAME = "ai_history.db"
_DB_PATH: str | None = None

# Default char budget. ~32k chars ≈ ~8k tokens — well under any provider's
# context window even after system prompt + new user message. Callers can
# override per-call (e.g. orchestrator might want smaller for cost).
DEFAULT_MAX_CHARS = 32_000


def _get_db_path() -> str:
    """Lazy-init path + schema. Respects SIGNALBOT_DATA_DIR for test isolation."""
    global _DB_PATH
    if _DB_PATH is None:
        _DB_PATH = str(db_path(_DB_FILENAME))
        _init_schema(_DB_PATH)
    return _DB_PATH


def _init_schema(path: str) -> None:
    def _v1(conn: sqlite3.Connection):
        conn.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                agent   TEXT NOT NULL,
                uid     INTEGER NOT NULL,
                role    TEXT NOT NULL,
                content TEXT NOT NULL,
                ts      INTEGER NOT NULL DEFAULT (strftime('%s','now'))
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_history_agent_uid_id "
            "ON history(agent, uid, id)"
        )
    run_migrations(path, [(1, "init_history", _v1)])


def append(agent: str, uid: int, role: str, content: str) -> None:
    """Append one message. Atomic — safe under concurrent calls."""
    if not content:
        return
    try:
        with open_db(_get_db_path(), row_factory=None) as conn:
            conn.execute(
                "INSERT INTO history (agent, uid, role, content) VALUES (?,?,?,?)",
                (agent, uid, role, content),
            )
            conn.commit()
    except Exception as e:
        # Storage failure shouldn't break the chat — just lose this turn's history.
        logger.warning(f"[history_store] append({agent}, {uid}) failed: {e}")


def record_turn(agent: str, uid: int, user_msg: str, assistant_msg: str) -> None:
    """Convenience: append user + assistant pair atomically (single transaction)."""
    if not (user_msg or assistant_msg):
        return
    try:
        with open_db(_get_db_path(), row_factory=None) as conn:
            if user_msg:
                conn.execute(
                    "INSERT INTO history (agent, uid, role, content) VALUES (?,?,?,?)",
                    (agent, uid, "user", user_msg),
                )
            if assistant_msg:
                conn.execute(
                    "INSERT INTO history (agent, uid, role, content) VALUES (?,?,?,?)",
                    (agent, uid, "assistant", assistant_msg),
                )
            conn.commit()
    except Exception as e:
        logger.warning(f"[history_store] record_turn({agent}, {uid}) failed: {e}")


def get(agent: str, uid: int, max_chars: int = DEFAULT_MAX_CHARS) -> list[dict]:
    """Fetch history tail under a character budget.

    Returns chronological list of `{role, content}` dicts. Newest messages
    always included; older messages dropped first when budget exceeded.
    """
    try:
        with open_db(_get_db_path(), row_factory=None) as conn:
            cur = conn.execute(
                "SELECT role, content FROM history "
                "WHERE agent=? AND uid=? ORDER BY id DESC",
                (agent, uid),
            )
            rows = cur.fetchall()
    except Exception as e:
        logger.warning(f"[history_store] get({agent}, {uid}) failed: {e}")
        return []

    out: list[dict] = []
    total = 0
    for role, content in rows:
        total += len(content)
        if total > max_chars and out:
            # Already have at least 1 message; budget exhausted → stop
            break
        out.append({"role": role, "content": content})
    out.reverse()  # back to chronological
    return out


def clear(agent: str, uid: int) -> None:
    """Wipe history for one agent/uid (e.g. /reset command)."""
    try:
        with open_db(_get_db_path(), row_factory=None) as conn:
            conn.execute(
                "DELETE FROM history WHERE agent=? AND uid=?", (agent, uid)
            )
            conn.commit()
    except Exception as e:
        logger.warning(f"[history_store] clear({agent}, {uid}) failed: {e}")


def stats(agent: str, uid: int) -> dict:
    """Diagnostic: message count + total char usage for one agent/uid."""
    try:
        with open_db(_get_db_path(), row_factory=None) as conn:
            cur = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(LENGTH(content)), 0) "
                "FROM history WHERE agent=? AND uid=?",
                (agent, uid),
            )
            count, total_chars = cur.fetchone()
            return {"count": count, "total_chars": total_chars}
    except Exception as e:
        logger.warning(f"[history_store] stats({agent}, {uid}) failed: {e}")
        return {"count": 0, "total_chars": 0}
