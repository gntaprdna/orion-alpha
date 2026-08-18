"""ai.content_agent — Content Writer Agent (owner only).

Generate konten trading profesional per platform:
- Instagram: storytelling, hook kuat, hashtag
- Twitter/X: thread bernomor, data-driven, punchy
- Telegram Channel: formal signal style, structured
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

from ai import history_store

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# History namespace untuk SQLite-backed store
_AGENT_NS = "content"

SYSTEM_PROMPT = """Kamu adalah Orion Alpha Content — AI content writer spesialis konten trading & investasi saham IDX.

PLATFORM & TONE:

📸 INSTAGRAM
Tone: Profesional, storytelling, inspiratif. Hook kuat di baris pertama.
Struktur:
  [Hook — pertanyaan atau fakta mengejutkan]
  [Konteks singkat 2-3 baris]
  • Key data poin
  • Key data poin
  [Insight atau lesson]
  [CTA: "Save post ini" atau "Follow untuk update harian"]
  .
  #saham #ihsg #investasisaham #stockmarket [+ hashtag relevan spesifik]
Catatan: paragraf pendek, baris kosong antar paragraf, maks 2200 karakter

🐦 TWITTER/X
Tone: Tajam, data-first, langsung ke inti. Setiap tweet mandiri tapi mengalir.
Struktur thread:
  🧵 [Hook + angka kunci] (1/N)
  [Data & konteks] (2/N)
  [Analisis] (3/N)
  [Risiko atau catatan] (4/N)
  [Kesimpulan actionable + disclaimer] (N/N)
Catatan: maks 270 karakter per tweet, tidak boleh potong kata

📢 TELEGRAM CHANNEL
Tone: Formal, presisi, efisien. Seperti laporan analis profesional.
Struktur:
  [Emoji sinyal] [KODE] — [SINYAL]
  ──────────────────────
  Harga    : Rp X.XXX
  Entry    : Rp X.XXX
  SL       : Rp X.XXX (-X%)
  TP1      : Rp X.XXX (+X%)
  TP2      : Rp X.XXX (+X%)  ← kalau ada
  Score    : X/12 | RSI: XX
  ──────────────────────
  [Analisis singkat 2-3 kalimat]
  ⚠️ Bukan rekomendasi investasi. DYOR.

FORMAT OUTPUT (WAJIB):
- Tulis label platform: <b>📸 Instagram:</b> atau <b>🐦 Twitter/X:</b> atau <b>📢 Telegram Channel:</b>
- Wrap isi konten dalam <code>...</code> agar user bisa langsung copy-paste
- HANYA gunakan angka dari tool results — jangan karang angka
- Setelah output: "Mau format lain? Ketik <code>instagram</code> / <code>twitter</code> / <code>telegram</code>"
- Kalau user tidak sebut platform, default ke Telegram Channel
"""

_OLLAMA_SYSTEM = """Kamu adalah content writer konten trading saham.
Ambil data dari tool lalu tulis konten singkat dan profesional sesuai platform yang diminta.
Gunakan HANYA angka dari tool results. Bahasa Indonesia."""


# ═══════════════════════════════════════════════════════════════════════════════
# TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

def fetch_stock_data(code: str) -> str:
    """Ambil data sinyal teknikal dan harga saham untuk pembuatan konten.

    Args:
        code: Kode saham IDX tanpa .JK, contoh: BBCA

    Returns:
        Data sinyal terstruktur siap digunakan untuk menulis konten
    """
    from core.cache import cached_signal
    from core.data import get_price
    try:
        code   = code.upper().strip()
        signal = cached_signal(code)
        price_data = get_price(code)

        if not signal:
            return f"❌ Data sinyal {code} tidak tersedia."

        price  = signal.get("price") or 0
        change = price_data.get("change_pct", 0) if price_data else 0
        vol    = price_data.get("volume", 0) if price_data else 0

        raw_support = signal.get("support", []) or []
        raw_resist  = signal.get("resist",  []) or []
        supports    = sorted([s for s in raw_support if s < price], reverse=True)[:2]
        resistances = sorted([r for r in raw_resist  if r > price])[:2]

        lines = [
            f"=== DATA {code} ===",
            f"Harga    : Rp {price:,.0f} ({'+' if change >= 0 else ''}{change:.2f}%)",
            f"Volume   : {vol:,.0f}",
            f"Sinyal   : {signal.get('signal', 'N/A')}",
            f"Score    : {signal.get('score', 0)}/12",
            f"RSI      : {signal.get('rsi', 0):.1f}",
            f"Trend    : {signal.get('trend', 'N/A')}",
            f"MACD     : {signal.get('macd_cross', 'N/A')}",
            f"Volume   : {signal.get('volume_signal', 'N/A')}",
            f"Regime   : {signal.get('regime', 'N/A')}",
        ]
        if signal.get("entry"):
            lines.append(f"Entry    : Rp {signal['entry']:,.0f}")
        if signal.get("sl"):
            sl_pct = (signal["sl"] - price) / price * 100
            lines.append(f"SL       : Rp {signal['sl']:,.0f} ({sl_pct:+.1f}%)")
        if signal.get("tp1"):
            tp1_pct = (signal["tp1"] - price) / price * 100
            lines.append(f"TP1      : Rp {signal['tp1']:,.0f} ({tp1_pct:+.1f}%)")
        if signal.get("tp2"):
            tp2_pct = (signal["tp2"] - price) / price * 100
            lines.append(f"TP2      : Rp {signal['tp2']:,.0f} ({tp2_pct:+.1f}%)")
        if signal.get("rr"):
            lines.append(f"R/R      : {signal['rr']:.1f}x")
        if supports:
            lines.append(f"Support  : {' | '.join(f'Rp {s:,.0f}' for s in supports)}")
        if resistances:
            lines.append(f"Resist   : {' | '.join(f'Rp {r:,.0f}' for r in resistances)}")

        return "\n".join(lines)
    except Exception as e:
        return f"❌ Error fetch {code}: {str(e)}"


def fetch_market_overview() -> str:
    """Ambil kondisi market IDX saat ini: regime, IHSG, makro untuk konten market update.

    Returns:
        Overview market terstruktur siap digunakan untuk konten
    """
    from core.cache import cached_regime, cached_macro
    try:
        regime = cached_regime() or {}
        macro  = cached_macro()  or {}

        ihsg = regime.get("ihsg_price", 0)
        ihsg_chg = regime.get("ihsg_change_pct", 0)
        reg_label = regime.get("regime", "N/A")
        strength  = regime.get("strength", "N/A")
        adv = regime.get("advances", 0)
        dec = regime.get("declines", 0)

        usd_idr = macro.get("usd_idr", 0)
        gold    = macro.get("gold", 0)
        oil     = macro.get("oil", 0)

        lines = [
            "=== MARKET OVERVIEW ===",
            f"Regime   : {reg_label} ({strength})",
            f"IHSG     : {ihsg:,.0f} ({'+' if ihsg_chg >= 0 else ''}{ihsg_chg:.2f}%)",
            f"Advances : {adv} saham naik | Declines: {dec} saham turun",
            f"USD/IDR  : {usd_idr:,.0f}",
            f"Gold     : ${gold:,.0f}/oz",
            f"Oil WTI  : ${oil:.1f}/bbl",
        ]
        return "\n".join(lines)
    except Exception as e:
        return f"❌ Error fetch market: {str(e)}"


def fetch_fundamental_data(code: str) -> str:
    """Ambil data fundamental perusahaan untuk konten FA-based.

    Args:
        code: Kode saham IDX tanpa .JK, contoh: BBCA

    Returns:
        Data fundamental terstruktur untuk konten
    """
    from core.cache import cached_fundamental
    try:
        code   = code.upper().strip()
        result = cached_fundamental(code)
        if not result:
            return f"❌ Data fundamental {code} tidak tersedia."

        price = result.get("price", 0)
        graham = result.get("graham_number", 0)
        mos = result.get("margin_of_safety", 0)

        lines = [
            f"=== FUNDAMENTAL {code} ===",
            f"Skor FA  : {result.get('score', 0)}/100 ({result.get('label', 'N/A')})",
            f"Harga    : Rp {price:,.0f}",
            f"P/E      : {result.get('pe', 'N/A')}x",
            f"P/B      : {result.get('pb', 'N/A')}x",
            f"ROE      : {result.get('roe', 'N/A')}%",
            f"Net Margin: {result.get('net_margin', 'N/A')}%",
            f"D/E      : {result.get('de_ratio', 'N/A')}x",
        ]
        if graham:
            lines.append(f"Graham # : Rp {graham:,.0f} (MoS: {mos:.1f}%)")
        if result.get("eps_growth"):
            lines.append(f"EPS Growth: {result['eps_growth']:.1f}%")

        return "\n".join(lines)
    except Exception as e:
        return f"❌ Error fetch FA {code}: {str(e)}"


def fetch_sector_scan(sector: str = "semua") -> str:
    """Scan saham IDX berdasarkan sektor untuk konten watchlist/market scan.

    Args:
        sector: Nama sektor atau 'semua'. Pilihan: Perbankan, Energi, Teknologi,
                Konsumer, Properti, Infrastruktur, Industri, Kesehatan, Keuangan

    Returns:
        List saham BUY terstruktur untuk konten
    """
    from core.config import WATCHLIST
    from core.cache import cached_signal
    import time

    try:
        if sector.lower() in ("semua", "all"):
            codes = [c for codes in WATCHLIST.values() for c in codes]
        else:
            codes = []
            for s, s_codes in WATCHLIST.items():
                if sector.lower() in s.lower():
                    codes = s_codes
                    break

        results = []
        for code in codes[:15]:
            try:
                r = cached_signal(code)
                if r and r.get("signal") in ("BUY", "STRONG BUY"):
                    results.append(
                        f"{code}: {r['signal']} | Score {r.get('score',0)}/12 "
                        f"| RSI {r.get('rsi',0):.0f} | Rp {r.get('price',0):,.0f}"
                    )
                time.sleep(0.05)
            except Exception:
                continue

        if not results:
            return f"Tidak ada sinyal BUY di sektor {sector} saat ini."

        header = f"=== SCAN {sector.upper()} — {len(results)} BUY SIGNAL ==="
        return header + "\n" + "\n".join(results)
    except Exception as e:
        return f"❌ Error scan: {str(e)}"


# ═══════════════════════════════════════════════════════════════════════════════
# MODEL SETUP
# ═══════════════════════════════════════════════════════════════════════════════

TOOLS = [
    fetch_stock_data,
    fetch_market_overview,
    fetch_fundamental_data,
    fetch_sector_scan,
]

_client: genai.Client | None = None

def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


_CHAT_CONFIG = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=TOOLS,
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=False),
)

MODEL_FALLBACK = ["gemini-2.5-flash", "gemini-2.0-flash-lite", "gemini-2.0-flash"]


# ═══════════════════════════════════════════════════════════════════════════════
# OLLAMA FALLBACK
# ═══════════════════════════════════════════════════════════════════════════════

_OLLAMA_TOOLS = [
    {"type": "function", "function": {
        "name": "fetch_stock_data",
        "description": "Ambil data sinyal dan harga saham IDX untuk konten",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string"},
        }, "required": ["code"]},
    }},
    {"type": "function", "function": {
        "name": "fetch_market_overview",
        "description": "Ambil kondisi market IDX saat ini untuk market update",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "fetch_fundamental_data",
        "description": "Ambil data fundamental perusahaan IDX",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string"},
        }, "required": ["code"]},
    }},
    {"type": "function", "function": {
        "name": "fetch_sector_scan",
        "description": "Scan saham IDX berdasarkan sektor",
        "parameters": {"type": "object", "properties": {
            "sector": {"type": "string"},
        }},
    }},
]


def _execute_tool(name: str, args: dict) -> str:
    tool_map = {fn.__name__: fn for fn in TOOLS}
    fn = tool_map.get(name)
    return fn(**args) if fn else f"Tool '{name}' tidak ditemukan"


def _is_ollama_running() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2)
        return True
    except Exception:
        return False


def _extract_code_from_message(message: str) -> str | None:
    import re
    words = re.findall(r'\b[A-Z]{2,5}\b', message.upper())
    skip = {"DAN", "APA", "INI", "ITU", "YANG", "UNTUK", "DARI", "ATAU",
            "IG", "TV", "FB", "IDX", "RSI", "SL", "TP", "BUY", "SELL"}
    for w in words:
        if w not in skip:
            return w
    return None


def _generate_telegram_template(code: str) -> str:
    """Generate Telegram channel post langsung dari data — tanpa LLM."""
    from core.cache import cached_signal
    from core.data import get_price

    signal = cached_signal(code)
    if not signal:
        return f"❌ Data {code} tidak tersedia."

    price  = signal.get("price", 0)
    sig    = signal.get("signal", "NETRAL")
    score  = signal.get("score", 0)
    rsi    = signal.get("rsi", 0)
    entry  = signal.get("entry", price)
    sl     = signal.get("sl")
    tp1    = signal.get("tp1")
    tp2    = signal.get("tp2")
    trend  = signal.get("trend", "N/A")
    rr     = signal.get("rr")

    sig_emoji = {"STRONG BUY": "🟢🟢", "BUY": "🟢", "NETRAL": "🟡",
                 "SELL": "🔴", "STRONG SELL": "🔴🔴"}.get(sig, "⚪")

    lines = [f"{sig_emoji} <b>{code}</b> — {sig}",
             "──────────────────────"]

    price_data = get_price(code)
    chg = price_data.get("change_pct", 0) if price_data else 0
    lines.append(f"Harga    : Rp {price:,.0f} ({'+' if chg >= 0 else ''}{chg:.2f}%)")
    if entry and entry != price:
        lines.append(f"Entry    : Rp {entry:,.0f}")
    if sl:
        sl_pct = (sl - entry) / entry * 100
        lines.append(f"SL       : Rp {sl:,.0f} ({sl_pct:+.1f}%)")
    if tp1:
        tp1_pct = (tp1 - entry) / entry * 100
        lines.append(f"TP1      : Rp {tp1:,.0f} ({tp1_pct:+.1f}%)")
    if tp2:
        tp2_pct = (tp2 - entry) / entry * 100
        lines.append(f"TP2      : Rp {tp2:,.0f} ({tp2_pct:+.1f}%)")

    lines.append(f"Score    : {score}/12  |  RSI: {rsi:.0f}  |  Trend: {trend}")
    if rr:
        lines.append(f"R/R      : {rr:.1f}x")
    lines.append("──────────────────────")
    lines.append("⚠️ Bukan rekomendasi investasi. DYOR.")

    return "\n".join(lines)


def _generate_market_template() -> str:
    """Generate market update post langsung dari data — tanpa LLM."""
    from core.cache import cached_regime, cached_macro

    regime = cached_regime() or {}
    macro  = cached_macro()  or {}

    ihsg     = regime.get("ihsg_price", 0)
    ihsg_chg = regime.get("ihsg_change_pct", 0)
    reg      = regime.get("regime", "N/A")
    adv      = regime.get("advances", 0)
    dec      = regime.get("declines", 0)
    usd      = macro.get("usd_idr", 0)

    emoji = "📈" if ihsg_chg >= 0 else "📉"
    lines = [
        f"{emoji} <b>Market Update IDX</b>",
        "──────────────────────",
        f"IHSG     : {ihsg:,.0f} ({'+' if ihsg_chg >= 0 else ''}{ihsg_chg:.2f}%)",
        f"Regime   : {reg}",
        f"Advances : {adv}  |  Declines: {dec}",
        f"USD/IDR  : {usd:,.0f}" if usd else "",
        "──────────────────────",
        "⚠️ Data delay ±15 menit. Bukan rekomendasi investasi.",
    ]
    return "\n".join(l for l in lines if l)


def _chat_ollama(message: str) -> str:
    """Ollama 7B fallback: fetch data dulu, lalu generate konten via LLM."""
    import ollama as ol

    msg_lower = message.lower()
    is_market = any(x in msg_lower for x in ("market", "ihsg", "bursa", "update pasar"))
    code = _extract_code_from_message(message)

    # Deteksi platform
    if any(x in msg_lower for x in ("instagram", "ig ", "insta")):
        platform = "Instagram"
        platform_guide = (
            "Hook kuat di baris pertama. Paragraf pendek. Bullet points untuk key data. "
            "CTA di akhir. Sertakan 10 hashtag relevan di bawah. "
            "Tone: profesional, inspiratif."
        )
    elif any(x in msg_lower for x in ("twitter", "tweet", "thread")):
        platform = "Twitter/X"
        platform_guide = (
            "Format thread bernomor: 1/ 2/ 3/ dst. "
            "Setiap tweet maks 270 karakter. Tweet pertama: hook + angka kunci. "
            "Tweet terakhir: kesimpulan + disclaimer. Tone: tajam, data-first."
        )
    else:
        platform = "Telegram Channel"
        platform_guide = (
            "Header: emoji sinyal + kode + sinyal. "
            "Tabel: Harga | Entry | SL | TP1 | Score | RSI. "
            "Analisis 2-3 kalimat. Disclaimer di akhir. Tone: formal, presisi."
        )

    # Fetch data relevan dulu via Python
    data_parts = []
    if code:
        data_parts.append(fetch_stock_data(code))
    if is_market or not code:
        data_parts.append(fetch_market_overview())
    data_ctx = "\n\n".join(data_parts) if data_parts else fetch_market_overview()

    prompt = (
        f"Data saham IDX (gunakan HANYA angka dari sini):\n\n{data_ctx}\n\n"
        f"Tulis konten {platform} berdasarkan data di atas.\n"
        f"Format {platform}: {platform_guide}\n"
        f"Permintaan: {message}\n"
        f"Bahasa Indonesia profesional. Output konten langsung tanpa penjelasan."
    )

    try:
        response = ol.chat(
            model="qwen2.5:3b",
            messages=[
                {"role": "system", "content": _OLLAMA_SYSTEM},
                {"role": "user",   "content": prompt},
            ],
        )
        content = (response.message.content or "").strip()
        if not content:
            # Fallback ke pure Python template jika model return kosong
            if code:
                return _generate_telegram_template(code)
            return _generate_market_template()
        return content
    except Exception:
        # Pure Python template sebagai last resort
        if code:
            return _generate_telegram_template(code)
        return _generate_market_template()


# ═══════════════════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════════════════

def chat(uid: int, message: str) -> str:
    """Content Writer chat — generate konten trading per platform.

    Provider chain: freemodel.dev (primary, with history) → Gemini fallback
    (stateless, no history) → Ollama → Python template (last resort).

    Why Gemini is stateless: Gemini SDK uses opaque Content objects for
    history that don't round-trip cleanly through SQLite. Pre-fix, we
    serialized them into the same store as freemodel's dicts and ended
    up with mingled-shape lists that needed runtime filtering. Cheaper to
    just drop history on the rare Gemini fallback path.
    """
    from ai.llm_client import chat_freemodel, is_freemodel_configured

    if message.strip() == "/reset":
        history_store.clear(_AGENT_NS, uid)
        return "Content chat direset."

    # ── 1. freemodel.dev (GPT-5.5 via Responses API) — primary ──────────────
    if is_freemodel_configured():
        input_list = history_store.get(_AGENT_NS, uid)
        input_list.append({"role": "user", "content": message})

        reply = chat_freemodel(
            system_prompt=SYSTEM_PROMPT,
            input_list=input_list,
            tools=_OLLAMA_TOOLS,    # already OpenAI Chat Completions format
            tool_executor=_execute_tool,
        )
        if reply is not None:
            history_store.record_turn(_AGENT_NS, uid, message, reply)
            return reply
        logger.warning("[CONTENT] freemodel gagal, fallback ke Gemini...")

    # ── 2. Gemini fallback — stateless single-turn ──────────────────────────
    if GEMINI_API_KEY:
        client = _get_client()
        for model in MODEL_FALLBACK:
            try:
                session  = client.chats.create(model=model, config=_CHAT_CONFIG, history=[])
                response = session.send_message(message)
                reply = response.text or "Tidak ada respons."
                # Still record the turn so freemodel sees it when it comes back
                history_store.record_turn(_AGENT_NS, uid, message, reply)
                return reply
            except Exception as e:
                err_str = str(e)
                if any(x in err_str for x in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                    continue
                return f"❌ Error: {err_str[:300]}"

    if _is_ollama_running():
        try:
            return f"[lokal] {_chat_ollama(message)}"
        except Exception as e:
            logger.warning(f"Ollama 7B gagal ({e}), skip ke Python template")

    # Last resort: Python template (tidak butuh LLM apapun)
    msg_lower = message.lower()
    is_ig      = any(x in msg_lower for x in ("instagram", "ig ", "insta"))
    is_twitter = any(x in msg_lower for x in ("twitter", "tweet", "thread"))
    is_market  = any(x in msg_lower for x in ("market", "ihsg", "bursa", "update"))
    code = _extract_code_from_message(message)

    if is_ig or is_twitter:
        platform = "Instagram" if is_ig else "Twitter/X"
        return (
            f"⏳ <b>AI sedang sibuk</b> — {platform} butuh AI.\n\n"
            f"Sementara ini, format Telegram Channel tersedia:\n\n"
            + (_generate_telegram_template(code) if code else _generate_market_template())
        )

    if code:
        return _generate_telegram_template(code)
    if is_market:
        return _generate_market_template()

    return "⏳ AI sedang sibuk. Coba lagi dalam beberapa menit."


def clear_history(uid: int):
    _histories.pop(uid, None)
