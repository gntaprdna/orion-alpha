"""telegram_bot.handlers.group — Handler command dari grup Telegram.

Flow:
  User ketik /signal BBCA di grup
    → Bot proses sinyal
    → Kirim hasil ke DM user
    → Balas di grup: "📨 Dikirim ke DM kamu"
    → Kalau user belum /start: minta klik bot dulu

Command yang didukung di grup: /signal, /price, /ihsg, /regime, /scan
Command lain: redirect ke private chat.
"""
import asyncio
import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.error import Forbidden
from telegram.ext import ContextTypes

from core.signal_engine import generate_signal
from core.data import get_price, get_macro
from core.market import get_market_regime
from core.config import WATCHLIST, WATCHLIST_FLAT
from core.cache import cached_signal, cached_regime, cached_macro, cached_backtest
from core import saas

from telegram_bot.formatting import (
    format_signal_simple, format_price, format_scan_results,
    format_regime, format_swing, esc, fmt_rupiah, fmt_pct, trend_arrow,
)
from telegram_bot.keyboards import signal_keyboard

logger = logging.getLogger(__name__)

# Command yang bisa langsung diproses & dikirim ke DM
_SUPPORTED = {"signal", "price", "ihsg", "regime", "scan", "swing", "sizing", "fascan", "backtest", "kalkulator"}


async def cmd_group_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle semua command dari grup — proses & kirim ke DM user."""
    message = update.effective_message
    user    = update.effective_user
    if not message or not user:
        return

    # Parse command & args — handle /signal@BotName format
    text  = message.text or ""
    parts = text.split()
    if not parts:
        return

    raw_cmd = parts[0].lstrip("/").lower()
    cmd     = raw_cmd.split("@")[0]   # strip @BotName suffix
    args    = parts[1:]

    bot_username = context.bot.username

    if cmd not in _SUPPORTED:
        # Command tidak didukung di grup → redirect ke private
        await message.reply_text(
            f"👋 Untuk akses semua fitur, chat langsung:\n👉 @{bot_username}",
        )
        return

    uid = user.id
    saas.ensure_user(uid, getattr(user, "username", "") or user.first_name or "")

    # Coba proses command dan kirim hasilnya ke DM
    try:
        await _process_and_dm(cmd, args, uid, user, message, context)
    except Forbidden:
        # User belum /start bot — tidak bisa di-DM.
        # Plain text (no parse_mode): Telegram auto-link @username + preserve
        # underscores. Sebelumnya MarkdownV2 + unescaped bot_username bikin
        # "orion_idx_bot" render jadi "orionidxbot" (italic _idx_ swallows underscores).
        mention = f"@{user.username}" if user.username else user.first_name
        await message.reply_text(
            f"❌ {mention}, kamu belum mulai bot ini!\n\n"
            f"Klik @{bot_username} → ketik /start → lalu ulangi perintah di sini.",
        )
    except Exception as e:
        logger.error(f"[GROUP] Error processing /{cmd}: {e}", exc_info=True)
        await message.reply_text("❌ Terjadi error. Coba lagi.")


async def _process_and_dm(cmd, args, uid, user, message, context):
    """Proses command dan kirim hasilnya ke DM. Raise Forbidden kalau belum /start."""
    loop = asyncio.get_event_loop()
    name = user.first_name or "kamu"

    # ── /signal KODE ─────────────────────────────────────────────────────────
    if cmd == "signal":
        if not args:
            await message.reply_text(
                f"ℹ️ Contoh: `/signal BBCA`",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        can_use, used, daily_limit = saas.check_signal_quota(uid)
        if not can_use:
            # Kirim notif kuota ke DM
            await context.bot.send_message(
                chat_id=uid,
                text=(
                    f"⚠️ *Kuota /signal habis\\!*\n\n"
                    f"Sudah pakai *{used}x* hari ini \\(max {daily_limit}x untuk Free\\)\\.\n"
                    "Upgrade ke *Starter* untuk unlimited: /upgrade"
                ),
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            await message.reply_text(
                f"⚠️ {esc(name)}, kuota /signal habis hari ini\\. Cek DM\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        code = args[0].upper().strip()
        # Beri tahu di grup bahwa sedang diproses
        processing = await message.reply_text(
            f"⏳ Menganalisis *{esc(code)}*\\.\\.\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )

        r = await loop.run_in_executor(None, cached_signal, code)
        await processing.delete()

        if r is None:
            await message.reply_text(
                f"❌ Data tidak tersedia untuk *{esc(code)}*\\. Cek kode saham\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        saas.use_signal_quota(uid)
        msg = format_signal_simple(r)

        plan = saas.get_effective_plan(uid)
        if plan == "free":
            _, used_now, limit = saas.check_signal_quota(uid)
            sisa = limit - used_now if limit else 0
            msg += f"\n\n_💡 Sisa kuota hari ini: {sisa}x \\| /upgrade untuk unlimited_"

        await context.bot.send_message(
            chat_id=uid,
            text=msg,
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=signal_keyboard(code),
        )
        await message.reply_text(
            f"📨 Signal *{esc(code)}* sudah dikirim ke DM {esc(name)}\\!",
            parse_mode=ParseMode.MARKDOWN_V2,
        )

    # ── /price KODE ──────────────────────────────────────────────────────────
    elif cmd == "price":
        if not args:
            await message.reply_text(
                "ℹ️ Contoh: `/price BBCA`",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        code = args[0].upper().strip()
        r    = await loop.run_in_executor(None, get_price, code)

        if r is None:
            await message.reply_text(
                f"❌ Data harga tidak tersedia untuk *{esc(code)}*\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        # Harga singkat — cukup balas langsung di grup (tidak sensitif)
        price = r.get("price", 0)
        pct   = r.get("pct", 0)
        chg   = r.get("change", 0)
        arrow = trend_arrow(pct)
        chg_str = f"\\+{fmt_rupiah(chg)}" if chg and chg > 0 else fmt_rupiah(chg)

        await message.reply_text(
            f"*{esc(code)}* {arrow}\n"
            f"💰 Rp *{fmt_rupiah(price)}*  {fmt_pct(pct)} \\({chg_str}\\)\n"
            f"_/signal {esc(code)} untuk analisis lengkap_",
            parse_mode=ParseMode.MARKDOWN_V2,
        )

    # ── /ihsg ─────────────────────────────────────────────────────────────────
    elif cmd == "ihsg":
        m = await loop.run_in_executor(None, cached_macro)
        if not m:
            await message.reply_text("❌ Data IHSG tidak tersedia\\.", parse_mode=ParseMode.MARKDOWN_V2)
            return

        lines = ["*📊 IHSG & Pasar Global*", ""]
        ihsg = m.get("IHSG")
        if ihsg:
            arrow = trend_arrow(ihsg.get("pct", 0))
            lines.append(f"{arrow} *IHSG:* {fmt_rupiah(ihsg.get('price'))} \\({fmt_pct(ihsg.get('pct'))}\\)")

        usd = m.get("USDIDR")
        if usd:
            arrow = trend_arrow(usd.get("pct", 0))
            lines.append(f"{arrow} *USD/IDR:* {fmt_rupiah(usd.get('price'))} \\({fmt_pct(usd.get('pct'))}\\)")

        gold = m.get("GOLD")
        if gold:
            arrow = trend_arrow(gold.get("pct", 0))
            lines.append(f"{arrow} *Gold:* \\${fmt_rupiah(gold.get('price'), 2)} \\({fmt_pct(gold.get('pct'))}\\)")

        oil = m.get("OIL")
        if oil:
            arrow = trend_arrow(oil.get("pct", 0))
            lines.append(f"{arrow} *Oil:* \\${fmt_rupiah(oil.get('price'), 2)} \\({fmt_pct(oil.get('pct'))}\\)")

        # IHSG bisa langsung di grup
        await message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2)

    # ── /regime ───────────────────────────────────────────────────────────────
    elif cmd == "regime":
        r = await loop.run_in_executor(None, cached_regime)
        if not r:
            await message.reply_text("❌ Data regime tidak tersedia\\.", parse_mode=ParseMode.MARKDOWN_V2)
            return

        msg = format_regime(r)
        # Regime info — balas langsung di grup
        await message.reply_text(msg, parse_mode=ParseMode.MARKDOWN_V2)

    # ── /scan [sektor] ────────────────────────────────────────────────────────
    elif cmd == "scan":
        sektor_input = " ".join(args).lower().strip() if args else ""

        # Block scan semua untuk Free user
        if sektor_input in ("all", "semua", "") and not saas.can_scan_all(uid):
            await message.reply_text(
                "🔒 *Scan semua sektor* untuk Starter\\+\\.\n"
                "Pilih sektor dulu, contoh: `/scan perbankan`\n"
                "atau /upgrade untuk akses semua sektor\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        if sektor_input in ("all", "semua", ""):
            codes = WATCHLIST_FLAT
            label = "Semua Saham"
        else:
            codes = None
            label = None
            for sektor_name, sektor_codes in WATCHLIST.items():
                if sektor_input in sektor_name.lower():
                    codes = sektor_codes
                    label = sektor_name
                    break
            if codes is None:
                await message.reply_text(
                    f"❓ Sektor *{esc(sektor_input)}* tidak ditemukan\\.\n"
                    "Contoh: `/scan perbankan`, `/scan energi`",
                    parse_mode=ParseMode.MARKDOWN_V2,
                )
                return

        processing = await message.reply_text(
            f"🔄 Scanning *{esc(label)}* \\({len(codes)} saham\\)\\.\\.\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )

        async def _analyze_one(c):
            try:
                return await loop.run_in_executor(None, cached_signal, c)
            except Exception:
                return None

        results = await asyncio.gather(*[_analyze_one(c) for c in codes])
        results = [r for r in results if r is not None]
        await processing.delete()

        if not results:
            await message.reply_text(
                f"❌ Tidak ada data untuk *{esc(label)}*\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        msg = format_scan_results(results, sektor=label)
        # Scan result — kirim ke DM supaya tidak spam grup
        await context.bot.send_message(
            chat_id=uid,
            text=msg,
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        await message.reply_text(
            f"📨 Hasil scan *{esc(label)}* sudah dikirim ke DM {esc(name)}\\!",
            parse_mode=ParseMode.MARKDOWN_V2,
        )

    # ── /swing KODE ───────────────────────────────────────────────────────────
    elif cmd == "swing":
        if not args:
            await message.reply_text("ℹ️ Contoh: `/swing BBCA`", parse_mode=ParseMode.MARKDOWN_V2)
            return
        if not saas.can_use_swing(uid):
            await context.bot.send_message(
                chat_id=uid,
                text="🔒 */swing* tersedia mulai paket *Starter*\\. Ketik /upgrade untuk info\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            await message.reply_text(
                f"🔒 {esc(name)}, fitur ini untuk Starter\\+\\. Cek DM\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return
        code = args[0].upper().strip()
        processing = await message.reply_text(
            f"⏳ Swing setup *{esc(code)}*\\.\\.\\.", parse_mode=ParseMode.MARKDOWN_V2
        )
        r = await loop.run_in_executor(None, cached_signal, code)
        await processing.delete()
        if r is None:
            await message.reply_text(
                f"❌ Data tidak tersedia untuk *{esc(code)}*\\.", parse_mode=ParseMode.MARKDOWN_V2
            )
            return
        msg = format_swing(r)
        await context.bot.send_message(
            chat_id=uid, text=msg,
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=signal_keyboard(code),
        )
        await message.reply_text(
            f"📨 Swing *{esc(code)}* dikirim ke DM {esc(name)}\\!",
            parse_mode=ParseMode.MARKDOWN_V2,
        )

    # ── /sizing KODE — redirect ke DM (butuh modal input interaktif) ─────────
    elif cmd == "sizing":
        bot_uname = context.bot.username
        await context.bot.send_message(
            chat_id=uid,
            text=f"📐 Gunakan */sizing* di private chat untuk hasil lengkap:\n👉 @{esc(bot_uname)}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        await message.reply_text(
            f"📨 {esc(name)}, info sizing dikirim ke DM\\!", parse_mode=ParseMode.MARKDOWN_V2
        )

    # ── /fascan — redirect ke DM (scan 60 saham, hasil panjang) ──────────────
    elif cmd == "fascan":
        bot_uname = context.bot.username
        await context.bot.send_message(
            chat_id=uid,
            text=f"🔬 Gunakan */fascan* di private chat \\(scan 60 saham, lebih cepat di DM\\):\n👉 @{esc(bot_uname)}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        await message.reply_text(
            f"📨 {esc(name)}, info fascan dikirim ke DM\\!", parse_mode=ParseMode.MARKDOWN_V2
        )

    # ── /backtest KODE ────────────────────────────────────────────────────────
    elif cmd == "backtest":
        if not args:
            await message.reply_text("ℹ️ Contoh: `/backtest BBCA 2y`", parse_mode=ParseMode.MARKDOWN_V2)
            return
        if not saas.can_use_backtest(uid):
            await context.bot.send_message(
                chat_id=uid,
                text="🔒 */backtest* tersedia untuk paket *Pro*\\. Ketik /upgrade untuk info\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            await message.reply_text(
                f"🔒 {esc(name)}, fitur ini untuk Pro\\. Cek DM\\.", parse_mode=ParseMode.MARKDOWN_V2
            )
            return
        code   = args[0].upper().strip()
        period = args[1] if len(args) > 1 and args[1] in ("1y", "2y", "3y") else "2y"
        processing = await message.reply_text(
            f"⏳ Backtest *{esc(code)}* \\({esc(period)}\\)\\.\\.\\.", parse_mode=ParseMode.MARKDOWN_V2
        )
        try:
            bt = await loop.run_in_executor(None, cached_backtest, code, period)
        except Exception:
            bt = None
        await processing.delete()
        if not bt:
            await message.reply_text(
                f"❌ Data backtest tidak tersedia untuk *{esc(code)}*\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return
        total_trades = bt.get("total_trades", 0)
        win_rate     = bt.get("win_rate", 0)
        net_return   = bt.get("total_return", 0)
        max_dd       = bt.get("max_drawdown", 0)
        wr_emoji  = "🟢" if win_rate >= 55 else "🟡" if win_rate >= 45 else "🔴"
        ret_emoji = "📈" if net_return > 0 else "📉"
        bt_msg = "\n".join([
            f"*📊 Backtest — {esc(code)} \\({esc(period)}\\)*",
            "",
            f"📋 Total trade: *{total_trades}*",
            f"{wr_emoji} Win rate: *{esc(f'{win_rate:.1f}')}%*",
            f"{ret_emoji} Net return: *{esc(f'{net_return:+.1f}')}%*",
            f"📉 Max drawdown: *{esc(f'{max_dd:.1f}')}%*",
            "",
            "_⚠️ Performa historis tidak menjamin hasil masa depan\\._",
        ])
        await context.bot.send_message(
            chat_id=uid, text=bt_msg, parse_mode=ParseMode.MARKDOWN_V2
        )
        await message.reply_text(
            f"📨 Backtest *{esc(code)}* dikirim ke DM {esc(name)}\\!",
            parse_mode=ParseMode.MARKDOWN_V2,
        )

    # ── /kalkulator — redirect ke DM (interaktif, butuh state) ───────────────
    elif cmd == "kalkulator":
        bot_uname = context.bot.username
        await context.bot.send_message(
            chat_id=uid,
            text=f"🧮 */kalkulator* perlu digunakan di private chat \\(butuh input interaktif\\):\n👉 @{esc(bot_uname)}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        await message.reply_text(
            f"📨 {esc(name)}, link kalkulator dikirim ke DM\\!", parse_mode=ParseMode.MARKDOWN_V2
        )
