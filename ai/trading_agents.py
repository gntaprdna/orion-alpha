"""ai.trading_agents — Collaborative Swing Trading Analysis Framework.

3 specialized agents run via Python (no LLM needed for data fetch):
  1. TechnicalAgent  — signal, swing setup, S/R, entry/SL/TP
  2. MarketAgent     — regime, IHSG, macro context
  3. RiskAgent       — position sizing, capital at risk, R/R

Verdict Agent (Gemini/Qwen 3B) synthesizes all 3 → GO / WAIT / SKIP
"""
import os
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

import ollama as _ol_module

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DEFAULT_MODAL  = float(os.getenv("TRADING_MODAL", "10000000"))
RISK_PCT       = 0.02  # 2% risk per trade

_VERDICT_SYSTEM = """Kamu adalah Orion Alpha Trading Analyst — analis swing trading saham IDX.

Tugasmu: baca data dari 3 agent, berikan verdict singkat dan actionable.

FORMAT OUTPUT (WAJIB, gunakan persis ini):
VERDICT: GO
ALASAN: [2-3 kalimat mengapa setup ini layak/tidak]
ENTRY: [level entry yang disarankan, sertakan alasan singkat]
RISIKO: [risiko dalam rupiah dan persentase modal]
CATATAN: [1 kalimat tips atau peringatan penting]

VERDICT hanya boleh: GO / WAIT / SKIP
- GO   = setup valid, timing bagus, market mendukung
- WAIT = setup ada tapi tunggu konfirmasi lebih lanjut
- SKIP = setup lemah, market tidak mendukung, atau risk terlalu besar

Gunakan HANYA angka dari data yang diberikan. Bahasa Indonesia singkat."""


# ═══════════════════════════════════════════════════════════════════════════════
# AGENT 1 — TECHNICAL
# ═══════════════════════════════════════════════════════════════════════════════

def _derive_trend(sig: dict) -> str:
    ema_bull = sig.get("ema_bull", False)
    st_bull  = sig.get("st_bull", False)
    above200 = sig.get("above_ema200", False)
    if ema_bull and st_bull and above200: return "Uptrend Kuat"
    if ema_bull and above200:            return "Uptrend"
    if not ema_bull and not above200:    return "Downtrend"
    return "Mixed"


def _derive_macd(sig: dict) -> str:
    h = sig.get("macd_hist", 0) or 0
    if h > 0:   return "Bullish cross"
    if h < 0:   return "Bearish cross"
    return "Flat"


def _derive_volume(sig: dict) -> str:
    r = sig.get("vol_ratio", 1) or 1
    if r >= 2.0:  return f"Sangat tinggi ({r:.1f}x)"
    if r >= 1.3:  return f"Tinggi ({r:.1f}x)"
    if r <= 0.5:  return f"Rendah ({r:.1f}x)"
    return f"Normal ({r:.1f}x)"


def _checklist_count(checklist: list) -> tuple[int, int]:
    """Return (passed, total) untuk checklist items (tuple atau dict)."""
    passed = 0
    for item in checklist:
        if isinstance(item, dict):
            if item.get("passed"):
                passed += 1
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            if item[1]:
                passed += 1
    return passed, len(checklist)


def _run_technical_agent(code: str) -> dict:
    """Fetch sinyal teknikal + swing setup dari cached_signal. Pure Python, no LLM."""
    from core.cache import cached_signal

    result = {
        "code": code, "price": 0, "signal": "N/A",
        "score": 0, "confluence": 0,
        "rsi": 0, "adx": 0, "vol_ratio": 1.0,
        "trend": "N/A", "macd_signal": "N/A", "volume_signal": "N/A",
        "entry": 0, "entry_hi": 0, "entry_reason": "",
        "sl": 0, "tp1": 0, "tp2": 0, "rr": 0,
        "risk_level": "", "risk_score": 0,
        "support": [], "resist": [],
        "setup_type": None, "setup_name": None, "setup_quality": 0,
        "setup_direction": "N/A", "setup_checklist_summary": "",
        "entry_zone_lo": 0, "entry_zone_hi": 0, "holding_days": "",
        "warnings": [],
    }

    try:
        sig = cached_signal(code)
        if not sig:
            return result

        price = sig.get("price", 0)
        sw    = sig.get("swing_setup")  # reuse dari cached signal — jangan compute ulang

        # Entry zone dari swing setup (lebih akurat) atau best_entry dari signal engine
        entry    = sig.get("best_entry") or price
        entry_hi = sig.get("best_entry_hi") or entry
        if sw:
            ez_lo = sw.get("entry_zone_lo") or 0
            ez_hi = sw.get("entry_zone_hi") or 0
            if ez_lo and ez_hi and ez_lo < ez_hi and ez_hi < price * 1.05:
                entry    = ez_lo
                entry_hi = ez_hi

        result.update({
            "price":          price,
            "signal":         sig.get("signal", "N/A"),
            "score":          sig.get("score", 0),        # 0-100
            "confluence":     sig.get("confluence", 0),   # 0-12
            "rsi":            round(sig.get("rsi", 0), 1),
            "adx":            round(sig.get("adx", 0), 1),
            "vol_ratio":      round(sig.get("vol_ratio", 1) or 1, 2),
            "trend":          _derive_trend(sig),
            "macd_signal":    _derive_macd(sig),
            "volume_signal":  _derive_volume(sig),
            "entry":          entry,
            "entry_hi":       entry_hi,
            "entry_reason":   sig.get("best_entry_reason", ""),
            "sl":             sig.get("sl", 0),
            "tp1":            sig.get("tp1", 0),
            "tp2":            sig.get("tp2", 0),
            "rr":             sig.get("rr", 0),
            "risk_level":     sig.get("risk_level", ""),
            "risk_score":     sig.get("risk_score", 0),
            "support":        sorted([s for s in (sig.get("support") or []) if s and s < price], reverse=True)[:3],
            "resist":         sorted([r for r in (sig.get("resist")  or []) if r and r > price])[:3],
            "warnings":       sig.get("warnings", []),
        })

        if sw and isinstance(sw, dict):
            passed, total = _checklist_count(sw.get("checklist", []))
            hold = sw.get("holding_days", "")
            hold_str = f"{hold[0]}–{hold[1]}" if isinstance(hold, (tuple, list)) and len(hold) >= 2 else str(hold)
            result.update({
                "setup_type":             sw.get("setup_type", ""),
                "setup_name":             sw.get("setup_name") or sw.get("setup_type", "").replace("_", " ").title(),
                "setup_quality":          sw.get("quality", 0),
                "setup_direction":        sw.get("direction", "N/A"),
                "setup_checklist_summary": f"{passed}/{total} konfirmasi",
                "entry_zone_lo":          sw.get("entry_zone_lo", 0),
                "entry_zone_hi":          sw.get("entry_zone_hi", 0),
                "holding_days":           hold_str,
            })

    except Exception as e:
        logger.warning(f"TechnicalAgent error: {e}")

    return result


def _format_technical(t: dict) -> str:
    """Format untuk LLM prompt — dense, informative."""
    lines = [
        "═══ TECHNICAL AGENT ═══",
        f"Sinyal    : {t['signal']} (Score {t['score']}/100, Confluensi {t['confluence']}/12)",
        f"Harga     : Rp {t['price']:,.0f}",
        f"Trend     : {t['trend']}  |  ADX: {t['adx']}",
        f"RSI       : {t['rsi']}  |  Vol: {t['volume_signal']}",
        f"MACD      : {t['macd_signal']}",
    ]
    if t["entry"]:
        if t["entry_hi"] and t["entry_hi"] != t["entry"]:
            lines.append(f"Entry Zone: Rp {t['entry']:,.0f} – {t['entry_hi']:,.0f}")
        else:
            lines.append(f"Entry     : Rp {t['entry']:,.0f}")
        if t["entry_reason"]:
            lines.append(f"          → {t['entry_reason']}")
    if t["sl"]:
        sl_pct = (t["sl"] - t["entry"]) / t["entry"] * 100 if t["entry"] else 0
        lines.append(f"SL        : Rp {t['sl']:,.0f} ({sl_pct:+.1f}%)")
    if t["tp1"]:
        tp1_pct = (t["tp1"] - t["entry"]) / t["entry"] * 100 if t["entry"] else 0
        lines.append(f"TP1       : Rp {t['tp1']:,.0f} ({tp1_pct:+.1f}%)")
    if t["tp2"]:
        tp2_pct = (t["tp2"] - t["entry"]) / t["entry"] * 100 if t["entry"] else 0
        lines.append(f"TP2       : Rp {t['tp2']:,.0f} ({tp2_pct:+.1f}%)")
    if t["rr"]:
        lines.append(f"R/R       : {t['rr']:.1f}x")
    if t["support"]:
        lines.append(f"Support   : {' | '.join(f'Rp {s:,.0f}' for s in t['support'])}")
    if t["resist"]:
        lines.append(f"Resist    : {' | '.join(f'Rp {r:,.0f}' for r in t['resist'])}")
    if t["risk_level"]:
        lines.append(f"Risk Level: {t['risk_level']} ({t['risk_score']}/100)")
    if t["setup_name"]:
        lines.append(f"Setup     : {t['setup_name']} ({t['setup_direction']}, Q={t['setup_quality']}/100)")
        lines.append(f"          → {t['setup_checklist_summary']}  |  Hold {t['holding_days']} hari")
    if t["warnings"]:
        lines.append(f"Warning   : {' | '.join(t['warnings'][:2])}")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# AGENT 2 — MARKET CONTEXT
# ═══════════════════════════════════════════════════════════════════════════════

def _run_market_agent() -> dict:
    """Fetch kondisi market & makro. Pure Python, no LLM."""
    from core.cache import cached_regime, cached_macro

    result = {
        "regime": "N/A", "strength": "N/A",
        "ihsg": 0, "ihsg_chg": 0,
        "advances": 0, "declines": 0,
        "usd_idr": 0, "gold": 0, "oil": 0,
    }
    try:
        regime = cached_regime() or {}
        macro  = cached_macro()  or {}
        result.update({
            "regime":   regime.get("regime", "N/A"),
            "strength": regime.get("strength", "N/A"),
            "ihsg":     regime.get("ihsg_price", 0),
            "ihsg_chg": regime.get("ihsg_change_pct", 0),
            "advances": regime.get("advances", 0),
            "declines": regime.get("declines", 0),
            "usd_idr":  macro.get("usd_idr", 0),
            "gold":     macro.get("gold", 0),
            "oil":      macro.get("oil", 0),
        })
    except Exception as e:
        logger.warning(f"MarketAgent error: {e}")
    return result


def _format_market(m: dict) -> str:
    sign = "+" if m["ihsg_chg"] >= 0 else ""
    lines = [
        "═══ MARKET AGENT ═══",
        f"Regime  : {m['regime']} ({m['strength']})",
        f"IHSG    : {m['ihsg']:,.0f} ({sign}{m['ihsg_chg']:.2f}%)",
        f"Advance : {m['advances']}  |  Decline: {m['declines']}",
    ]
    if m["usd_idr"]:
        lines.append(f"USD/IDR : {m['usd_idr']:,.0f}")
    if m["gold"]:
        lines.append(f"Gold    : ${m['gold']:,.0f}/oz")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# AGENT 3 — RISK
# ═══════════════════════════════════════════════════════════════════════════════

def _run_risk_agent(technical: dict, modal: float) -> dict:
    """Hitung position sizing berdasarkan 2% risk rule. Pure Python."""
    entry = technical.get("entry") or technical.get("price", 0)
    sl    = technical.get("sl", 0)
    rr    = technical.get("rr", 0)

    result = {
        "modal": modal, "entry": entry, "sl": sl,
        "risk_per_share": 0, "risk_pct_entry": 0,
        "max_risk_rp": 0, "recommended_lot": 0,
        "capital_used": 0, "capital_pct": 0,
        "rr": rr,
    }

    if entry <= 0 or sl <= 0 or sl >= entry:
        return result

    risk_per_share  = entry - sl
    max_risk_rp     = modal * RISK_PCT
    shares_max      = int(max_risk_rp / risk_per_share)
    recommended_lot = max(1, shares_max // 100)
    capital_used    = recommended_lot * 100 * entry
    capital_pct     = capital_used / modal * 100

    result.update({
        "risk_per_share":  round(risk_per_share, 0),
        "risk_pct_entry":  round(risk_per_share / entry * 100, 2),
        "max_risk_rp":     round(max_risk_rp, 0),
        "recommended_lot": recommended_lot,
        "capital_used":    round(capital_used, 0),
        "capital_pct":     round(capital_pct, 1),
    })
    return result


def _format_risk(r: dict) -> str:
    lines = [
        "═══ RISK AGENT ═══",
        f"Modal    : Rp {r['modal']:,.0f}",
        f"Max Risk : Rp {r['max_risk_rp']:,.0f} (2% modal)",
    ]
    if r["risk_per_share"]:
        lines.append(f"Risk/sh  : Rp {r['risk_per_share']:,.0f} ({r['risk_pct_entry']:.1f}% dari entry)")
        lines.append(f"Lot opt  : {r['recommended_lot']} lot ({r['recommended_lot']*100} lembar)")
        lines.append(f"Dipakai  : Rp {r['capital_used']:,.0f} ({r['capital_pct']:.1f}% modal)")
    if r["rr"]:
        lines.append(f"R/R      : {r['rr']:.1f}x")
    if not r["risk_per_share"]:
        lines.append("⚠️ SL tidak tersedia — tidak bisa hitung sizing")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# RULE-BASED FALLBACK VERDICT
# ═══════════════════════════════════════════════════════════════════════════════

def _rule_based_verdict(t: dict, m: dict, r: dict) -> str:
    score   = t.get("score", 0)         # 0-100
    conf    = t.get("confluence", 0)    # 0-12
    signal  = t.get("signal", "")
    regime  = m.get("regime", "").lower()
    rr      = r.get("rr", 0)
    quality = t.get("setup_quality", 0)
    rsi     = t.get("rsi", 50)

    is_bullish = any(x in regime for x in ("bull", "uptrend"))
    is_bearish = any(x in regime for x in ("bear", "downtrend"))
    is_strong  = signal in ("BUY", "STRONG BUY")
    lot_ok     = r.get("recommended_lot", 0) > 0

    if score >= 65 and conf >= 7 and is_strong and rr >= 2 and is_bullish and quality >= 60:
        verdict = "GO"
        alasan  = f"Setup kuat (skor {score}/100, {conf}/12 konfluensi, setup Q={quality}/100) dengan market bullish. R/R {rr:.1f}x layak."
    elif score >= 50 and conf >= 5 and is_strong and rr >= 1.5:
        verdict = "WAIT"
        alasan  = f"Setup cukup ({score}/100, {conf}/12 konfluensi) tapi tunggu konfirmasi volume atau pullback ke zona entry."
    elif is_bearish or score < 40 or signal in ("SELL", "STRONG SELL"):
        verdict = "SKIP"
        alasan  = f"Market {m.get('regime', 'tidak jelas')} atau sinyal lemah ({score}/100). Cari setup lain."
    elif rsi > 75:
        verdict = "WAIT"
        alasan  = f"RSI {rsi:.0f} overbought — tunggu pullback ke zona entry sebelum masuk."
    else:
        verdict = "WAIT"
        alasan  = f"Setup belum cukup kuat ({score}/100, {conf}/12 konfluensi). Pantau dan tunggu konfirmasi."

    if t.get("entry_hi") and t["entry_hi"] != t.get("entry"):
        entry_str = f"Rp {t['entry']:,.0f} – {t['entry_hi']:,.0f}"
    elif t.get("entry"):
        entry_str = f"Rp {t['entry']:,.0f}"
    else:
        entry_str = "Lihat area support"

    risk_str = (
        f"Rp {r['max_risk_rp']:,.0f} ({r.get('recommended_lot',0)} lot)"
        if lot_ok else "SL belum tersedia"
    )
    catatan = (
        "Pasang SL setelah entry dan patuhi position sizing."
        if verdict == "GO"
        else "Jangan FOMO — setup bagus berikutnya selalu ada."
    )

    return (
        f"VERDICT: {verdict}\n"
        f"ALASAN: {alasan}\n"
        f"ENTRY: {entry_str}\n"
        f"RISIKO: {risk_str}\n"
        f"CATATAN: {catatan}"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# VERDICT AGENT — LLM SYNTHESIS
# ═══════════════════════════════════════════════════════════════════════════════

def _verdict_freemodel(code: str, tech_txt: str, market_txt: str, risk_txt: str) -> str:
    """Verdict synthesis via freemodel.dev (GPT-5.5). No tools, single-turn."""
    from ai.llm_client import chat_freemodel_text

    prompt = (
        f"Saham: {code}\n\n"
        f"{tech_txt}\n\n{market_txt}\n\n{risk_txt}\n\n"
        f"Berikan verdict swing trading berdasarkan data di atas."
    )
    reply = chat_freemodel_text(
        system_prompt=_VERDICT_SYSTEM,
        user_message=prompt,
    )
    return reply or ""


def _verdict_gemini(code: str, tech_txt: str, market_txt: str, risk_txt: str) -> str:
    """Fallback verdict via Gemini (existing path)."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        f"Saham: {code}\n\n"
        f"{tech_txt}\n\n{market_txt}\n\n{risk_txt}\n\n"
        f"Berikan verdict swing trading berdasarkan data di atas."
    )
    config = types.GenerateContentConfig(system_instruction=_VERDICT_SYSTEM)

    for model in ("gemini-2.5-flash", "gemini-2.0-flash-lite", "gemini-2.0-flash"):
        try:
            resp = client.models.generate_content(model=model, contents=prompt, config=config)
            return resp.text or ""
        except Exception as e:
            if any(x in str(e) for x in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                continue
            raise
    return ""


def _verdict_ollama(code: str, tech_txt: str, market_txt: str, risk_txt: str) -> str:
    prompt = (
        f"Saham: {code}\n\n"
        f"{tech_txt}\n\n{market_txt}\n\n{risk_txt}\n\n"
        f"Berikan verdict dengan format:\n"
        f"VERDICT: GO/WAIT/SKIP\n"
        f"ALASAN: (2-3 kalimat)\n"
        f"ENTRY: (level harga)\n"
        f"RISIKO: (rupiah dan lot)\n"
        f"CATATAN: (1 kalimat)"
    )
    try:
        resp = _ol_module.chat(
            model="qwen2.5:3b",
            messages=[
                {"role": "system", "content": _VERDICT_SYSTEM},
                {"role": "user",   "content": prompt},
            ],
        )
        return (resp.message.content or "").strip()
    except Exception:
        return ""


def _is_ollama_running() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2)
        return True
    except Exception:
        return False


# ═══════════════════════════════════════════════════════════════════════════════
# FORMAT FINAL OUTPUT — clean HTML card
# ═══════════════════════════════════════════════════════════════════════════════

def _parse_verdict(text: str) -> dict:
    result = {"verdict": "WAIT", "alasan": "", "entry": "", "risiko": "", "catatan": ""}
    for line in text.strip().splitlines():
        line = line.strip()
        for key in ("VERDICT", "ALASAN", "ENTRY", "RISIKO", "CATATAN"):
            if line.startswith(f"{key}:"):
                val = line.split(":", 1)[1].strip()
                k   = key.lower()
                if k == "verdict" and val.upper() in ("GO", "WAIT", "SKIP"):
                    result[k] = val.upper()
                else:
                    result[k] = val
    return result


def _format_final_output(code: str, t: dict, m: dict, r: dict, verdict_text: str) -> str:
    v = _parse_verdict(verdict_text)

    VERDICT_COLOR = {"GO": "🟢", "WAIT": "🟡", "SKIP": "🔴"}
    SIG_EMOJI     = {
        "STRONG BUY": "🔥", "BUY": "📈", "NETRAL": "➡️",
        "SELL": "📉", "STRONG SELL": "💀",
    }
    RISK_BADGE = {"Rendah": "🟢", "Sedang": "🟡", "Tinggi": "🟠", "Sangat Tinggi": "🔴"}

    verdict_icon = VERDICT_COLOR.get(v["verdict"], "⚪")
    sig_icon     = SIG_EMOJI.get(t["signal"], "❓")
    sep          = "──────────────────────"

    # ── Header ────────────────────────────────────────────────────────────────
    lines = [
        f"{verdict_icon} <b>{v['verdict']}  —  {code}</b>",
        sep,
    ]

    # ── Signal & Price ─────────────────────────────────────────────────────────
    lines += [
        f"{sig_icon} <b>{t['signal']}</b>  ·  Skor <b>{t['score']}/100</b>  ·  {t['confluence']}/12 konfluensi",
        f"💰 Harga  <code>Rp {t['price']:,.0f}</code>",
    ]

    # ── Entry zone ─────────────────────────────────────────────────────────────
    if t["entry"]:
        if t["entry_hi"] and t["entry_hi"] != t["entry"]:
            lines.append(f"🔵 Entry  <code>Rp {t['entry']:,.0f} – {t['entry_hi']:,.0f}</code>")
        else:
            lines.append(f"🔵 Entry  <code>Rp {t['entry']:,.0f}</code>")
        if t["entry_reason"]:
            lines.append(f"         <i>{t['entry_reason']}</i>")

    # ── SL / TP ────────────────────────────────────────────────────────────────
    entry_ref = t["entry"] or t["price"]
    if t["sl"] and entry_ref:
        sl_pct = (t["sl"] - entry_ref) / entry_ref * 100
        lines.append(f"🛑 SL     <code>Rp {t['sl']:,.0f}</code>  ({sl_pct:+.1f}%)")
    if t["tp1"] and entry_ref:
        tp1_pct = (t["tp1"] - entry_ref) / entry_ref * 100
        lines.append(f"✅ TP1    <code>Rp {t['tp1']:,.0f}</code>  ({tp1_pct:+.1f}%)")
    if t["tp2"] and entry_ref:
        tp2_pct = (t["tp2"] - entry_ref) / entry_ref * 100
        lines.append(f"✅ TP2    <code>Rp {t['tp2']:,.0f}</code>  ({tp2_pct:+.1f}%)")
    if t["rr"]:
        lines.append(f"⚖️ R/R    <b>{t['rr']:.1f}x</b>")

    # ── Swing setup ────────────────────────────────────────────────────────────
    if t["setup_name"]:
        dir_icon = "🟢" if "bullish" in t["setup_direction"].lower() else "🔴"
        hold     = f"  ·  hold {t['holding_days']} hari" if t["holding_days"] else ""
        lines += [
            sep,
            f"⚡ <b>{t['setup_name']}</b>  {dir_icon}  Q={t['setup_quality']}/100  ·  {t['setup_checklist_summary']}{hold}",
        ]

    # ── Trend indicators compact ───────────────────────────────────────────────
    lines += [
        sep,
        f"Trend    {t['trend']}  ·  RSI {t['rsi']}  ·  ADX {t['adx']}",
        f"MACD     {t['macd_signal']}  ·  Vol {t['volume_signal']}",
    ]

    # ── Market ────────────────────────────────────────────────────────────────
    ihsg_sign = "+" if m["ihsg_chg"] >= 0 else ""
    lines += [
        f"Market   {m['regime']}  ·  IHSG {ihsg_sign}{m['ihsg_chg']:.2f}%",
    ]

    # ── Sizing ────────────────────────────────────────────────────────────────
    if r["recommended_lot"]:
        lines.append(
            f"Sizing   <b>{r['recommended_lot']} lot</b>  ·  "
            f"Risk <b>Rp {r['max_risk_rp']:,.0f}</b>  ·  "
            f"{r['capital_pct']:.1f}% modal"
        )
    else:
        lines.append("Sizing   ⚠️ SL tidak tersedia")

    # ── Risk level ────────────────────────────────────────────────────────────
    if t["risk_level"]:
        rb = RISK_BADGE.get(t["risk_level"], "⚪")
        lines.append(f"Risk     {rb} {t['risk_level']}  ({t['risk_score']}/100)")

    # ── Verdict reasoning ─────────────────────────────────────────────────────
    lines.append(sep)
    if v["alasan"]:
        lines.append(f"<i>{v['alasan']}</i>")
    if v["catatan"]:
        lines.append(f"💡 {v['catatan']}")

    # ── Warnings ──────────────────────────────────────────────────────────────
    if t["warnings"]:
        lines.append(sep)
        for w in t["warnings"][:2]:
            lines.append(f"⚠️ <i>{w}</i>")

    lines += [sep, "Bukan rekomendasi investasi. DYOR."]
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════════════════

def analyze(code: str, modal: float = DEFAULT_MODAL) -> str:
    """Jalankan full trading analysis framework untuk satu saham."""
    code = code.upper().strip()

    technical = _run_technical_agent(code)
    market    = _run_market_agent()
    risk      = _run_risk_agent(technical, modal)

    if technical["price"] == 0:
        return f"❌ Data <b>{code}</b> tidak tersedia. Pastikan kode saham benar."

    tech_txt   = _format_technical(technical)
    market_txt = _format_market(market)
    risk_txt   = _format_risk(risk)

    # Verdict provider chain: freemodel.dev → Gemini → Ollama → rule-based
    verdict_text = ""
    from ai.llm_client import is_freemodel_configured

    if is_freemodel_configured():
        try:
            verdict_text = _verdict_freemodel(code, tech_txt, market_txt, risk_txt)
        except Exception as e:
            logger.warning(f"freemodel verdict failed: {e}")

    if not verdict_text and GEMINI_API_KEY:
        try:
            verdict_text = _verdict_gemini(code, tech_txt, market_txt, risk_txt)
        except Exception as e:
            logger.warning(f"Gemini verdict failed: {e}")

    if not verdict_text and _is_ollama_running():
        try:
            verdict_text = _verdict_ollama(code, tech_txt, market_txt, risk_txt)
        except Exception as e:
            logger.warning(f"Ollama verdict failed: {e}")

    if not verdict_text:
        verdict_text = _rule_based_verdict(technical, market, risk)

    return _format_final_output(code, technical, market, risk, verdict_text)
