"""telegram_bot.handlers.admin — Command admin untuk manajemen subscriber

Hanya bisa dipakai oleh ADMIN_IDS yang terdaftar di .env.

Commands:
  /addpremium [user_id] [plan] [bulan]  — upgrade user
  /removepremium [user_id]              — downgrade ke free
  /checkuser [user_id]                  — cek status user
  /listusers                            — daftar semua subscriber
  /adminstats                           — statistik subscriber
"""
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core import saas
from telegram_bot.config import ADMIN_IDS
from telegram_bot.formatting import esc


# ── Guard decorator ───────────────────────────────────────────────────────────
async def _check_admin(update: Update) -> bool:
    """Return True jika user adalah admin. Kirim pesan error jika bukan."""
    uid = update.effective_user.id if update.effective_user else None
    if uid not in ADMIN_IDS:
        await update.message.reply_text("⛔ Perintah ini hanya untuk admin\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return False
    return True


# ── /addpremium ───────────────────────────────────────────────────────────────
async def cmd_addpremium(update: Update, context):
    """Upgrade user ke plan tertentu.

    Usage: /addpremium [user_id] [plan] [bulan]
    Contoh: /addpremium 123456789 starter 1
    """
    if not await _check_admin(update):
        return

    args = context.args
    if len(args) < 3:
        await update.message.reply_text(
            "ℹ️ *Usage:* `/addpremium [user\\_id] [plan] [bulan]`\n"
            "Contoh: `/addpremium 123456789 starter 1`\n\n"
            "Plan tersedia: `starter`, `pro`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    try:
        user_id = int(args[0])
        plan    = args[1].lower().strip()
        months  = int(args[2])
    except ValueError:
        await update.message.reply_text(
            "❌ Format salah\\. Pastikan user\\_id dan bulan adalah angka\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if plan not in ("starter", "pro"):
        await update.message.reply_text(
            "❌ Plan tidak valid\\. Pilihan: `starter`, `pro`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if months < 1 or months > 12:
        await update.message.reply_text(
            "❌ Bulan harus antara 1\\-12\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    try:
        user = saas.upgrade_user(user_id, "", plan, months)
    except Exception as e:
        await update.message.reply_text(
            f"❌ Error: {esc(str(e)[:100])}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    plan_label = saas.PLAN_LABELS.get(plan, plan)
    emoji      = saas.PLAN_EMOJI.get(plan, "⭐")
    expire     = user.get("expire_date", "-")

    await update.message.reply_text(
        f"✅ *User berhasil di\\-upgrade\\!*\n\n"
        f"👤 User ID: `{user_id}`\n"
        f"{emoji} Plan: *{esc(plan_label)}*\n"
        f"📅 Berlaku sampai: `{esc(expire)}`\n\n"
        f"_User akan otomatis mendapat akses penuh saat mereka pakai bot\\._",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── /removepremium ────────────────────────────────────────────────────────────
async def cmd_removepremium(update: Update, context):
    """Downgrade user ke free.

    Usage: /removepremium [user_id]
    """
    if not await _check_admin(update):
        return

    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ *Usage:* `/removepremium [user\\_id]`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    try:
        user_id = int(args[0])
    except ValueError:
        await update.message.reply_text(
            "❌ user\\_id harus angka\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    user = saas.downgrade_user(user_id)
    if user is None:
        await update.message.reply_text(
            f"❌ User `{user_id}` tidak ditemukan di database\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    await update.message.reply_text(
        f"✅ User `{user_id}` berhasil di\\-downgrade ke *Free*\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── /checkuser ────────────────────────────────────────────────────────────────
async def cmd_checkuser(update: Update, context):
    """Cek status user.

    Usage: /checkuser [user_id]
    """
    if not await _check_admin(update):
        return

    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ *Usage:* `/checkuser [user\\_id]`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    try:
        user_id = int(args[0])
    except ValueError:
        await update.message.reply_text("❌ user\\_id harus angka\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return

    user = saas.get_user(user_id)
    if user is None:
        await update.message.reply_text(
            f"❌ User `{user_id}` belum pernah pakai bot\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    plan         = saas.get_effective_plan(user_id)
    plan_label   = saas.PLAN_LABELS.get(plan, plan)
    emoji        = saas.PLAN_EMOJI.get(plan, "🆓")
    expire       = user.get("expire_date") or "—"
    username     = user.get("username") or "—"
    created      = (user.get("created_at") or "—")[:10]
    sig_count    = user.get("signal_count", 0)
    sig_reset    = user.get("signal_reset_date") or "—"

    await update.message.reply_text(
        f"👤 *Info User*\n\n"
        f"🆔 ID: `{user_id}`\n"
        f"👤 Username: {esc(username)}\n"
        f"{emoji} Plan: *{esc(plan_label)}*\n"
        f"📅 Expire: `{esc(expire)}`\n"
        f"📊 Signal hari ini: {sig_count}x \\(reset: {esc(sig_reset)}\\)\n"
        f"🗓 Daftar: {esc(created)}",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── /listusers ────────────────────────────────────────────────────────────────
async def cmd_listusers(update: Update, context):
    """Tampilkan semua subscriber (hanya paid plans)."""
    if not await _check_admin(update):
        return

    users = saas.get_all_users()
    paid  = [u for u in users if u.get("plan") != "free"]

    if not paid:
        await update.message.reply_text(
            "📭 Belum ada subscriber berbayar\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    lines = [f"📋 *Daftar Subscriber \\({len(paid)} user\\)*\n"]
    for u in paid:
        plan     = saas.get_effective_plan(u["user_id"])
        emoji    = saas.PLAN_EMOJI.get(plan, "🆓")
        expire   = (u.get("expire_date") or "—")
        username = u.get("username") or "—"
        lines.append(
            f"{emoji} `{u['user_id']}` {esc(username)} — {esc(plan.upper())} exp `{esc(expire)}`"
        )

    # Telegram 4096 char limit
    msg = "\n".join(lines)
    if len(msg) > 4000:
        msg = msg[:4000] + "\n\\.\\.\\."

    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN_V2)


# ── /adminstats ───────────────────────────────────────────────────────────────
async def cmd_adminstats(update: Update, context):
    """Ringkasan statistik subscriber."""
    if not await _check_admin(update):
        return

    stats = saas.get_stats()
    total   = stats["total"]
    free_n  = stats["free"]
    starter = stats["starter"]
    pro     = stats["pro"]

    # Revenue estimate
    revenue = (starter * 49000) + (pro * 99000)

    await update.message.reply_text(
        f"📊 *Statistik Subscriber*\n\n"
        f"👥 Total user: *{total}*\n"
        f"🆓 Free: {free_n}\n"
        f"⭐ Starter: {starter}\n"
        f"💎 Pro: {pro}\n\n"
        f"💰 Est\\. MRR: *Rp {revenue:,.0f}*",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── /cachestats ───────────────────────────────────────────────────────────────
async def cmd_cachestats(update: Update, context):
    """Lihat cache hit rate dan ukuran cache."""
    if not await _check_admin(update):
        return

    from core.cache import cache_stats
    s = cache_stats()
    await update.message.reply_text(
        f"🗄 *Cache Stats*\n\n"
        f"✅ Hits:    *{s['hits']}*\n"
        f"❌ Misses:  *{s['misses']}*\n"
        f"📈 Hit rate: *{s['hit_rate_pct']}%*\n\n"
        f"📦 Entries:\n"
        f"  signal:      {s['signal']}\n"
        f"  regime:      {s['regime']}\n"
        f"  macro:       {s['macro']}\n"
        f"  fundamental: {s['fundamental']}\n"
        f"  backtest:    {s['backtest']}",
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ── /clearcache ───────────────────────────────────────────────────────────────
async def cmd_clearcache(update: Update, context):
    """Hapus semua cache (force refresh data)."""
    if not await _check_admin(update):
        return

    from core.cache import invalidate_all
    invalidate_all()
    await update.message.reply_text(
        "🗑 Cache berhasil dihapus\\. Data akan di\\-fetch ulang dari yfinance\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
