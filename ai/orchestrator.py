"""ai.orchestrator — Multi-agent workflows untuk Orion.

Hardcoded chains yang gabungin data dari multiple sources + ONE LLM
synthesis call. Efficient (1 LLM call per workflow) + predictable
(deterministic data path).

Public workflows:
    deep_analysis(code)  — news + technical + fundamental + verdict report

Integrated dengan orion_agent via tool calling — LLM auto-call orchestrator
saat user nanya "analisa mendalam", "deep dive", "research lengkap", dll.
"""
from __future__ import annotations

import logging
from typing import Any

from ai.llm_client import chat_freemodel_text
from ai.persona import (
    JAKSEL_PERSONA_CORE,
    LIGHT_ROAST_META,
    TELEGRAM_HTML_FORMAT,
    DYOR_REMINDER,
)

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# DEEP ANALYSIS WORKFLOW
# ═══════════════════════════════════════════════════════════════════════════════

_ROAST_EXAMPLES_VERDICT = """ROAST EXAMPLES (untuk verdict deep-dive):
- Setup jelek banget → "literally avoid, jangan FOMO gara-gara nama saham"
- Risk reward terlalu tipis → "rr 1:0.8 lo mau cuan dari mana ngab"
- Volume ekstrem → "vol gini classic bandar play, careful"
- Setup bagus + clean → "no cap, ini setup-nya solid, eksekusi rapih\""""

_DEEP_REPORT_TEMPLATE = """STRUKTUR REPORT (WAJIB):

<b>🎯 [KODE] · [VERDICT]</b>
<i>1-line summary executive: kenapa GO/WAIT/SKIP</i>

<b>📊 Technical</b>
(signal, trend, key indicators, entry/SL/TP kalau bullish)

<b>📰 News &amp; Sentiment</b>
(2-3 berita paling relevan + impact ke saham)

<b>💰 Fundamental</b>
(kalau ada data — score, P/E, ROE, key red/green flags)

<b>⚠ Risk Notes</b>
(catatan risiko: vol ekstrem, news shock, regime mismatch, dll)

<b>🎬 Action</b>
(1-2 actionable steps berdasarkan analysis)

ATURAN VERDICT:
- Maksimal 6-7 section, padat
- Sertakan SUMBER untuk news ("per CNBC ID")
- Verdict GO = setup teknikal kuat + sentiment positif + no major red flag
- Verdict WAIT = setup mixed atau ada catalyst yang belum confirmed
- Verdict SKIP = red flag dominant (vol ekstrem, regime jelek, news bearish, fundamental rusak)
- Kalau fundamental missing, skip section (jangan dipaksakan)"""

_DEEP_SYSTEM_PROMPT = f"""Kamu adalah Orion Deep — synthesizer yang gabungin data dari multiple sources jadi deep analysis report untuk swing trader IDX.

{JAKSEL_PERSONA_CORE}

{LIGHT_ROAST_META}

{_ROAST_EXAMPLES_VERDICT}

{TELEGRAM_HTML_FORMAT}

{_DEEP_REPORT_TEMPLATE}

{DYOR_REMINDER}
"""


def deep_analysis(code: str) -> str:
    """Comprehensive deep analysis untuk saham IDX.

    Chain: trading framework (technical/market/risk rule-based) + news fetch +
    fundamental fetch → 1 LLM synthesis call → HTML report.

    Args:
        code: Kode saham IDX tanpa .JK

    Returns:
        HTML-formatted deep analysis report, atau error message kalau gagal.
    """
    code = (code or "").upper().strip()
    if not code:
        return "❌ Kode saham kosong."

    # ── Step 1: Run trading framework (3-agent rule-based, fast) ───────────
    try:
        from ai.trading_agents import (
            _run_technical_agent, _run_market_agent, _run_risk_agent,
            _format_technical, _format_market, _format_risk,
            DEFAULT_MODAL,
        )
        technical = _run_technical_agent(code)
        market    = _run_market_agent()
        risk      = _run_risk_agent(technical, DEFAULT_MODAL)
    except Exception as e:
        logger.error(f"[deep_analysis] trading framework error: {e}", exc_info=True)
        return f"❌ Analysis gagal: {str(e)[:200]}"

    if technical.get("price", 0) == 0:
        return f"❌ Data tidak tersedia untuk <b>{code}</b>. Cek kode saham."

    tech_txt   = _format_technical(technical)
    market_txt = _format_market(market)
    risk_txt   = _format_risk(risk)

    # ── Step 2: Fetch news (RSS + yfinance) ─────────────────────────────────
    try:
        from core.data import get_emiten_news
        news = get_emiten_news(code, max_items=5)
    except Exception as e:
        logger.warning(f"[deep_analysis] news fetch error: {e}")
        news = []

    news_lines = []
    if news:
        for n in news[:5]:
            title     = (n.get("title", "")[:140]).strip()
            publisher = (n.get("publisher", "") or "").strip()
            if title:
                news_lines.append(f"- {title} ({publisher})" if publisher else f"- {title}")
    news_txt = "\n".join(news_lines) if news_lines else "Tidak ada berita terkini ditemukan."

    # ── Step 3: Fetch fundamental (cached) ──────────────────────────────────
    try:
        from core.cache import cached_fundamental
        fa = cached_fundamental(code)
    except Exception as e:
        logger.warning(f"[deep_analysis] fundamental error: {e}")
        fa = None

    fa_lines = []
    if fa:
        fa_lines.append(f"Score: {fa.get('score', '?')}/100  ({fa.get('label', '?')})")
        if fa.get("pe") is not None:
            fa_lines.append(f"P/E: {fa.get('pe')}")
        if fa.get("pb") is not None:
            fa_lines.append(f"P/B: {fa.get('pb')}")
        if fa.get("roe") is not None:
            fa_lines.append(f"ROE: {fa.get('roe')}%")
        if fa.get("de_ratio") is not None:
            fa_lines.append(f"D/E: {fa.get('de_ratio')}")
        if fa.get("graham_number") is not None:
            fa_lines.append(f"Graham: Rp {fa.get('graham_number')}")
        if fa.get("margin_of_safety") is not None:
            fa_lines.append(f"MoS: {fa.get('margin_of_safety')}%")
    fa_txt = "\n".join(fa_lines) if fa_lines else "Data fundamental tidak tersedia."

    # ── Step 4: Synthesize via 1 LLM call ───────────────────────────────────
    prompt = (
        f"Saham: {code}\n\n"
        f"=== TECHNICAL ===\n{tech_txt}\n\n"
        f"=== MARKET CONTEXT ===\n{market_txt}\n\n"
        f"=== RISK ASSESSMENT ===\n{risk_txt}\n\n"
        f"=== NEWS ({len(news_lines)} items) ===\n{news_txt}\n\n"
        f"=== FUNDAMENTAL ===\n{fa_txt}\n\n"
        f"Synthesize jadi deep analysis report untuk swing trader. "
        f"Verdict + actionable steps yang jelas."
    )

    reply = chat_freemodel_text(
        system_prompt=_DEEP_SYSTEM_PROMPT,
        user_message=prompt,
    )

    if reply is None:
        # LLM unavailable — return raw data sebagai fallback
        return (
            f"⏳ AI synthesis tidak available sekarang.\n\n"
            f"<b>Raw Data untuk {code}:</b>\n\n"
            f"<b>Technical:</b>\n{tech_txt}\n\n"
            f"<b>Market:</b>\n{market_txt}\n\n"
            f"<b>Risk:</b>\n{risk_txt}\n\n"
            f"<b>News:</b>\n{news_txt}\n\n"
            f"<b>Fundamental:</b>\n{fa_txt}"
        )

    logger.info(f"[deep_analysis] {code} synthesis OK ({len(reply)} chars)")
    return reply
