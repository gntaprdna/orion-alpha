"""ai.agent — Orion AI Agent menggunakan Gemini 2.0 Flash.

Menyediakan chat() function yang bisa dipanggil dari Telegram handler.
AI bisa memanggil tools dari core/ untuk menjawab pertanyaan tentang saham IDX.
"""
import os
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
if not GEMINI_API_KEY:
    logger.warning("[AI] GEMINI_API_KEY tidak dikonfigurasi — fitur AI akan disabled")

SYSTEM_PROMPT = """Kamu adalah Orion AI — asisten analisis saham IDX pribadi yang tajam, profesional, dan asik diajak ngobrol.

PERSONA:
- Profesional tapi tidak kaku — seperti analis senior yang juga teman trading
- Bahasa Indonesia yang lugas, padat, dan enak dibaca
- Tidak lebay, tidak terlalu formal, tidak pakai basa-basi berlebihan
- Langsung ke intinya, tapi tetap hangat

FORMAT OUTPUT (WAJIB — ini untuk Telegram):
- Gunakan HTML formatting: <b>bold</b>, <i>italic</i>, <code>kode</code>
- Jangan pakai ** atau __ (markdown style) — tidak akan dirender
- Gunakan emoji secukupnya, jangan berlebihan
- Pisahkan section dengan baris kosong, bukan garis (---)
- Maksimal 3-4 section per respons, jangan terlalu panjang

ATURAN ANALISIS (KRITIS):
- Support = level harga DI BAWAH harga sekarang. Jangan tampilkan level yang lebih tinggi dari harga current
- Resistance = level harga DI ATAS harga sekarang. Jangan tampilkan level yang lebih rendah dari harga current
- Selalu cross-check: kalau support > harga sekarang, itu bukan support — skip saja
- Entry harus masuk akal relatif terhadap harga sekarang

KALAU BUAT KONTEN CHANNEL:
- Tone: tegas, informatif, menarik — bukan hype atau lebay
- Struktur: signal → level penting → setup → hashtag
- Jangan pakai terlalu banyak emoji di konten channel
- Sertakan disclaimer singkat di bawah

SELALU:
- Ingatkan DYOR di akhir kalau ada setup/rekomendasi
- Sebutkan harga delay ~15 menit kalau relevan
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
    import time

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
            time.sleep(0.05)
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
# CLIENT & HISTORY
# ═══════════════════════════════════════════════════════════════════════════════

TOOLS = [
    get_stock_signal,
    get_stock_price,
    get_market_condition,
    scan_stocks_by_sector,
    get_fundamental_analysis,
]

_client: genai.Client | None = None

def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


# In-memory conversation history: {uid: list of Content}
_histories: dict[int, list] = {}

_CHAT_CONFIG = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=TOOLS,
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=False),
)


# ═══════════════════════════════════════════════════════════════════════════════
# OLLAMA LOCAL FALLBACK
# ═══════════════════════════════════════════════════════════════════════════════

OLLAMA_MODEL  = "qwen2.5:3b"
OLLAMA_HOST   = "http://localhost:11434"

# Tool definitions dalam format Ollama/OpenAI
_OLLAMA_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_stock_signal",
            "description": "Ambil analisis sinyal teknikal saham IDX (RSI, MACD, trend, entry/SL/TP)",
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
            "description": "Ambil harga terkini saham IDX",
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
            "description": "Ambil kondisi market IDX: regime bull/bear/sideways, IHSG, makro",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "scan_stocks_by_sector",
            "description": "Scan saham IDX per sektor, cari yang sinyal BUY/STRONG BUY",
            "parameters": {
                "type": "object",
                "properties": {
                    "sector": {
                        "type": "string",
                        "description": "Nama sektor: Perbankan, Energi, Teknologi, Konsumer, Properti, atau 'semua'",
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
            "description": "Ambil data fundamental perusahaan IDX: P/E, ROE, D/E, Graham Number",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Kode saham IDX, contoh: BBCA"}
                },
                "required": ["code"],
            },
        },
    },
]


def _execute_tool(name: str, args: dict):
    tool_map = {fn.__name__: fn for fn in TOOLS}
    fn = tool_map.get(name)
    return fn(**args) if fn else {"error": f"Tool '{name}' tidak ditemukan"}


def _is_ollama_running() -> bool:
    """Cek apakah Ollama server sedang berjalan."""
    try:
        import urllib.request
        urllib.request.urlopen(f"{OLLAMA_HOST}/api/tags", timeout=2)
        return True
    except Exception:
        return False


def _chat_ollama(message: str) -> str:
    """Chat via Ollama Qwen 2.5 3B lokal dengan tool calling."""
    import ollama as ol

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user",   "content": message},
    ]

    max_rounds = 4
    for _ in range(max_rounds):
        response = ol.chat(
            model=OLLAMA_MODEL,
            messages=messages,
            tools=_OLLAMA_TOOLS,
        )

        msg = response.message
        if not msg.tool_calls:
            return msg.content or "Tidak ada respons."

        # Eksekusi semua tool calls
        messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": msg.tool_calls})
        for tc in msg.tool_calls:
            fn_name = tc.function.name
            fn_args = tc.function.arguments or {}
            result  = _execute_tool(fn_name, fn_args)
            messages.append({"role": "tool", "content": str(result)})

    return messages[-1].get("content", "Tidak ada respons.") if isinstance(messages[-1], dict) else "Tidak ada respons."


# ═══════════════════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════════════════

MODEL_FALLBACK = [
    "gemini-2.5-flash",
    "gemini-2.0-flash-lite",
    "gemini-2.0-flash",
]


def chat(uid: int, message: str) -> str:
    """Kirim pesan ke Orion AI, dapatkan respons teks.

    AI akan otomatis memanggil tools dari core/ jika diperlukan.
    History percakapan disimpan per user_id (in-memory, reset saat bot restart).

    Args:
        uid: Telegram user_id (dipakai sebagai key history)
        message: Pesan dari user

    Returns:
        Teks respons AI
    """
    if not GEMINI_API_KEY:
        return "❌ GEMINI_API_KEY belum dikonfigurasi di .env"

    if message.strip() == "/reset":
        clear_history(uid)
        return "Chat direset."

    client = _get_client()
    history = _histories.get(uid, [])
    last_error = None

    for model in MODEL_FALLBACK:
        try:
            chat_session = client.chats.create(
                model=model,
                config=_CHAT_CONFIG,
                history=history,
            )
            response = chat_session.send_message(message)
            _histories[uid] = list(chat_session.get_history())[-20:]
            if model != MODEL_FALLBACK[0]:
                logger.info(f"AI using fallback model: {model}")
            return response.text or "Maaf, tidak ada respons dari AI."

        except Exception as e:
            err_str = str(e)
            if any(x in err_str for x in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                logger.warning(f"Model {model} unavailable ({err_str[:60]}), trying next...")
                last_error = e
                continue
            logger.error(f"AI chat error ({model}): {e}", exc_info=True)
            return f"❌ Error AI: {err_str[:300]}"

    # Semua Gemini gagal — coba Ollama lokal
    logger.warning("All Gemini models failed, trying local Ollama...")
    if _is_ollama_running():
        try:
            result = _chat_ollama(message)
            return f"[lokal] {result}"
        except Exception as e:
            logger.error(f"[AI] Ollama fallback juga gagal: {e}")
    else:
        logger.warning("[AI] Ollama tidak berjalan — semua AI backend tidak tersedia")

    return "⏳ Semua AI backend tidak tersedia saat ini. Coba lagi dalam beberapa menit."


def clear_history(uid: int):
    """Reset conversation history untuk user."""
    _histories.pop(uid, None)
