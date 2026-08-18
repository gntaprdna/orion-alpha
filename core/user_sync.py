"""core.user_sync — cloud mirror for the saas `users` table.

SQLite (core.saas) is the source of truth. After every *durable* user write
(new user, plan change, expiry) the row is pushed to Supabase in a background
thread. On failure the user_id is queued in data/user_sync_queue.db and drained
on the next successful push.

High-frequency quota writes (signal_count) are intentionally NOT synced — they
reset daily and aren't business-critical. The current signal_count rides along
whenever a durable write happens anyway.

Hydration: hydrate_from_cloud() pulls all users from Supabase and upserts into
local SQLite — run once at startup so a fresh host (e.g. after a Railway→Fly
migration) recovers the subscriber list. Conflict policy: cloud row wins only
when its updated_at is newer than the local row (or the local row is absent),
so a freshly-restarted host never clobbers newer local writes.

Reads always go to local SQLite — this module is write-only into the cloud
(except hydrate, which is a one-way pull at boot).
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime
from pathlib import Path

from core.sync import get_client

logger = logging.getLogger(__name__)

_TABLE = "users"


# ── Local retry queue ─────────────────────────────────────────────────────────
def _queue_path() -> Path:
    from core.paths import data_dir
    return data_dir() / "user_sync_queue.db"


def _queue_init():
    from core.paths import open_db
    with open_db(_queue_path(), row_factory=None) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pending (
                user_id   INTEGER PRIMARY KEY,
                queued_at TEXT NOT NULL
            )
        """)


def _queue_add(user_id: int):
    _queue_init()
    from core.paths import open_db
    with open_db(_queue_path(), row_factory=None) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO pending (user_id, queued_at) VALUES (?,?)",
            (int(user_id), datetime.utcnow().isoformat()),
        )


def _queue_pop_all() -> list[int]:
    _queue_init()
    from core.paths import open_db
    with open_db(_queue_path(), row_factory=None) as conn:
        rows = conn.execute("SELECT user_id FROM pending").fetchall()
        conn.execute("DELETE FROM pending")
        return [r[0] for r in rows]


# ── Row builder ───────────────────────────────────────────────────────────────
def _row_for_supabase(u: dict) -> dict:
    """Map a saas user dict → Supabase row (text dates, mirror SQLite shape)."""
    return {
        "user_id":           int(u["user_id"]),
        "username":          u.get("username") or "",
        "plan":              u.get("plan") or "free",
        "expire_date":       u.get("expire_date"),
        "signal_count":      int(u.get("signal_count") or 0),
        "signal_reset_date": u.get("signal_reset_date"),
        "created_at":        u.get("created_at"),
        "updated_at":        u.get("updated_at"),
    }


# ── Public API: called from core.saas after durable writes ────────────────────
def push_user_async(user_id: int):
    """Fire-and-forget upsert. Local DB write must already be committed."""
    threading.Thread(target=_push_user_sync, args=(int(user_id),), daemon=True).start()


def _push_user_sync(user_id: int):
    client = get_client()
    if client is None:
        _queue_add(user_id)
        return
    try:
        from core import saas
        u = saas.get_user(user_id)
        if u is None:
            return  # nothing to mirror
        client.table(_TABLE).upsert(_row_for_supabase(u)).execute()
        _drain_queue()
    except Exception as e:
        logger.warning(f"[user_sync] upsert uid={user_id} failed: {e} — queued for retry")
        _queue_add(user_id)


def _drain_queue():
    """Push any queued user_ids. Called opportunistically after a successful op."""
    pending = _queue_pop_all()
    if not pending:
        return
    client = get_client()
    if client is None:
        for uid in pending:
            _queue_add(uid)
        return
    from core import saas
    for uid in pending:
        try:
            u = saas.get_user(uid)
            if u is not None:
                client.table(_TABLE).upsert(_row_for_supabase(u)).execute()
        except Exception as e:
            logger.warning(f"[user_sync] retry uid={uid} failed: {e}")
            _queue_add(uid)


def flush_queue() -> dict:
    """Manual queue drain — useful for CLI or post-startup catch-up."""
    pending = _queue_pop_all()
    n = len(pending)
    if n == 0:
        return {"pushed": 0, "failed": 0, "skipped": 0}
    client = get_client()
    if client is None:
        for uid in pending:
            _queue_add(uid)
        return {"pushed": 0, "failed": 0, "skipped": n}
    from core import saas
    pushed = failed = 0
    for uid in pending:
        try:
            u = saas.get_user(uid)
            if u is not None:
                client.table(_TABLE).upsert(_row_for_supabase(u)).execute()
            pushed += 1
        except Exception as e:
            logger.warning(f"[user_sync] flush uid={uid} failed: {e}")
            _queue_add(uid)
            failed += 1
    return {"pushed": pushed, "failed": failed, "skipped": 0}


# ── Backfill (one-time): push all local users → cloud ─────────────────────────
def backfill_to_cloud() -> dict:
    """Push every local user row to Supabase. Idempotent (upsert by user_id).

    Run once after creating the cloud table to seed it from the existing
    local DB. Safe to re-run.
    """
    client = get_client()
    if client is None:
        return {"pushed": 0, "error": "no supabase client"}
    from core import saas
    users = saas.get_all_users()
    rows = [_row_for_supabase(u) for u in users]
    if not rows:
        return {"pushed": 0}
    try:
        client.table(_TABLE).upsert(rows).execute()
        logger.info(f"[user_sync] backfilled {len(rows)} users → cloud")
        return {"pushed": len(rows)}
    except Exception as e:
        logger.warning(f"[user_sync] backfill failed: {e}")
        return {"pushed": 0, "error": str(e)[:160]}


# ── Hydration (one-way pull): cloud → local at startup ────────────────────────
def hydrate_from_cloud() -> dict:
    """Pull all users from Supabase and upsert into local SQLite.

    Cloud row wins only when its updated_at is newer than the local row (or the
    local row is absent). Returns a small summary dict. Never raises.
    """
    client = get_client()
    if client is None:
        return {"hydrated": 0, "error": "no supabase client"}
    try:
        res = client.table(_TABLE).select("*").execute()
        rows = res.data or []
    except Exception as e:
        logger.warning(f"[user_sync] hydrate failed: {e}")
        return {"hydrated": 0, "error": str(e)[:160]}

    from core import saas
    changed = 0
    for row in rows:
        try:
            if saas.upsert_user_from_cloud(row):
                changed += 1
        except Exception as e:
            logger.warning(f"[user_sync] hydrate uid={row.get('user_id')} failed: {e}")
    logger.info(f"[user_sync] hydrated {changed}/{len(rows)} users from cloud")
    return {"hydrated": changed, "total_cloud": len(rows)}
