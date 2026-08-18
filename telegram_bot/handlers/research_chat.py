"""telegram_bot.handlers.research_chat — Research AI handler (owner only).

Equity research + news analyst untuk IDX. Switch mode via /research, lalu
ketik pertanyaan natural. Output: structured news summary + market impact +
what-to-watch (HTML formatted).

Owner-only — sama dengan /ai, /portfolio, /content, /trading.
"""
import asyncio
import io
import logging
import re
from datetime import datetime

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.config import WIB
from telegram_bot.config import OWNER_TELEGRAM_ID
from telegram_bot.handlers.ai_chat import set_mode

logger = logging.getLogger(__name__)

# Natural-language PDF export intent (no slash command — AI features triggered in-chat)
_PDF_VERBS = ("export", "bikin", "buat", "jadiin", "jadikan", "download", "unduh",
              "simpan", "save", "generate", "cetak", "print", "ke pdf", "jadi pdf",
              "dalam pdf", "format pdf")


def _is_pdf_export(msg: str) -> bool:
    m = (msg or "").lower().strip()
    if "pdf" not in m:
        return False
    if m.split()[0] in ("pdf",) or m in ("pdf", "export pdf", "pdf dong", "mau pdf",
                                          "minta pdf", "export ke pdf"):
        return True
    return any(v in m for v in _PDF_VERBS)


def _pdf_count(msg: str) -> int:
    """N respons terakhir yang mau digabung. 'export pdf 3' → 3. Default 1, cap 10."""
    m = re.search(r"\b(\d{1,2})\b", msg or "")
    return max(1, min(int(m.group(1)), 10)) if m else 1


def _detect_ticker(text: str) -> str | None:
    """Cari kode saham yang dikenal di teks topik (buat judul report)."""
    try:
        from core.config import ALL_IDX_STOCKS, WATCHLIST_FLAT, WATCHLIST_BROADCAST
        known = set(ALL_IDX_STOCKS) | set(WATCHLIST_FLAT) | set(WATCHLIST_BROADCAST)
    except Exception:
        known = set()
    for tok in re.findall(r"[A-Za-z]{3,5}", text or ""):
        if tok.upper() in known:
            return tok.upper()
    return None


def _qa_pairs(hist: list[dict]) -> list[tuple[str, str]]:
    """Pasangkan (pertanyaan_user, respons_assistant) urut kronologis."""
    pairs: list[tuple[str, str]] = []
    pending_user = ""
    for h in hist:
        role, content = h.get("role"), h.get("content") or ""
        if role == "user" and not _is_pdf_export(content):
            pending_user = content
        elif role == "assistant" and content:
            pairs.append((pending_user, content))
            pending_user = ""
    return pairs


async def _export_research_pdf(update: Update, n: int = 1):
    """Render N respons research terakhir jadi PDF terstruktur, kirim sbg dokumen."""
    uid = update.effective_user.id
    from ai import history_store
    pairs = _qa_pairs(history_store.get("research", uid))
    if not pairs:
        await update.message.reply_text(
            "📭 Belum ada hasil research buat di-export. Tanya dulu sesuatu, baru minta PDF."
        )
        return

    sel = pairs[-n:]
    if len(sel) == 1:
        topic, body = sel[0]
        ticker = _detect_ticker(topic)
        title = f"Equity Research — {ticker}" if ticker else "Orion Research Report"
        subtitle = (topic[:118] + "…") if len(topic) > 118 else topic
        sections = [(None, body)]
        fname_tag = (ticker or "orion").lower()
    else:
        title = "Orion Research Digest"
        subtitle = f"{len(sel)} riset terakhir · {datetime.now(WIB).strftime('%d %b %Y')}"
        sections = [
            (f"{i}. {(topic or 'Research').strip()[:80]}", body)
            for i, (topic, body) in enumerate(sel, 1)
        ]
        fname_tag = f"digest_{len(sel)}"

    await update.message.chat.send_action("upload_document")
    loop = asyncio.get_event_loop()
    try:
        from core.report_pdf import render_report
        pdf_bytes = await loop.run_in_executor(None, render_report, title, sections, subtitle)
    except Exception as e:
        logger.error(f"[research pdf] gagal render: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Gagal bikin PDF: {str(e)[:150]}")
        return

    bio = io.BytesIO(pdf_bytes)
    fname = f"riset_{fname_tag}_{datetime.now(WIB).strftime('%Y%m%d')}.pdf"
    bio.name = fname
    cap = ("📄 Research report — Orion Alpha" if len(sel) == 1
           else f"📄 Research digest ({len(sel)} riset) — Orion Alpha")
    await update.message.reply_document(document=bio, filename=fname, caption=cap)


def _is_owner(update: Update) -> bool:
    user = update.effective_user
    return (
        user is not None
        and OWNER_TELEGRAM_ID > 0
        and user.id == OWNER_TELEGRAM_ID
    )


async def cmd_research(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/research — Switch ke mode Research AI."""
    if not _is_owner(update):
        return
    set_mode(update.effective_user.id, "research")
    msg = (
        "📰 <b>Mode: Research AI</b>\n\n"
        "Equity research + news analyst untuk IDX.\n"
        "Auto-fetch news + LLM synthesis: top stories, sentiment, affected stocks, "
        "what to watch.\n\n"
        "<b>Cara pakai:</b>\n"
        "• <code>berita apa hari ini?</code>\n"
        "• <code>research BBCA terbaru</code>\n"
        "• <code>catalyst sektor banking minggu ini?</code>\n"
        "• <code>kondisi market global gimana?</code>\n\n"
        "📄 <code>export pdf</code> = simpan hasil terakhir · <code>export pdf 3</code> = gabung 3 riset terakhir.\n\n"
        "Ketik /ai untuk kembali ke Orion Alpha AI\n"
        "Ketik /rreset untuk reset percakapan\n\n"
        "<i>Powered by AI · Sumber: Reuters, CNBC ID, Bisnis, Kontan, yfinance</i>"
    )
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)


async def cmd_research_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/rreset — reset history research AI."""
    if not _is_owner(update):
        return
    from ai.research_agent import clear_history
    uid = update.effective_user.id
    clear_history(uid)
    await update.message.reply_text("🔄 Research AI direset.")


async def handle_research_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle pesan research dari owner. Dipanggil oleh ai_chat mode router."""
    if not _is_owner(update):
        return

    message = update.message.text or ""
    if not message.strip():
        return

    uid = update.effective_user.id

    # Natural-language PDF export — intercept sebelum LLM (no slash command)
    if _is_pdf_export(message):
        await _export_research_pdf(update, n=_pdf_count(message))
        return

    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        from ai.research_agent import chat
        response = await loop.run_in_executor(None, chat, uid, message)
    except Exception as e:
        logger.error(f"[research] error: {e}", exc_info=True)
        response = f"❌ Error: {str(e)[:200]}"

    try:
        await update.message.reply_text(
            response, parse_mode=ParseMode.HTML, disable_web_page_preview=True,
        )
    except Exception:
        # HTML parse error → fallback ke plain text
        plain = re.sub(r"<[^>]+>", "", response)
        await update.message.reply_text(plain[:4000])
