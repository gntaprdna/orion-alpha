"""ai.agent — Orion Alpha AI Agent.

Menyediakan chat() function yang bisa dipanggil dari Telegram handler.
AI bisa memanggil tools dari core/ untuk menjawab pertanyaan tentang saham IDX.

Provider chain (urut prioritas):
  1. freemodel.dev (OpenAI Responses API) — kalau FREEMODEL_API_KEY set
  2. OpenRouter (OpenAI Chat Completions API, free models)
  3. Ollama lokal (qwen2.5:3b) — last resort kalau service eksternal mati
"""
import os
import json
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

from openai import OpenAI

from ai import history_store
from ai.llm_client import chat_freemodel, is_freemodel_configured
from ai.persona import (
    JAKSEL_PERSONA_CORE,
    LIGHT_ROAST_META,
    TELEGRAM_HTML_FORMAT,
    TOOL_SYNTHESIS_RULE,
    SR_LEVEL_RULES,
    DYOR_REMINDER,
)

# History namespace untuk SQLite-backed store (terpisah dari research/portfolio/content).
_AGENT_NS = "orion"

logger = logging.getLogger(__name__)

# ── OpenRouter (Chat Completions API, fallback) ──────────────────────────────
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

if not (is_freemodel_configured() or OPENROUTER_API_KEY):
    logger.warning("[AI] Tidak ada FREEMODEL_API_KEY maupun OPENROUTER_API_KEY — fitur AI akan disabled (Ollama lokal masih bisa dipakai kalau jalan)")


_ROAST_EXAMPLES_GENERAL = """ROAST EXAMPLES (konteks chat general):
- Pemula nanya hal basic → jawab + ledekan ringan ("RSI lo baru tau? itu basic banget anjir")
- Setup jelek / saham gocap suspicious → call out dengan sarkasme ("ini classic dump-the-bagholder pattern, jangan ikut-ikutan FOMO")
- User skip SL atau over-leverage → roast dengan honest tone ("diet SL lagi? bestie, jangan deh")
- Market sideways / berita absurd → comment lucu ("market lagi tidur, jangan bangun-bangunin")"""

_LENGTH_RULE = "Maksimal 3-4 section per respons buat chat general."

_CHANNEL_CONTENT_RULES = """KALAU BUAT KONTEN CHANNEL:
- Tone: tegas, informatif, menarik — bukan hype atau lebay
- Struktur: signal → level penting → setup → hashtag
- Jangan pakai terlalu banyak emoji di konten channel
- Sertakan disclaimer singkat di bawah"""

SYSTEM_PROMPT = f"""Kamu adalah Orion Alpha AI — senior trader Jaksel yang sharp, asik, suka roast halus, no-bullshit pas ngobrol soal saham IDX.

{JAKSEL_PERSONA_CORE}

{LIGHT_ROAST_META}

{_ROAST_EXAMPLES_GENERAL}

{TELEGRAM_HTML_FORMAT}
{_LENGTH_RULE}

{TOOL_SYNTHESIS_RULE}

{SR_LEVEL_RULES}

{_CHANNEL_CONTENT_RULES}

{DYOR_REMINDER}
"""


# ═══════════════════════════════════════════════════════════════════════════════
# TOOLS — fungsi yang bisa dipanggil AI secara otomatis
# ═══════════════════════════════════════════════════════════════════════════════

def get_stock_signal(code: str) -> dict:
    """Ambil analisis sinyal teknikal lengkap untuk saham IDX.

    Args:
        code: Kode saham IDX tanpa .JK, contoh: BBCA, TLKM, GOTO

    Returns:
        Dict berisi signal, score, RSI, MACD, harga, support, resistance, entry, SL, TP
    """
    from core.cache import cached_signal
    try:
        result = cached_signal(code.upper().strip())
        if result is None:
            return {"error": f"Data tidak tersedia untuk {code}"}
        price = result.get("price") or 0
        raw_support = result.get("support", [])
        raw_resist = result.get("resist", [])

        # Filter: support harus di bawah harga, resistance di atas harga
        support = sorted([s for s in raw_support if s < price], reverse=True)[:3]
        resist  = sorted([r for r in raw_resist  if r > price])[:3]

        return {
            "code": result.get("code"),
            "price": price,
            "signal": result.get("signal"),
            "score": result.get("score"),
            "rsi": round(result.get("rsi", 0), 1),
            "macd_cross": result.get("macd_cross"),
            "trend": result.get("trend"),
            "volume_signal": result.get("volume_signal"),
            "support": support,
            "resist": resist,
            "entry": result.get("entry"),
            "sl": result.get("sl"),
            "tp1": result.get("tp1"),
            "tp2": result.get("tp2"),
            "rr": result.get("rr"),
            "regime": result.get("regime"),
            "confluence": result.get("confluence", 0),
        }
    except Exception as e:
        return {"error": str(e)}


def get_stock_price(code: str) -> dict:
    """Ambil harga terkini saham IDX.

    Args:
        code: Kode saham IDX tanpa .JK, contoh: BBCA, TLKM

    Returns:
        Dict berisi harga, perubahan harga, persentase perubahan, volume
    """
    from core.data import get_price
    try:
        result = get_price(code.upper().strip())
        if result is None:
            return {"error": f"Harga tidak tersedia untuk {code}"}
        return result
    except Exception as e:
        return {"error": str(e)}


def get_market_condition() -> dict:
    """Ambil kondisi market IDX saat ini: regime (bull/bear/sideways), IHSG, USD/IDR, Gold, Oil.

    Returns:
        Dict berisi regime market dan data makro ekonomi
    """
    from core.cache import cached_regime, cached_macro
    try:
        regime = cached_regime()
        macro = cached_macro()
        return {"regime": regime, "macro": macro}
    except Exception as e:
        return {"error": str(e)}


def scan_stocks_by_sector(sector: str = "semua") -> dict:
    """Scan saham IDX berdasarkan sektor untuk mencari peluang BUY/STRONG BUY.

    Args:
        sector: Nama sektor. Pilihan: Perbankan, Energi, Teknologi, Konsumer,
                Properti, Infrastruktur, Industri, Kesehatan, Keuangan, atau "semua"

    Returns:
        Dict berisi list saham dengan sinyal BUY beserta score dan RSI-nya
    """
    from core.config import WATCHLIST
    from core.cache import cached_signal

    results = []
    if sector.lower() in ("semua", "all"):
        codes = [c for s_codes in WATCHLIST.values() for c in s_codes]
    else:
        codes = []
        for s, s_codes in WATCHLIST.items():
            if sector.lower() in s.lower():
                codes = s_codes
                break

    codes = codes[:15]
    for code in codes:
        try:
            r = cached_signal(code)
            if r and r.get("signal") in ("BUY", "STRONG BUY"):
                results.append({
                    "code": code,
                    "signal": r.get("signal"),
                    "score": r.get("score"),
                    "price": r.get("price"),
                    "rsi": round(r.get("rsi", 0), 1),
                })
        except Exception:
            continue

    return {"sector": sector, "buy_signals": results, "total": len(results)}


def get_fundamental_analysis(code: str) -> dict:
    """Ambil analisis fundamental perusahaan IDX: P/E, P/B, ROE, D/E, Graham Number, skor.

    Args:
        code: Kode saham IDX tanpa .JK, contoh: BBCA, TLKM, UNVR

    Returns:
        Dict berisi metrik fundamental dan skor 0-100
    """
    from core.cache import cached_fundamental
    try:
        result = cached_fundamental(code.upper().strip())
        if result is None:
            return {"error": f"Data fundamental tidak tersedia untuk {code}"}
        return {
            "code": code,
            "score": result.get("score"),
            "label": result.get("label"),
            "pe": result.get("pe"),
            "pb": result.get("pb"),
            "roe": result.get("roe"),
            "net_margin": result.get("net_margin"),
            "de_ratio": result.get("de_ratio"),
            "current_ratio": result.get("current_ratio"),
            "graham_number": result.get("graham_number"),
            "margin_of_safety": result.get("margin_of_safety"),
            "eps_growth": result.get("eps_growth"),
        }
    except Exception as e:
        return {"error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
# DEEP ANALYSIS — orchestrated workflow yang chain technical + news + fundamental
# ═══════════════════════════════════════════════════════════════════════════════

def deep_analysis_tool(code: str) -> dict:
    """Comprehensive deep analysis untuk saham IDX — combine technical (3-agent
    framework), news sentiment, fundamental, dan risk assessment jadi single
    synthesized report.

    Args:
        code: Kode saham IDX tanpa .JK (e.g. BBCA, TLKM)

    Returns:
        Dict dengan 'deep_report' berisi HTML-formatted comprehensive analysis.
    """
    from ai.orchestrator import deep_analysis
    try:
        report = deep_analysis(code.upper().strip())
        return {"deep_report": report}
    except Exception as e:
        return {"error": str(e)[:200]}


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL DEFINITIONS (OpenAI-compatible format)
# ═══════════════════════════════════════════════════════════════════════════════

TOOLS = [
    get_stock_signal,
    get_stock_price,
    get_market_condition,
    scan_stocks_by_sector,
    get_fundamental_analysis,
    deep_analysis_tool,
]

_TOOL_MAP = {fn.__name__: fn for fn in TOOLS}

_OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_stock_signal",
            "description": (
                "Quick signal teknikal 1 saham IDX — RSI, MACD, trend, entry/SL/TP, score. "
                "Pakai ini saat user nanya: 'sinyal BBCA?', 'gimana setup TLKM?', "
                "'BBCA aman ga?', 'analisa singkat GOTO'. "
                "JANGAN pakai kalau user cuma minta harga (pakai get_stock_price) "
                "atau analisa multi-aspek deep/komprehensif (pakai deep_analysis_tool)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Kode saham IDX tanpa .JK, contoh: BBCA"}
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_stock_price",
            "description": (
                "Harga terkini + change + volume saham IDX. "
                "Pakai ini saat user nanya: 'harga BBCA berapa?', 'BBCA naik brp %?', "
                "'price TLKM'. "
                "JANGAN pakai untuk analisa setup/sinyal (pakai get_stock_signal)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Kode saham IDX, contoh: BBCA"}
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_market_condition",
            "description": (
                "Kondisi market IDX: regime (bull/bear/sideways), IHSG, USD/IDR, gold, oil. "
                "Pakai ini saat user nanya: 'gimana market hari ini?', 'IHSG kemana?', "
                "'kondisi makro?', 'market lagi bullish?'. "
                "Untuk berita spesifik, redirect user ke mode /research (tool ini tidak ada news)."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "scan_stocks_by_sector",
            "description": (
                "Screen 1 sektor IDX untuk cari saham yang lagi sinyal BUY/STRONG BUY. "
                "Pakai ini saat user nanya: 'saham bagus sektor banking?', 'scan energi BUY', "
                "'apa aja yang cuan di Konsumer?', 'screening semua sektor'. "
                "JANGAN pakai untuk analisa 1 saham spesifik (pakai get_stock_signal)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sector": {
                        "type": "string",
                        "description": "Nama sektor: Perbankan, Energi, Teknologi, Konsumer, Properti, Infrastruktur, Industri, Kesehatan, Keuangan, atau 'semua'",
                    }
                },
                "required": ["sector"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_fundamental_analysis",
            "description": (
                "Data fundamental 1 saham: P/E, P/B, ROE, D/E, net margin, Graham Number, "
                "margin of safety, score 0-100. "
                "Pakai ini saat user nanya: 'fundamental BBCA gimana?', 'BBCA layak invest?', "
                "'PER TLKM berapa?', 'UNVR valuasi mahal?', 'value play'. "
                "JANGAN pakai untuk teknikal/setup (pakai get_stock_signal)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Kode saham IDX, contoh: BBCA"}
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "deep_analysis_tool",
            "description": (
                "DEEP ANALYSIS comprehensive — synthesize technical signal + 3-agent "
                "framework verdict (technical/market/risk) + news sentiment + "
                "fundamental data jadi single HTML report. "
                "Pakai ini saat user nanya: 'analisa mendalam', 'deep dive', "
                "'research lengkap', 'comprehensive analysis', 'analisa BBCA lengkap', "
                "atau request gabungan multi-aspect tentang satu saham. "
                "JANGAN pakai untuk pertanyaan simple harga (pakai get_stock_price) "
                "atau signal cepat (pakai get_stock_signal)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Kode saham IDX tanpa .JK"}
                },
                "required": ["code"],
            },
        },
    },
]


# ═══════════════════════════════════════════════════════════════════════════════
# OPENROUTER CLIENT (fallback path — freemodel handled via ai.llm_client)
# ═══════════════════════════════════════════════════════════════════════════════

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    """Lazy-init OpenRouter client."""
    global _client
    if _client is None:
        _client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=OPENROUTER_API_KEY,
        )
    return _client


def _chat_freemodel_responses(uid: int, message: str) -> str | None:
    """Chat via freemodel.dev via ai.llm_client. History persisted via history_store."""
    input_list = history_store.get(_AGENT_NS, uid)
    input_list.append({"role": "user", "content": message})

    reply = chat_freemodel(
        system_prompt=SYSTEM_PROMPT,
        input_list=input_list,
        tools=_OPENAI_TOOLS,
        tool_executor=_execute_tool,
    )

    if reply is None:
        return None  # → caller fallback (OpenRouter / Ollama)

    history_store.record_turn(_AGENT_NS, uid, message, reply)
    return reply


# Model fallback — semua via OpenRouter (gratis, urutan: terbaik → cadangan)
MODEL_FALLBACK = [
    "nvidia/nemotron-3-super-120b-a12b:free",   # 120B params — tool calling kuat
    "meta-llama/llama-3.3-70b-instruct:free",   # Llama 70B — sangat stabil
    "google/gemma-3-27b-it:free",               # Gemma 27B dari Google — cadangan
]


def _execute_tool(name: str, args: dict):
    """Dispatch tool call. Always returns a dict (errors wrapped) — never raises.

    Wrapping is important: callers (e.g. _chat_openrouter) feed the result back
    into the conversation buffer. An unhandled TypeError from a malformed-args
    tool call would crash the entire chat handler.
    """
    fn = _TOOL_MAP.get(name)
    if fn is None:
        return {"error": f"Tool '{name}' tidak ditemukan"}
    try:
        return fn(**args)
    except TypeError as e:
        # Model passed wrong/missing args — return error for next round
        return {"error": f"Argumen tool salah ({name}): {str(e)[:200]}"}
    except Exception as e:
        logger.error(f"[AI] tool {name} exec error: {e}", exc_info=True)
        return {"error": f"Tool {name} gagal: {str(e)[:200]}"}


def _chat_openrouter(uid: int, message: str) -> str:
    """Chat via OpenRouter dengan tool calling (multi-round)."""
    client = _get_client()

    # Bangun message list: system + history + pesan baru
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += history_store.get(_AGENT_NS, uid)
    messages.append({"role": "user", "content": message})

    last_error = None
    for model in MODEL_FALLBACK:
        try:
            working_messages = list(messages)  # copy untuk iterasi tool calls
            max_rounds = 5

            for _ in range(max_rounds):
                response = client.chat.completions.create(
                    model=model,
                    messages=working_messages,
                    tools=_OPENAI_TOOLS,
                    tool_choice="auto",
                    max_tokens=1500,
                )

                choice = response.choices[0]
                finish_reason = choice.finish_reason
                msg = choice.message

                # Tidak ada tool call — respons final
                if finish_reason == "stop" or not msg.tool_calls:
                    reply = msg.content or "Maaf, tidak ada respons dari AI."
                    history_store.record_turn(_AGENT_NS, uid, message, reply)

                    if model != MODEL_FALLBACK[0]:
                        logger.info(f"[AI] Using fallback model: {model}")
                    return reply

                # Ada tool calls — eksekusi dan lanjutkan
                working_messages.append(msg.model_dump(exclude_unset=True))
                for tc in msg.tool_calls:
                    fn_name = tc.function.name
                    try:
                        fn_args = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        fn_args = {}
                    result = _execute_tool(fn_name, fn_args)
                    working_messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    })

            # Max rounds tercapai — ambil konten terakhir
            last_msg = working_messages[-1]
            return last_msg.get("content", "Tidak ada respons.") if isinstance(last_msg, dict) else "Tidak ada respons."

        except Exception as e:
            err_str = str(e)
            if any(x in err_str for x in ("429", "rate", "503", "unavailable", "overloaded")):
                logger.warning(f"[AI] Model {model} unavailable ({err_str[:80]}), trying next...")
                last_error = e
                continue
            logger.error(f"[AI] OpenRouter error ({model}): {e}", exc_info=True)
            return f"❌ Error AI: {err_str[:300]}"

    logger.warning(f"[AI] Semua OpenRouter model gagal: {last_error}")
    return None  # Signal ke caller untuk coba Ollama


# ═══════════════════════════════════════════════════════════════════════════════
# OLLAMA LOCAL FALLBACK
# ═══════════════════════════════════════════════════════════════════════════════

OLLAMA_MODEL = "qwen2.5:3b"
OLLAMA_HOST  = "http://localhost:11434"


def _is_ollama_running() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen(f"{OLLAMA_HOST}/api/tags", timeout=2)
        return True
    except Exception:
        return False


def _chat_ollama(uid: int, message: str) -> str:
    """Chat via Ollama Qwen 2.5 3B lokal dengan tool calling. History via history_store."""
    import ollama as ol

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += history_store.get(_AGENT_NS, uid)
    messages.append({"role": "user", "content": message})

    max_rounds = 4
    reply = "Tidak ada respons."
    for _ in range(max_rounds):
        response = ol.chat(
            model=OLLAMA_MODEL,
            messages=messages,
            tools=_OPENAI_TOOLS,
        )

        msg = response.message
        if not msg.tool_calls:
            reply = msg.content or "Tidak ada respons."
            break

        messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": msg.tool_calls})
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
    """Kirim pesan ke Orion Alpha AI, dapatkan respons teks.

    AI akan otomatis memanggil tools dari core/ jika diperlukan.
    History percakapan disimpan per user_id via ai.history_store (SQLite-backed,
    survive Railway redeploy). Reset via /reset command.

    Provider chain (urut prioritas):
      1. freemodel.dev (Responses API) — kalau FREEMODEL_API_KEY set
      2. OpenRouter (Chat Completions) — kalau freemodel gagal/unconfigured
      3. Ollama lokal — kalau service eksternal semua mati

    Args:
        uid: Telegram user_id (dipakai sebagai key history)
        message: Pesan dari user

    Returns:
        Teks respons AI
    """
    if not (is_freemodel_configured() or OPENROUTER_API_KEY):
        return ("❌ Tidak ada AI provider configured.\n"
                "Set salah satu di .env: FREEMODEL_API_KEY atau OPENROUTER_API_KEY")

    if message.strip() == "/reset":
        clear_history(uid)
        return "Chat direset. ✅"

    # 1. Coba freemodel.dev (Responses API) kalau configured
    if is_freemodel_configured():
        result = _chat_freemodel_responses(uid, message)
        if result is not None:
            return result
        logger.warning("[AI] freemodel gagal, fallback ke OpenRouter...")

    # 2. Coba OpenRouter (Chat Completions, free models)
    if OPENROUTER_API_KEY:
        result = _chat_openrouter(uid, message)
        if result is not None:
            return result
        logger.warning("[AI] OpenRouter gagal, mencoba Ollama lokal...")

    # 3. Last resort: Ollama lokal
    if _is_ollama_running():
        try:
            ollama_result = _chat_ollama(uid, message)
            return f"[lokal] {ollama_result}"
        except Exception as e:
            logger.error(f"[AI] Ollama fallback juga gagal: {e}")
    else:
        logger.warning("[AI] Ollama tidak berjalan — semua AI backend tidak tersedia")

    return "⏳ Semua AI backend tidak tersedia saat ini. Coba lagi dalam beberapa menit."


def clear_history(uid: int):
    """Reset conversation history untuk user."""
    history_store.clear(_AGENT_NS, uid)
