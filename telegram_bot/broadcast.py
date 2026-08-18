"""telegram_bot.broadcast — Auto Swing Broadcast untuk user Pro

Scan WATCHLIST_BROADCAST (saham bandar/momentum, ~64 stocks) setiap 15
menit saat jam bursa (09:00–16:00 WIB Mon-Fri). Kalau ada swing setup
terdeteksi (quality ≥ 65), kirim ke semua user Pro.

Universe ini distinct dari WATCHLIST_FLAT: blue chip range-bound (BBCA/
BBRI/TLKM/dll) di-skip karena setup engine historically jarang fire setup
berkualitas. Lihat docstring WATCHLIST_BROADCAST di core/config.py.

Dijalankan sebagai APScheduler job dari main.py.
"""
import logging
import asyncio
from datetime import datetime

import pytz
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from core.config import WATCHLIST_BROADCAST, WIB
from core.signal_engine import generate_signal
from core import saas
from core import alerts as alerts_db
from core import watchlist as wl
from telegram_bot.formatting import esc, fmt_rupiah, fmt_pct

logger = logging.getLogger(__name__)

# Minimum quality untuk broadcast — jangan terlalu noise
BROADCAST_MIN_QUALITY = 65


def _is_market_hours() -> bool:
    """True jika sekarang jam bursa IDX (09:00–16:00 WIB, Senin–Jumat)."""
    now = datetime.now(WIB)
    if now.weekday() >= 5:  # Sabtu/Minggu
        return False
    return 9 <= now.hour < 16


def _format_broadcast(code: str, r: dict) -> str | None:
    """Format pesan broadcast swing setup. Return None jika tidak ada setup."""
    setup       = r.get("swing_setup")
    swing_build = r.get("swing_build")

    if not setup:
        return None

    quality = setup.get("quality", 0)
    if quality < BROADCAST_MIN_QUALITY:
        return None

    # Pakai setup_type as-is. Jangan .title() — mangle abbreviation umum
    # (VCP→Vcp, EMA200-Bounce→Ema200-Bounce, HL-Reversal→Hl-Reversal).
    setup_name = setup.get("setup_type", "") or "Setup"
    direction  = setup.get("direction", "")
    _holding   = setup.get("holding_days", "?")
    holding_str = f"{_holding[0]}–{_holding[1]}" if isinstance(_holding, tuple) else str(_holding)
    dir_emoji  = "🟢" if direction == "bullish" else "🔴"

    sltp  = swing_build.get("sltp", {}) if swing_build else {}
    entry = sltp.get("entry") or setup.get("entry", 0)
    sl    = sltp.get("sl", 0)
    tp1   = sltp.get("tp1", 0)
    rr    = sltp.get("rr", "?")
    price = r.get("price", 0)
    entry_zone_lo = setup.get("entry_zone_lo")
    entry_zone_hi = setup.get("entry_zone_hi")

    # Reference untuk SL/TP %: entry-zone midpoint kalau ada (real risk
    # dari trading plan), fallback ke entry. Konsisten dengan
    # format_signal_simple / format_swing post v2.6.
    ref_price = entry
    show_zone = False
    if entry_zone_lo and entry_zone_hi and entry_zone_lo != entry_zone_hi and entry:
        ez_lo = min(entry_zone_lo, entry_zone_hi)
        ez_hi = max(entry_zone_lo, entry_zone_hi)
        # Hanya pakai zone kalau jaraknya material (mirror format_swing
        # heuristic) — kalau zone sempit dan price udah jauh di atas,
        # fall back ke single-line entry display.
        if ez_hi < entry * 1.05:
            ref_price = (ez_lo + ez_hi) / 2
            show_zone = True

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    lines = [
        f"🔔 *Swing Alert — {esc(code)}*",
        f"_{esc(now_str)}_",
        "",
        f"{dir_emoji} *{esc(setup_name)}* \\| Quality: {quality}/100",
        f"💰 Harga: Rp {fmt_rupiah(price)}",
        "",
    ]

    if show_zone:
        lines.append(
            f"🎯 Entry: Rp {fmt_rupiah(ez_lo)} – {fmt_rupiah(ez_hi)}"
        )
    elif entry:
        lines.append(f"🎯 Entry: Rp {fmt_rupiah(entry)}")
    # Natural signed pct via fmt_pct — handle bullish (SL-/TP+) dan bearish (SL+/TP-) sekaligus.
    if sl:
        sl_pct = (sl - ref_price) / ref_price * 100 if ref_price else 0
        lines.append(f"🛑 SL: Rp {fmt_rupiah(sl)} \\({fmt_pct(sl_pct)}\\)")
    if tp1:
        tp1_pct = (tp1 - ref_price) / ref_price * 100 if ref_price else 0
        lines.append(f"✅ TP1: Rp {fmt_rupiah(tp1)} \\({fmt_pct(tp1_pct, 1)}\\)")
    if rr:
        lines.append(f"⚖️ R:R 1:{esc(str(rr))}")

    lines.append(f"⏱ Holding: {esc(holding_str)} hari")
    lines.append("")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")
    lines.append("_Gunakan /swing untuk analisis lengkap\\._")

    return "\n".join(lines)


def _explain_keyboard(code: str) -> InlineKeyboardMarkup:
    """Tombol 'Reason' untuk trigger narrated explanation."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🤔 Reason",  callback_data=f"swex:{code}"),
        InlineKeyboardButton("📊 Swing",   callback_data=f"swing:{code}"),
    ]])


async def run_swing_broadcast(context):
    """
    Job utama broadcast. Dipanggil oleh PTB JobQueue setiap 15 menit.
    1. Cek jam bursa
    2. Ambil user Pro aktif
    3. Scan watchlist — cari swing setup quality ≥ 65
    4. Kirim ke semua user Pro (skip yang sudah dikirim hari ini)
    """
    if not _is_market_hours():
        return

    # Cleanup log broadcast yg udah lewat 3 hari
    try:
        alerts_db.broadcast_cleanup_old(keep_days=3)
    except Exception as e:
        logger.warning(f"[BROADCAST] cleanup_old gagal: {e}")

    today = datetime.now(WIB).strftime("%Y-%m-%d")

    try:
        broadcast_users = saas.get_broadcast_users()
    except Exception as e:
        logger.error(f"[BROADCAST] Error fetching broadcast users: {e}")
        return
    if not broadcast_users:
        # Diagnostic: kalau owner expects broadcast tapi nggak ada user,
        # log info supaya gampang debug ("kenapa silent?" answer di log).
        logger.info(
            "[BROADCAST] Skip — no Starter+/Pro/admin users in DB. "
            "Cek ADMIN_TELEGRAM_IDS env var atau /addpremium minimal 1 user."
        )
        return

    bot  = context.bot
    loop = asyncio.get_event_loop()

    # Scan union: WATCHLIST_BROADCAST + semua saham personal dari semua user
    # Starter/Pro. WATCHLIST_BROADCAST = bandar/momentum subset; sengaja BUKAN
    # WATCHLIST_FLAT supaya broadcast ga noise dari blue chip range-bound.
    # User yg masih mau alert blue chip tinggal masukin ke personal watchlist.
    default_codes = set(WATCHLIST_BROADCAST)
    all_codes = sorted(default_codes | wl.get_all_personal_codes())

    # Precompute effective codes per user (broadcast ∪ personal)
    user_effective: dict[int, set[str]] = {}
    for u in broadcast_users:
        u_id = u.get("user_id")
        if u_id:
            user_effective[u_id] = set(default_codes) | wl.get_personal_codes(u_id)

    logger.info(
        f"[BROADCAST] Scan {len(all_codes)} saham "
        f"(default {len(default_codes)} + personal {len(all_codes) - len(default_codes)}) "
        f"untuk {len(broadcast_users)} user Starter/Pro..."
    )

    alerts_sent = 0
    setups_found = 0  # qualifying setups (quality ≥ BROADCAST_MIN_QUALITY)
    setups_skipped_dedup = 0  # all eligible users already received today

    # Quality gap di mana new alert dianggap "upgrade" worth re-broadcast
    # walaupun (date, code) sudah pernah dialert hari ini ke user ini.
    # 15 dipilih karena: quality threshold 65 (broadcast min) → upgrade
    # kalau ≥80, jelas beda tier (CONSISTENT vs marginal).
    UPGRADE_QUALITY_GAP = 15

    for code in all_codes:
        try:
            r = await loop.run_in_executor(None, generate_signal, code)
        except Exception:
            continue

        if r is None:
            continue

        base_msg = _format_broadcast(code, r)
        if base_msg is None:
            continue

        setup = r.get("swing_setup") or {}
        setup_type = setup.get("setup_type", "")
        new_quality = int(setup.get("quality", 0) or 0)

        setups_found += 1
        per_code_recipients = 0

        # Catat setup ini buat WR tracking (1 row per date/code/setup, idempotent).
        # Pisah dari per-user broadcast_log — tabel ini di-retain panjang biar
        # outcome bisa di-evaluate (fill 5d + holding s/d 90d).
        _hd = setup.get("holding_days")
        if isinstance(_hd, (list, tuple)) and _hd:
            _hd = _hd[-1]
        # Ambil level dari swing_build.sltp — SAMA dengan yang ditampilin di card
        # (_format_broadcast). r["tp1"]/r["sl"] adalah level signal_engine yg beda
        # subsistem dari swing setup → kalau dipakai, Excel ≠ alert.
        _sltp = (r.get("swing_build") or {}).get("sltp", {})
        try:
            alerts_db.broadcast_record_signal(
                today, code, setup_type, new_quality,
                entry_lo=setup.get("entry_zone_lo") or r.get("best_entry"),
                entry_hi=setup.get("entry_zone_hi") or r.get("best_entry_hi"),
                sl=_sltp.get("sl") or r.get("sl"),
                tp1=_sltp.get("tp1") or r.get("tp1"),
                tp2=_sltp.get("tp2") or r.get("tp2"),
                holding_days=_hd,
            )
        except Exception as e:
            logger.warning(f"[BROADCAST] gagal record signal {code}: {e}")

        # Per-user dedup (v4): each subscriber has independent state.
        # Subscriber baru join mid-day tetap dapat alert hari itu walau
        # Alice sudah dapat lebih dulu — karena get_existing(uid_baru) None.
        for user in broadcast_users:
            u_id = user.get("user_id")
            if not u_id:
                continue
            # Filter: cuma kirim kalau code masuk di effective watchlist user ini
            if code not in user_effective.get(u_id, default_codes):
                continue

            existing = alerts_db.broadcast_get_existing(today, code, u_id)
            is_upgrade = False
            msg = base_msg
            if existing is not None:
                old_quality = int(existing.get("quality") or 0)
                if new_quality < old_quality + UPGRADE_QUALITY_GAP:
                    continue  # User ini sudah dapat alert hari ini, gak material upgrade
                # Material upgrade untuk user ini — fall through dengan tag
                is_upgrade = True
                old_setup = existing.get("setup_type") or "?"
                msg = (
                    f"🔼 *UPGRADE:* {esc(code)} setup naik\n"
                    f"_dari {esc(old_setup)} Q{old_quality} → "
                    f"{esc(setup_type)} Q{new_quality}_\n\n"
                    + base_msg
                )

            try:
                await bot.send_message(
                    chat_id=u_id,
                    text=msg,
                    parse_mode=ParseMode.MARKDOWN_V2,
                    reply_markup=_explain_keyboard(code),
                )
                # Per-user mark — only if THIS user successfully received it.
                # Kalau gagal kirim, NO mark → next tick retry untuk user ini.
                alerts_db.broadcast_mark_sent(
                    today, code, setup_type, new_quality, user_id=u_id
                )
                alerts_sent += 1
                per_code_recipients += 1
                if is_upgrade:
                    logger.info(
                        f"[BROADCAST] Upgrade ke {u_id} {code}: "
                        f"Q{old_quality} → Q{new_quality}"
                    )
                await asyncio.sleep(0.05)  # Rate limit Telegram: 30 msg/detik
            except TelegramError as e:
                logger.warning(f"[BROADCAST] Gagal kirim ke {u_id} {code}: {e}")
            except Exception as e:
                logger.error(f"[BROADCAST] Error kirim ke {u_id} {code}: {e}")

        # Kalau setup qualified tapi 0 user terima (semua sudah dapat hari
        # ini), tandai untuk diagnostic ringkas di akhir job.
        if per_code_recipients == 0:
            setups_skipped_dedup += 1

    # Diagnostic summary tiap tick — minimum berguna kalau "kenapa silent?"
    # Pre-fix tidak ada log ini, jadi sulit diagnose. Logger level INFO
    # supaya keluar di Railway logs default.
    logger.info(
        f"[BROADCAST] Selesai — {alerts_sent} alert terkirim, "
        f"{setups_found} setup qualified, "
        f"{setups_skipped_dedup} skip dedup (semua user sudah dapat)"
    )


async def cmd_broadcast_test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner-only: manual trigger run_swing_broadcast + report state.

    Bypass jam-bursa gate (supaya bisa test di luar 09:00-16:00). Print
    ringkasan state ke chat: berapa user broadcast, berapa kode scan,
    sebelum job fire. Lihat log untuk hasil send actual.
    """
    user = update.effective_user
    if not user:
        return
    import os
    owner_id = int(os.getenv("OWNER_TELEGRAM_ID", "0") or "0")
    if user.id != owner_id:
        await update.message.reply_text("🔒 Owner only.")
        return

    # Pre-fire diagnostic snapshot
    try:
        users = saas.get_broadcast_users()
    except Exception as e:
        await update.message.reply_text(f"❌ get_broadcast_users error: {e}")
        return

    default_codes = set(WATCHLIST_BROADCAST)
    try:
        personal = wl.get_all_personal_codes()
    except Exception as e:
        personal = set()
        logger.warning(f"[BROADCAST_TEST] get_all_personal_codes error: {e}")

    user_list = "\n".join(
        f"  • {u.get('user_id')} ({u.get('plan','?')})" for u in users[:10]
    ) or "  (none)"
    if len(users) > 10:
        user_list += f"\n  ... and {len(users) - 10} more"

    market_now = _is_market_hours()

    diag = (
        f"🔧 <b>Broadcast diagnostic</b>\n\n"
        f"<b>Market hours:</b> {'YES' if market_now else 'NO (will fire anyway via test)'}\n"
        f"<b>Broadcast users:</b> {len(users)}\n"
        f"{user_list}\n\n"
        f"<b>Scan universe:</b> {len(default_codes)} default + {len(personal)} personal\n"
        f"<b>Total codes:</b> {len(default_codes | personal)}\n\n"
        f"Firing run_swing_broadcast now… cek log untuk hasil send."
    )
    from telegram.constants import ParseMode as _PM
    await update.message.reply_text(diag, parse_mode=_PM.HTML)

    # Temporarily bypass market-hours gate by monkeypatching for this run.
    import telegram_bot.broadcast as _bcast_mod
    orig_check = _bcast_mod._is_market_hours
    _bcast_mod._is_market_hours = lambda: True
    try:
        await run_swing_broadcast(context)
    finally:
        _bcast_mod._is_market_hours = orig_check

    await update.message.reply_text("✅ Done. Cek log: <code>[BROADCAST]</code> entries.",
                                    parse_mode=_PM.HTML)


async def callback_swex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback `swex:CODE` — narated explanation swing setup via Qwen 3B lokal."""
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0

    if not saas.can_use_swing(uid):
        await query.answer("🔒 Fitur ini untuk Starter+", show_alert=True)
        return

    await query.answer("Mikir dulu…")

    parts = (query.data or "").split(":", 1)
    if len(parts) < 2 or not parts[1].strip():
        await query.message.reply_text("❌ Data callback tidak valid.")
        return
    code = parts[1].strip().upper()

    try:
        await query.message.chat.send_action("typing")
    except Exception:
        pass

    loop = asyncio.get_event_loop()
    try:
        r = await loop.run_in_executor(None, generate_signal, code)
    except Exception as e:
        logger.error(f"[SWEX] generate_signal({code}) gagal: {e}")
        await query.message.reply_text(
            f"❌ Gagal ambil data {code}. Coba lagi.",
            parse_mode=ParseMode.HTML,
        )
        return

    if r is None:
        await query.message.reply_text(
            f"❌ Data {code} tidak tersedia.",
            parse_mode=ParseMode.HTML,
        )
        return

    setup = r.get("swing_setup") or {}

    from ai.swing_explainer import explain_swing_setup
    try:
        text = await loop.run_in_executor(None, explain_swing_setup, code, setup, r)
    except Exception as e:
        logger.error(f"[SWEX] explainer gagal: {e}")
        text = f"❌ Error generate narasi: {str(e)[:150]}"

    try:
        await query.message.reply_text(text, parse_mode=ParseMode.HTML)
    except Exception:
        # Kalau HTML gagal parse, kirim plain
        import re as _re
        plain = _re.sub(r"<[^>]+>", "", text)
        await query.message.reply_text(plain[:4000])
