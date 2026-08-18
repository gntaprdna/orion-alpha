"""ai.threads_writer — Qwen 3B content generator untuk Threads.

4 jenis konten:
  1. Morning brief (regime + macro + fokus hari ini)
  2. Swing alert (setup detected)
  3. Closing recap (IHSG close, top movers)
  4. Edu tip (random insight harian)

Semua output max ~500 chars (Threads limit). Hard truncate kalau melewati.
"""
import json
import logging
import random
from datetime import datetime

from core.config import WIB, EDU_TOPICS, WATCHLIST_FLAT
from core.cache import cached_signal, cached_regime, cached_macro

logger = logging.getLogger(__name__)

OLLAMA_MODEL = "qwen2.5:3b"
OLLAMA_HOST  = "http://localhost:11434"
MAX_CHARS    = 490  # tinggalin buffer dari 500 Threads limit


SYSTEM_PROMPT = """Kamu adalah social media writer untuk Orion Alpha — analyst quant saham IDX.

VOICE:
- Profesional tapi ramah (kayak analis senior ngobrol santai)
- "Data over hype" — hindari clickbait, kata lebay, atau FOMO-inducing
- Bahasa Indonesia natural (mix dgn istilah teknikal English yg umum: RSI, breakout, entry, SL, TP)
- Singkat padat — max 400 karakter

FORMAT:
- Plain text (bukan Markdown/HTML) — untuk Threads/Twitter
- Emoji max 2-3, strategis (📈 📊 ⚠️ 🟢 🔴)
- Baris pendek, paragraf dipisah baris kosong
- SELALU disclaimer di akhir: "DYOR." atau "Bukan rekomendasi."

ATURAN:
- Jangan pakai hashtag berlebihan (max 2 hashtag di akhir, opsional)
- Jangan pakai ALL CAPS kecuali ticker
- Jangan bikin janji return (e.g., "cuan 20% pasti")
- Angka harga format Indonesia: Rp 9.400 (titik buat ribuan)"""


def _ollama_ready() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen(f"{OLLAMA_HOST}/api/tags", timeout=2)
        return True
    except Exception:
        return False


def _qwen_generate(user_prompt: str, max_tokens: int = 200) -> str:
    """Call Qwen 3B. Return generated text, strip code fences."""
    if not _ollama_ready():
        return "[Ollama offline — aktifin dulu: `ollama serve`]"
    try:
        import ollama as ol
        response = ol.chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_prompt},
            ],
            options={"temperature": 0.6, "num_predict": max_tokens},
        )
        text = (response.message.content or "").strip()
        # Strip common wrappers
        for wrap in ("```markdown", "```text", "```"):
            if text.startswith(wrap):
                text = text[len(wrap):].lstrip("\n")
        if text.endswith("```"):
            text = text[:-3].rstrip()
        return text
    except Exception as e:
        logger.error(f"[threads-writer] Qwen error: {e}")
        return f"[Error generate: {str(e)[:100]}]"


def _truncate(text: str, limit: int = MAX_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit - 3].rstrip() + "..."


# ═══════════════════════════════════════════════════════════════════════════════
# CONTENT GENERATORS
# ═══════════════════════════════════════════════════════════════════════════════

def generate_morning_brief() -> str:
    """Brief pagi: regime + macro + fokus hari ini."""
    now_str = datetime.now(WIB).strftime("%d %b %Y")

    try:
        regime = cached_regime() or {}
        macro  = cached_macro() or {}
    except Exception as e:
        logger.warning(f"[threads-writer] regime/macro fetch gagal: {e}")
        regime = {}; macro = {}

    # Find 1-2 top setup dari watchlist (cepat, max 10 saham)
    top_setups = []
    for code in WATCHLIST_FLAT[:10]:
        try:
            r = cached_signal(code)
            if r is None:
                continue
            sw = r.get("swing_setup") or {}
            if sw.get("quality", 0) >= 65:
                top_setups.append({
                    "code": code,
                    "setup": sw.get("setup_type", "").replace("_", " "),
                    "quality": sw.get("quality"),
                    "price": r.get("price"),
                })
        except Exception:
            continue
    top_setups = top_setups[:2]

    context = {
        "tanggal":  now_str,
        "regime":   regime.get("regime", "?"),
        "ihsg":     macro.get("IHSG", {}),
        "usdidr":   macro.get("USDIDR", {}),
        "top_setups": top_setups,
    }

    prompt = (
        f"Tulis morning brief Threads (max 400 char) buat trader IDX berdasarkan data ini:\n\n"
        f"{json.dumps(context, ensure_ascii=False, indent=2)}\n\n"
        f"Format yg diharapkan:\n"
        f"- Opening emoji + judul (Morning Brief / Pagi Trader)\n"
        f"- Regime market 1 baris\n"
        f"- IHSG + USD/IDR 1 baris\n"
        f"- Setup yg dipantau (1-2 saham dari data top_setups, kalau ada)\n"
        f"- Closing: 'DYOR.' atau 'Bukan rekomendasi.'\n\n"
        f"Mulai tulis sekarang (PLAIN TEXT, bukan markdown):"
    )
    return _truncate(_qwen_generate(prompt, max_tokens=200))


def generate_swing_alert(code: str) -> str:
    """Draft alert swing setup untuk kode tertentu."""
    code = code.upper().strip()
    try:
        r = cached_signal(code)
    except Exception as e:
        return f"[Error fetch {code}: {e}]"

    if r is None:
        return f"[Data {code} tidak tersedia]"

    sw    = r.get("swing_setup") or {}
    build = r.get("swing_build") or {}
    sltp  = build.get("sltp", {})

    if not sw:
        return f"[{code} belum ada swing setup terdeteksi saat ini]"

    context = {
        "code":       code,
        "setup":      sw.get("setup_type", "").replace("_", " ").title(),
        "quality":    sw.get("quality"),
        "direction":  sw.get("direction"),
        "price":      r.get("price"),
        "entry":      sltp.get("entry"),
        "sl":         sltp.get("sl"),
        "tp1":        sltp.get("tp1"),
        "rr":         sltp.get("rr"),
        "rsi":        round(r.get("rsi", 0), 0),
        "regime":     r.get("regime"),
        "trend":      r.get("trend"),
    }

    prompt = (
        f"Tulis swing alert Threads (max 400 char) berdasarkan data:\n\n"
        f"{json.dumps(context, ensure_ascii=False, indent=2)}\n\n"
        f"Format:\n"
        f"- Opening: emoji + 'Swing Alert — <KODE>'\n"
        f"- Nama setup + quality score (misal: 'Pullback Uptrend · Q78')\n"
        f"- Entry, SL, TP1 dalam format Rupiah (Rp 9.400)\n"
        f"- Konteks 1 baris (regime, RSI, trend)\n"
        f"- Note: tunggu konfirmasi candle atau warning lainnya\n"
        f"- Closing: 'Bukan rekomendasi. DYOR.'\n\n"
        f"Mulai tulis (PLAIN TEXT):"
    )
    return _truncate(_qwen_generate(prompt, max_tokens=220))


def generate_closing_recap() -> str:
    """Recap penutupan market: IHSG close, top movers dari watchlist."""
    now_str = datetime.now(WIB).strftime("%d %b %Y")

    try:
        macro  = cached_macro() or {}
    except Exception:
        macro = {}

    # Scan watchlist, ambil top 3 gainer & top 3 loser hari ini
    gainers = []
    losers  = []
    for code in WATCHLIST_FLAT[:20]:  # sample 20 saham biar cepat
        try:
            r = cached_signal(code)
            if r is None: continue
            pct = r.get("pct_chg") or r.get("change_pct") or 0
            gainers.append((code, pct)) if pct > 0 else losers.append((code, pct))
        except Exception:
            continue
    gainers.sort(key=lambda x: x[1], reverse=True)
    losers.sort(key=lambda x: x[1])

    context = {
        "tanggal": now_str,
        "ihsg":    macro.get("IHSG", {}),
        "usdidr":  macro.get("USDIDR", {}),
        "top_gainers": [{"code": c, "pct": round(p, 2)} for c, p in gainers[:3]],
        "top_losers":  [{"code": c, "pct": round(p, 2)} for c, p in losers[:3]],
    }

    prompt = (
        f"Tulis closing recap Threads (max 400 char) buat trader IDX:\n\n"
        f"{json.dumps(context, ensure_ascii=False, indent=2)}\n\n"
        f"Format:\n"
        f"- Opening emoji + 'Market Close'\n"
        f"- IHSG close + % change\n"
        f"- USD/IDR 1 baris\n"
        f"- Top movers 2-3 baris (gainers atau losers yg signifikan)\n"
        f"- Sentimen singkat 1 baris\n"
        f"- Closing netral\n\n"
        f"Mulai tulis (PLAIN TEXT):"
    )
    return _truncate(_qwen_generate(prompt, max_tokens=220))


def generate_edu_tip() -> str:
    """Edu tip harian — random pick dari EDU_TOPICS, Qwen bikin insight singkat."""
    topic = random.choice(list(EDU_TOPICS.keys()))
    raw   = EDU_TOPICS.get(topic) or {}
    if not isinstance(raw, dict):
        return f"[EDU_TOPICS[{topic}] format tidak dikenal]"

    # Extract fields (schema: emoji, kategori, judul, deskripsi, poin, contoh)
    poin_list = raw.get("poin") or []
    poin_text = " · ".join(str(p) for p in poin_list[:3])

    context = {
        "topik":     topic,
        "judul":     raw.get("judul", topic.upper()),
        "kategori":  raw.get("kategori", ""),
        "deskripsi": (raw.get("deskripsi") or "")[:300],
        "poin_utama": poin_text[:400],
        "contoh":    (raw.get("contoh") or "")[:200],
    }

    prompt = (
        f"Ambil insight singkat & actionable dari materi edukasi ini, buat post Threads "
        f"(max 380 char):\n\n"
        f"{json.dumps(context, ensure_ascii=False, indent=2)}\n\n"
        f"Format:\n"
        f"- Opening: 💡 + judul topik (pakai judul singkat, ga perlu long title)\n"
        f"- 1-2 bullet key takeaway (pakai — sebagai bullet)\n"
        f"- 1 baris 'trap umum' / 'tip pakainya' / contoh praktis\n"
        f"- Closing: 'DYOR' atau 'Selamat trading.'\n\n"
        f"Mulai tulis (PLAIN TEXT, clean Markdown bold gak perlu):"
    )
    return _truncate(_qwen_generate(prompt, max_tokens=200))


def generate_custom(user_prompt: str) -> str:
    """User-provided topik bebas. Qwen bikin draft Threads berdasarkan deskripsi."""
    prompt = (
        f"User minta tulis Threads post tentang: {user_prompt}\n\n"
        f"Max 400 karakter. Plain text. Ikuti voice Orion Alpha (data-driven, tanpa hype, "
        f"Bahasa Indonesia). Closing dengan 'DYOR.' atau disclaimer relevan."
    )
    return _truncate(_qwen_generate(prompt, max_tokens=200))
