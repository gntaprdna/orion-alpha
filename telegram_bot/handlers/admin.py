"""telegram_bot.handlers.admin — Command admin untuk manajemen subscriber

Hanya bisa dipakai oleh ADMIN_IDS yang terdaftar di .env.

Commands:
  /addpremium [user_id] [plan] [bulan]  — upgrade user
  /removepremium [user_id]              — downgrade ke free
  /checkuser [user_id]                  — cek status user
  /listusers                            — daftar semua subscriber
  /adminstats                           — statistik subscriber
"""
import asyncio
import html

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core import saas
from telegram_bot.config import ADMIN_IDS
from telegram_bot.formatting import esc
from telegram_bot.keyboards import (
    admin_upgrade_plan_keyboard,
    admin_upgrade_duration_keyboard,
)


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
    sig_limit    = saas.PLAN_FEATURES.get(plan, {}).get("signal_daily")
    if sig_limit is None:
        sig_line = f"📊 Signal hari ini: {sig_count}x \\(unlimited\\)"
    else:
        sig_line = f"📊 Signal hari ini: {sig_count}x / {sig_limit} \\(reset: {esc(sig_reset)}\\)"

    await update.message.reply_text(
        f"👤 *Info User*\n\n"
        f"🆔 ID: `{user_id}`\n"
        f"👤 Username: {esc(username)}\n"
        f"{emoji} Plan: *{esc(plan_label)}*\n"
        f"📅 Expire: `{esc(expire)}`\n"
        f"{sig_line}\n"
        f"🗓 Daftar: {esc(created)}\n\n"
        f"⬆️ *Upgrade user ini:*",
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=admin_upgrade_plan_keyboard(user_id),
    )


# ── Callback: inline upgrade flow ─────────────────────────────────────────────
async def callback_admin_upgrade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle aup: callbacks — owner taps Starter/Pro → durasi → eksekusi upgrade.

    Guard di sini wajib: callback_data bisa di-replay, jadi cek ADMIN_IDS lagi
    (tombol cuma di-render buat admin, tapi jangan percaya itu aja).

    callback_data:
      aup:menu:<uid>               → tampil pilihan plan
      aup:plan:<uid>:<plan>        → tampil pilihan durasi
      aup:do:<uid>:<plan>:<months> → eksekusi upgrade_user
      aup:cancel                   → buang keyboard
    """
    query = update.callback_query
    tapper = query.from_user.id if query.from_user else None
    if tapper not in ADMIN_IDS:
        await query.answer("⛔ Admin only", show_alert=True)
        return

    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "cancel":
        await query.answer("Dibatalkan")
        await query.edit_message_reply_markup(reply_markup=None)
        return

    if action == "menu":
        target_uid = int(parts[2])
        await query.answer()
        await query.edit_message_text(
            f"⬆️ *Upgrade user* `{target_uid}`\nPilih plan:",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=admin_upgrade_plan_keyboard(target_uid),
        )
        return

    if action == "plan":
        target_uid = int(parts[2])
        plan = parts[3]
        plan_label = saas.PLAN_LABELS.get(plan, plan)
        await query.answer()
        await query.edit_message_text(
            f"⬆️ Upgrade user `{target_uid}` → *{esc(plan_label)}*\nPilih durasi:",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=admin_upgrade_duration_keyboard(target_uid, plan),
        )
        return

    if action == "do":
        target_uid = int(parts[2])
        plan       = parts[3]
        months     = int(parts[4])
        try:
            user = saas.upgrade_user(target_uid, "", plan, months)
        except Exception as e:
            await query.answer(f"❌ {str(e)[:80]}", show_alert=True)
            return

        emoji      = saas.PLAN_EMOJI.get(plan, "⭐")
        plan_label = saas.PLAN_LABELS.get(plan, plan)
        expire     = user.get("expire_date", "—")
        await query.answer("✅ Upgraded")
        await query.edit_message_text(
            f"✅ *User berhasil di\\-upgrade\\!*\n\n"
            f"👤 User ID: `{target_uid}`\n"
            f"{emoji} Plan: *{esc(plan_label)}*\n"
            f"⏳ Durasi: {months} bulan\n"
            f"📅 Berlaku sampai: `{esc(expire)}`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    await query.answer("⚠️ Aksi tidak dikenal", show_alert=True)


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


# ── /broadcastwr ──────────────────────────────────────────────────────────────
async def cmd_broadcastwr(update: Update, context):
    """Win-rate setup broadcast yang KENA entry aja (entry-filled). HTML output."""
    if not await _check_admin(update):
        return

    await update.message.chat.send_action("typing")
    loop = asyncio.get_event_loop()
    from core import broadcast_eval
    try:
        res = await loop.run_in_executor(None, broadcast_eval.evaluate_recorded)
    except Exception as e:
        await update.message.reply_text(f"❌ Error evaluate: {html.escape(str(e)[:150])}")
        return

    c = res["counts"]

    if res["filled"] == 0:
        await update.message.reply_text(
            "📊 <b>Broadcast Win-Rate</b> <i>(entry-filled)</i>\n\n"
            "Belum ada setup yang resolve jadi win/loss.\n"
            f"📦 Tercatat: <b>{res['total']}</b> setup  ·  "
            f"⏳ pending: {c['pending']}  ·  🚫 unfilled: {c['unfilled']}\n\n"
            "<i>Tabel broadcast_signals baru mulai ngumpul. Tiap setup butuh ~5 hari "
            "(fill window) + holding period buat resolve — cek lagi beberapa hari lagi.</i>\n\n"
            "Baseline engine sekarang: /wfbt",
            parse_mode=ParseMode.HTML,
        )
        return

    lines = [
        "📊 <b>Broadcast Win-Rate</b> <i>(entry-filled)</i>\n",
        f"🎯 <b>WR: {res['wr']}%</b>  ({c['win']}W / {c['loss']}L)",
    ]
    if res["fill_rate"] is not None:
        lines.append(f"📥 Fill rate: {res['fill_rate']}%  "
                     f"({res['filled']} dari {res['filled'] + c['unfilled']} setup kefill)")
    lines.append(f"⏳ Pending: {c['pending']}  ·  🚫 Unfilled: {c['unfilled']}  ·  "
                 f"📦 Total: {res['total']}")

    ps = [(n, d) for n, d in res["per_setup"].items() if d["filled"] > 0]
    ps.sort(key=lambda x: -(x[1]["wr"] or 0))
    if ps:
        lines.append("\n<b>Per-setup:</b>")
        for n, d in ps:
            lines.append(f"• {html.escape(n)}: <b>{d['wr']}%</b> ({d['win']}/{d['filled']})")

    lines.append(f"\n<i>Fill window {res['fill_window']} hari · timeout = exit price · "
                 f"sumber: broadcast aktual</i>")
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


# ── /cachestats ───────────────────────────────────────────────────────────────
async def cmd_cachestats(update: Update, context):
    """Lihat cache hit rate (orchestrator + data layer) dan ukuran cache."""
    if not await _check_admin(update):
        return

    from core.cache import cache_stats
    s = cache_stats()

    df_rate    = s.get("data_df_hit_rate", 0)
    price_rate = s.get("data_price_hit_rate", 0)

    text = (
        "🗄 <b>Cache Stats</b>\n\n"
        "<b>Orchestrator layer</b>\n"
        f"✅ Hits: <b>{s['hits']}</b>  · "
        f"❌ Misses: <b>{s['misses']}</b>  · "
        f"📈 Hit rate: <b>{s['hit_rate_pct']}%</b>\n"
        "Entries:\n"
        f"  signal: {s['signal']}  · regime: {s['regime']}  · macro: {s['macro']}\n"
        f"  fundamental: {s['fundamental']}  · backtest: {s['backtest']}\n\n"
        "<b>Data layer (yfinance dedup)</b>\n"
        f"📊 get_df:    hits {s.get('data_df_hits', 0)}  · "
        f"miss {s.get('data_df_miss', 0)}  · "
        f"rate <b>{df_rate}%</b>  · "
        f"size {s.get('data_df_size', 0)}\n"
        f"💰 get_price: hits {s.get('data_price_hits', 0)}  · "
        f"miss {s.get('data_price_miss', 0)}  · "
        f"rate <b>{price_rate}%</b>  · "
        f"size {s.get('data_price_size', 0)}"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)


# ── /errstats ─────────────────────────────────────────────────────────────────
async def cmd_errstats(update: Update, context):
    """Per-command error counter — last 1 jam."""
    if not await _check_admin(update):
        return

    import html
    from core.errors import error_stats, total_recent
    s = error_stats(hours=1)
    total = total_recent(hours=1)
    if not s:
        await update.message.reply_text(
            "✅ Tidak ada error dalam 1 jam terakhir."
        )
        return

    lines = [f"🐛 <b>Error Stats — {total} errors / 1 jam</b>\n"]
    for cmd in sorted(s.keys(), key=lambda c: -s[c]["total"]):
        d = s[cmd]
        cls_str = ", ".join(f"{c} ({n})" for c, n in
                            sorted(d["by_class"].items(), key=lambda kv: -kv[1]))
        lines.append(f"<b>/{cmd}</b> — {d['total']} errors")
        lines.append(f"  {html.escape(cls_str)}")
        if d["last_msg"]:
            lines.append(f"  <i>Last: {html.escape(d['last_msg'][:80])}</i>")
        lines.append("")
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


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
