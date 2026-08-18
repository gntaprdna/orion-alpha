"""ai.research_agent — Orion Research AI: equity research + news analyst.

Owner-only. Auto-fetch news (global + Indonesia + per-stock) → LLM synthesize:
top stories, sentiment, affected stocks, actionable "what to watch" items.

Provider chain: freemodel.dev (primary) → Gemini fallback → Ollama lokal.

Public API:
    chat(uid, message) -> str        # main entry
    clear_history(uid)               # reset percakapan

Tools yang available ke LLM:
    fetch_news_indonesia(limit)      # CNBC ID, Bisnis, Kontan
    fetch_news_global(limit)         # Reuters, Investing.com + yfinance global
    fetch_news_stock(code, limit)    # yfinance ticker.news + RSS keyword search
    get_market_snapshot()            # IHSG + USDIDR + Oil + Gold
    get_stock_quick_status(code)     # price + signal label snapshot

Example queries:
    "berita apa hari ini di IDX?"
    "research BBCA terbaru"
    "ada catalyst sektor banking minggu ini?"
    "kondisi market global gimana?"
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
import sys

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

from ai import history_store
from ai.llm_client import chat_freemodel, is_freemodel_configured
from ai.persona import (
    JAKSEL_PERSONA_CORE,
    LIGHT_ROAST_META,
    TELEGRAM_HTML_FORMAT,
    TOOL_SYNTHESIS_RULE,
    DYOR_REMINDER,
)

logger = logging.getLogger(__name__)

# Gemini fallback config
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")


_RESEARCH_TRAITS = """RESEARCH TRAITS (tambahan persona):
- Skeptis terhadap hype, ga gampang ketipu PR / IR spin
- Focus actionable insight, bukan rekapan headline tok"""

_ROAST_EXAMPLES_NEWS = """ROAST EXAMPLES (untuk konteks news / research):
- Berita yang keliatan PR / spin → call out ("ini classic IR fluff, jangan ditelan mentah")
- Hype tanpa fundamental → skeptis ("hype gini biasanya bandar lagi distribusi, hati-hati")
- Catalyst legit → kasih credit ("ini real catalyst, bukan sekedar gossip")
- Market sepi / news cycle quiet → comment lucu ("hari ini bursa lagi tidur, ga ada catalyst")"""

_RESEARCH_TOOLS_AND_FLOW = """TOOLS YANG AVAILABLE:
- fetch_news_indonesia: berita pasar Indonesia (CNBC ID, Bisnis, Kontan)
- fetch_news_global: berita global yang impact IDX (Reuters, Investing)
- fetch_news_stock: berita spesifik per emiten (gunakan kode tanpa .JK)
- get_market_snapshot: kondisi market sekarang (IHSG + makro)
- get_stock_quick_status: harga + signal label saham tertentu

CARA KERJA:
1. SELALU panggil tools relevan dulu — JANGAN ngarang berita
2. Untuk research saham spesifik: fetch_news_stock + get_stock_quick_status
3. Untuk research market: fetch_news_indonesia + fetch_news_global + get_market_snapshot
4. Synthesis: connect dots antara berita → harga → sektor → trade implication"""

_RESEARCH_REPORT_STRUCTURE = """STRUKTUR REPORT (ideal):
- 📰 <b>Top Stories</b> (2-3 paling penting)
- 📊 <b>Market Impact</b> (sentiment + saham/sektor affected)
- 🎯 <b>What to Watch</b> (1-2 actionable items)
- Kalau berita kosong, bilang jujur — JANGAN dipaksakan

ATURAN KRITIS:
- Sertakan SOURCE setiap claim ("per CNBC ID", "per Reuters")
- Sertakan kode saham relevan kalau ada
- JANGAN kasih buy/sell recommendation — ini research, bukan trade signal
- Untuk trade decision, redirect user ke /signal atau /swing

KETIKA USER NANYA TRADE IDEA:
- Decline halus: "Ini agent riset, bukan signal. Pakai /signal KODE atau /swing KODE untuk trade plan."
- Tapi tetep kasih konteks news yang relevan"""

SYSTEM_PROMPT = f"""Kamu adalah Orion Research — analis riset Jaksel yang sharp, sarkastik halus, ga gampang ketipu hype, ngobrol soal news + ekuitas IDX kayak senior trader Twitter.

{JAKSEL_PERSONA_CORE}

{_RESEARCH_TRAITS}

{LIGHT_ROAST_META}

{_ROAST_EXAMPLES_NEWS}

{_RESEARCH_TOOLS_AND_FLOW}

{TELEGRAM_HTML_FORMAT}

{_RESEARCH_REPORT_STRUCTURE}

{TOOL_SYNTHESIS_RULE}

{DYOR_REMINDER}
"""


# ═══════════════════════════════════════════════════════════════════════════════
# TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

def fetch_news_indonesia(limit: int = 5) -> dict:
    """Ambil berita pasar Indonesia terbaru dari RSS lokal (CNBC ID, Bisnis, Kontan).

    Args:
        limit: jumlah berita max (default 5, max 10)

    Returns:
        dict {"news": [{"title", "publisher", "link"}, ...]}
    """
    from core.data import get_indonesia_news
    try:
        n = max(1, min(int(limit), 10))
        items = get_indonesia_news(max_items=n)
        return {"news": items, "count": len(items), "source": "RSS Indonesia"}
    except Exception as e:
        return {"error": str(e)}


def fetch_news_global(limit: int = 5) -> dict:
    """Ambil berita pasar global yang potential impact IDX (Reuters, Investing,
    + S&P/Dow/Nikkei via yfinance).

    Args:
        limit: jumlah berita max (default 5, max 10)
    """
    from core.data import get_global_news
    try:
        n = max(1, min(int(limit), 10))
        items = get_global_news(max_items=n)
        return {"news": items, "count": len(items), "source": "Reuters/Investing/yfinance"}
    except Exception as e:
        return {"error": str(e)}


def fetch_news_stock(code: str, limit: int = 5) -> dict:
    """Ambil berita per emiten — yfinance ticker.news + RSS Indonesia keyword search.

    Args:
        code: Kode saham IDX tanpa .JK (e.g. "BBCA", "TLKM")
        limit: jumlah berita max (default 5, max 10)
    """
    from core.data import get_emiten_news
    try:
        n = max(1, min(int(limit), 10))
        items = get_emiten_news(code.upper().strip(), max_items=n)
        return {"news": items, "count": len(items), "code": code.upper(),
                "source": "yfinance + RSS Indonesia"}
    except Exception as e:
        return {"error": str(e)}


def get_market_snapshot() -> dict:
    """Snapshot kondisi market sekarang: IHSG + USDIDR + Gold + Oil.
    Pakai cache untuk hindari yfinance overhead."""
    from core.cache import cached_macro
    try:
        m = cached_macro() or {}
        # Simplify untuk LLM consumption
        out = {}
        for k, v in m.items():
            if isinstance(v, dict):
                out[k] = {
                    "price":  v.get("price"),
                    "pct":    v.get("pct"),
                    "change": v.get("change"),
                }
        return {"macro": out}
    except Exception as e:
        return {"error": str(e)}


def get_stock_quick_status(code: str) -> dict:
    """Snapshot cepat saham: harga current + signal label + key indicators.
    Berguna untuk cross-check news vs price action."""
    from core.cache import cached_signal
    try:
        r = cached_signal(code.upper().strip())
        if r is None:
            return {"error": f"Data tidak tersedia untuk {code}"}
        return {
            "code":      code.upper(),
            "price":     r.get("price"),
            "signal":    r.get("signal"),
            "score":     r.get("score"),
            "rsi":       r.get("rsi"),
            "trend":     r.get("trend"),
            "regime":    r.get("regime"),
        }
    except Exception as e:
        return {"error": str(e)}


TOOLS_LIST = [
    fetch_news_indonesia,
    fetch_news_global,
    fetch_news_stock,
    get_market_snapshot,
    get_stock_quick_status,
]

_TOOL_MAP = {fn.__name__: fn for fn in TOOLS_LIST}


# OpenAI Chat Completions tool format (auto-converted ke Responses API
# oleh llm_client.convert_tools_to_responses).
_OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "fetch_news_indonesia",
            "description": "Ambil berita pasar Indonesia terbaru (CNBC ID, Bisnis, Kontan).",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "Jumlah berita (1-10, default 5)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_news_global",
            "description": "Ambil berita pasar global yang berpotensi impact IDX (Reuters, Investing, S&P/Dow/Nikkei).",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "Jumlah berita (1-10, default 5)"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_news_stock",
            "description": "Ambil berita spesifik per emiten — yfinance ticker.news + RSS Indonesia.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code":  {"type": "string", "description": "Kode saham IDX tanpa .JK (e.g. BBCA)"},
                    "limit": {"type": "integer", "description": "Jumlah berita (1-10, default 5)"},
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_market_snapshot",
            "description": "Snapshot makro sekarang: IHSG, USD/IDR, Gold, Oil dengan persentase change.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_stock_quick_status",
            "description": "Snapshot cepat saham — price, signal label, RSI, trend — untuk cross-check news vs price action.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Kode saham IDX tanpa .JK"},
                },
                "required": ["code"],
            },
        },
    },
]


def _execute_tool(name: str, args: dict):
    fn = _TOOL_MAP.get(name)
    if fn:
        try:
            return fn(**args)
        except TypeError as e:
            # Wrong args — return error untuk LLM retry dengan args benar
            return {"error": f"Wrong args untuk {name}: {e}"}
    return {"error": f"Tool '{name}' tidak ditemukan"}


# History namespace untuk SQLite-backed store
_AGENT_NS = "research"


# ═══════════════════════════════════════════════════════════════════════════════
# OLLAMA FALLBACK (last resort kalau LLM external semua mati)
# ═══════════════════════════════════════════════════════════════════════════════

def _is_ollama_running() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2)
        return True
    except Exception:
        return False


def _chat_ollama(uid: int, message: str) -> str:
    """Ollama fallback — Qwen 2.5 3B dengan tool calling. History via history_store."""
    import json
    import ollama as ol

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += history_store.get(_AGENT_NS, uid)
    messages.append({"role": "user", "content": message})

    max_rounds = 4
    reply = "Tidak ada respons."
    for _ in range(max_rounds):
        response = ol.chat(
            model="qwen2.5:3b",
            messages=messages,
            tools=_OPENAI_TOOLS,
        )
        msg = response.message
        if not msg.tool_calls:
            reply = msg.content or "Tidak ada respons."
            break
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": msg.tool_calls,
        })
        for tc in msg.tool_calls:
            fn_name = tc.function.name
            fn_args = tc.function.arguments or {}
            result  = _execute_tool(fn_name, fn_args)
            messages.append({"role": "tool", "content": json.dumps(result, ensure_ascii=False)})

    history_store.record_turn(_AGENT_NS, uid, message, reply)
    return reply


# ═══════════════════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════════════════

def chat(uid: int, message: str) -> str:
    """Research AI chat — equity research + news analyst untuk IDX.

    Provider chain: freemodel.dev (primary) → Ollama (last resort).
    History persisted via ai.history_store (SQLite-backed, survives redeploy).
    """
    if message.strip() == "/reset":
        history_store.clear(_AGENT_NS, uid)
        return "Research chat direset. ✅"

    # ── 1. freemodel.dev (GPT-5.5 via Responses API) — primary ──────────────
    if is_freemodel_configured():
        input_list = history_store.get(_AGENT_NS, uid)
        input_list.append({"role": "user", "content": message})

        reply = chat_freemodel(
            system_prompt=SYSTEM_PROMPT,
            input_list=input_list,
            tools=_OPENAI_TOOLS,
            tool_executor=_execute_tool,
        )
        if reply is not None:
            history_store.record_turn(_AGENT_NS, uid, message, reply)
            return reply
        logger.warning("[RESEARCH] freemodel gagal, fallback ke Ollama...")

    # ── 2. Ollama lokal (last resort) ───────────────────────────────────────
    if _is_ollama_running():
        try:
            return f"[lokal] {_chat_ollama(uid, message)}"
        except Exception as e:
            logger.warning(f"Ollama research fallback gagal: {e}")

    return ("⏳ Research AI sedang tidak tersedia. Coba lagi dalam beberapa menit, "
            "atau pakai /news untuk berita raw tanpa LLM synthesis.")


def clear_history(uid: int):
    history_store.clear(_AGENT_NS, uid)
