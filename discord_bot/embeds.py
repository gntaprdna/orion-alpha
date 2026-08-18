"""
discord_bot.embeds — Discord Embed builders.

Functions: signal_embed, signal_detail_embed, sr_embed, swing_embed,
swing_scan_embed, fundamental_embed, breakout_embed, _build_outcome_embed,
help embeds, edu embeds, brief builders.

All functions are pure (take data dict → return discord.Embed). UI/View
classes live in views.py.
"""
import asyncio
import random
import sqlite3
from datetime import datetime

import discord

from core.config import (
    WIB, WATCHLIST, WATCHLIST_FLAT, TIPS, EDU_TOPICS, DAILY_TIPS,
    JOURNAL_CHANNEL_ID, JOURNAL_DB_PATH,
)
from core.data import (
    get_df, get_price, get_macro, get_global_news, get_indonesia_news,
    get_emiten_news, fmt_news,
)
from core.fundamental import get_fundamental, analyze_fundamental
from core.journal import journal_insert_signal, journal_evaluate_outcome
from core.paths import open_db
from core.market import _get_cached_regime, _get_cached_regime_data
from core.signal_engine import generate_signal

from .helpers import (
    _trunc, _bar, score_bar, score_label, confluence_bar, risk_bar,
    _fmt_rupiah_short, _pct, _x, _rp, _rp_b,
)


# ══════════════════════════════════════════════════════════════════════════════
# BREAKOUT EMBED
# ══════════════════════════════════════════════════════════════════════════════
def breakout_embed(b, is_alert=False):
    """Embed untuk satu event breakout/near-breakout."""
    status = b["status"]
    color = (0x00e676 if status == "breakout" else
             0xff1744 if status == "breakdown" else
             0xffa726 if status == "near_up" else 0xef9a9a)
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    pct_move = round((b["price"] - b["prev"]) / b["prev"] * 100, 2)
    _prefix = "🔔 " if is_alert else ""
    e = discord.Embed(
        title=f"{_prefix}{b['type']} — {b['code']}",
        description=(
            f"Level  **Rp {b['level']:,.0f}**\n"
            f"Harga  **Rp {b['price']:,.0f}**  "
            f"{'▲' if pct_move>=0 else '▼'} {abs(pct_move):.2f}%"
        ),
        color=color, timestamp=datetime.now())

    _vol_icon = "✅" if b["vol_ok"] else "⚠️"
    _adx_icon = "🟢" if b["adx"] > 25 else "🟡" if b["adx"] > 18 else "🔴"
    e.add_field(name="📊 Konfirmasi", value=(
        f"Vol  {_vol_icon} **{b['vol_ratio']}x**  rata-20\n"
        f"ADX  {_adx_icon} **{b['adx']}**\n"
        f"ATR  Rp {b['atr']:,.0f}"
    ), inline=True)

    if status in ("breakout", "breakdown") and b.get("tp1") and b.get("sl"):
        e.add_field(name="🎯 Level Trading", value=(
            f"TP1  **Rp {b['tp1']:,.0f}**\n"
            f"SL   **Rp {b['sl']:,.0f}**\n"
            f"R:R  **1:{b['rr']}**"
        ), inline=True)
    elif b.get("pct_to_level"):
        _dir = "resistance" if status == "near_up" else "support"
        e.add_field(name="📐 Jarak ke Level",
                    value=f"**{b['pct_to_level']:.2f}%** dari {_dir}  Rp {b['level']:,.0f}",
                    inline=True)

    guides = {
        "breakout": "✅ Volume konfirmasi breakout — entry dengan SL di bawah level lama.",
        "breakdown": "⚠️ Volume konfirmasi breakdown — hindari BUY, waspadai penurunan lanjutan.",
        "near_up": "👀 Mendekati resistance — pantau volume, siap entry jika tembus.",
        "near_down": "⚠️ Mendekati support — pantau apakah mantul atau jebol.",
    }
    guide = ("⚠️ Volume lemah — belum terkonfirmasi. Tunggu volume naik."
             if not b["vol_ok"] and status in ("breakout", "breakdown")
             else guides.get(status, ""))
    e.add_field(name="💡", value=guide, inline=False)
    e.set_footer(text=f"{now_str}  ·  Edukatif, bukan saran investasi")
    return e


# ══════════════════════════════════════════════════════════════════════════════
# SWING EMBEDS
# ══════════════════════════════════════════════════════════════════════════════
def swing_embed(r):
    """Embed detail untuk satu saham hasil swing screener."""
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    color = 0x00e676 if r["score"] >= 8 else 0x66bb6a if r["score"] >= 6.5 else 0xffc107
    e = discord.Embed(
        title=f"⚡ Swing — {r['code']}",
        description=(
            f"**{r['rating']}**  ·  Skor {r['score']}/10\n"
            f"Rp **{r['price']:,.0f}**"
        ),
        color=color, timestamp=datetime.now())

    e.add_field(name="✅ Alasan",
                value="\n".join(f"• {rsn}" for rsn in r["reasons"]),
                inline=False)

    _ema = "  ".join(f"EMA{n} ✅" for n in (20, 50, 200) if r["price"] > r[f"ema{n}"])
    _obv = "Akum ✅" if r["obv_confirm"] else "Distr ⚠️"
    e.add_field(name="📊 Indikator", value=(
        f"RSI  **{r['rsi']}**  ·  ADX  **{r['adx']}** {'🔥' if r['adx']>=25 else ''}\n"
        f"Vol  **{r['vol_ratio']}x**  ·  ST  {'✅ Bull' if r['st_bull'] else '❌ Bear'}\n"
        f"MACD Hist  **{r['macd_hist']:+.2f}**  ·  CMF  **{r['cmf']:+.4f}**\n"
        f"OBV  {_obv}  ·  {_ema or 'Semua di bawah EMA'}"
    ), inline=True)

    risk_pct = round((r["price"] - r["sl"]) / r["price"] * 100, 1)
    tp1_pct = round((r["tp1"] - r["price"]) / r["price"] * 100, 1)
    tp2_pct = round((r["tp2"] - r["price"]) / r["price"] * 100, 1)
    e.add_field(name="🎯 Plan", value=(
        f"Entry  **{r['price']:,.0f}**\n"
        f"SL     **{r['sl']:,.0f}**  (-{risk_pct}%)\n"
        f"TP1    **{r['tp1']:,.0f}**  (+{tp1_pct}%)\n"
        f"TP2    **{r['tp2']:,.0f}**  (+{tp2_pct}%)\n"
        f"R:R    **1:{r['rr']}**"
    ), inline=True)

    sr_parts = []
    if r.get("support"):
        sr_parts.append(f"S  **{r['support']:,.0f}**")
    if r.get("resist"):
        sr_parts.append(f"R  **{r['resist']:,.0f}**")
    if sr_parts:
        e.add_field(name="📐 S/R  ·  Hold 1W–1M (daily)", value="  ·  ".join(sr_parts), inline=False)

    e.set_footer(text=f"{now_str}  ·  {random.choice(TIPS)}")
    return e


def swing_scan_embed(results, label):
    """Embed ringkasan hasil scan swing untuk banyak saham."""
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    results = sorted(results, key=lambda x: x["score"], reverse=True)
    e = discord.Embed(
        title=f"⚡ Swing Screener — {label}",
        description=f"**{len(results)}** saham lolos  ·  {now_str}",
        color=0x66bb6a, timestamp=datetime.now())

    if results:
        lines = []
        for r in results[:15]:
            stars = "★★★" if r["score"] >= 8 else "★★" if r["score"] >= 6.5 else "★"
            rr_str = f"R:R 1:{r['rr']}" if r["rr"] > 0 else ""
            lines.append(
                f"`{r['code']:<5}` Rp {r['price']:>8,.0f}  "
                f"**{r['score']}** {stars}  RSI {r['rsi']}  Vol {r['vol_ratio']}x"
                + (f"  {rr_str}" if rr_str else "")
            )
        e.add_field(name="🟢 Candidates", value="\n".join(lines), inline=False)

        top = results[0]
        e.add_field(name=f"🏆 Top Pick  {top['code']}", value=(
            f"Entry **{top['price']:,.0f}**  →  SL **{top['sl']:,.0f}**  →  TP **{top['tp1']:,.0f}**\n"
            f"R:R **1:{top['rr']}**  ·  {' · '.join(top['reasons'][:3])}"
        ), inline=False)
    else:
        e.description += "\n\nTidak ada saham yang lolos filter swing saat ini."

    e.set_footer(text=f"Edukatif, bukan saran investasi  ·  {random.choice(TIPS)}")
    return e


# ══════════════════════════════════════════════════════════════════════════════
# JOURNAL
# ══════════════════════════════════════════════════════════════════════════════
async def log_signal_to_journal(r, client):
    """Insert ke SQLite + post ke Discord journal channel."""
    row_id = journal_insert_signal(r)
    if row_id is None:
        return

    if JOURNAL_CHANNEL_ID == 0:
        return

    ch = client.get_channel(JOURNAL_CHANNEL_ID)
    if ch is None:
        print(f"[JOURNAL] Channel {JOURNAL_CHANNEL_ID} not found")
        return

    _je_lo = r.get("best_entry", r["price"])
    _je_hi = r.get("best_entry_hi", _je_lo)
    if _je_lo != _je_hi:
        _entry_str = f"Rp {_je_lo:,.0f} (ideal) | maks Rp {_je_hi:,.0f}"
    else:
        _entry_str = f"Rp {_je_lo:,.0f}"
    e = discord.Embed(
        title=f"\U0001f4dd #{row_id} · {r['code']} · {r['signal']}",
        description=(
            f"Entry Ideal: {_entry_str} · "
            f"SL: Rp {r.get('sl', 0):,.0f} · "
            f"TP1: Rp {r.get('tp1', 0):,.0f} · "
            f"TP2: Rp {r.get('tp2', 0):,.0f}\n"
            f"R:R 1:{r.get('rr', 0)} · "
            f"Score: {r.get('score', 0)}% · "
            f"Confluence: {r.get('confluence', 0)}/12\n"
            f"Regime: {_get_cached_regime()}\n"
            f"⏳ Outcome: pending"
        ),
        color=0x95a5a6,
        timestamp=datetime.now(),
    )
    e.set_footer(text=f"Signal #{row_id} · Journal")

    try:
        msg = await ch.send(embed=e)
        conn = open_db(JOURNAL_DB_PATH, row_factory=None)
        c = conn.cursor()
        c.execute("UPDATE signals SET discord_message_id = ? WHERE id = ?",
                  (str(msg.id), row_id))
        conn.commit()
        conn.close()
    except Exception as ex:
        print(f"[JOURNAL] Failed to post: {ex}")


def _build_outcome_embed(row, result):
    """Build embed dengan outcome result untuk edit message journal."""
    outcome = result["outcome"]
    emoji = {"tp1_hit": "✅", "tp2_hit": "✅✅", "tp3_hit": "\U0001f3af",
             "sl_hit": "❌", "expired": "⌛"}.get(outcome, "❓")
    color = {"tp3_hit": 0x00c853, "tp2_hit": 0x00c853,
             "tp1_hit": 0x8bc34a, "sl_hit": 0xf44336,
             "expired": 0x95a5a6}.get(outcome, 0x95a5a6)

    pnl = result["pnl_pct"]
    pnl_str = f"{'+' if pnl >= 0 else ''}{pnl:.2f}%"

    e = discord.Embed(
        title=f"\U0001f4dd #{row['id']} · {row['code']} · {row['signal']} · {emoji}",
        description=(
            f"Entry: Rp {row['entry_price']:,.0f} → "
            f"Exit: Rp {result['outcome_price']:,.0f} ({pnl_str})\n"
            f"SL: Rp {row['sl']:,.0f} · TP1: Rp {row['tp1']:,.0f}\n"
            f"Outcome: **{outcome}** setelah {result['days_to_outcome']} hari\n"
            f"Score: {row['pct_score']}% · Confluence: {row['confluence']}/12\n"
            f"Regime: {row['regime']}"
        ),
        color=color,
        timestamp=datetime.now(),
    )
    e.set_footer(text=f"Signal #{row['id']} · Evaluated")
    return e


async def evaluate_pending_signals(client):
    """Evaluasi semua sinyal pending, update DB + Discord."""
    conn = open_db(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM signals WHERE outcome IS NULL")
    pending = c.fetchall()

    updated_count = 0
    for row in pending:
        try:
            df = get_df(row["code"], period="1mo", interval="1d")
            if df is None or len(df) < 2:
                continue
            sig_date = datetime.fromisoformat(row["timestamp"]).date()
            df_post = df[df.index.date > sig_date]
            if len(df_post) == 0:
                continue

            result = journal_evaluate_outcome(dict(row), df_post)
            if result is None:
                continue

            c2 = conn.cursor()
            c2.execute("""
                UPDATE signals
                SET outcome = ?, outcome_price = ?, outcome_date = ?,
                    pnl_pct = ?, days_to_outcome = ?
                WHERE id = ?
            """, (result["outcome"], result["outcome_price"],
                  result["outcome_date"], result["pnl_pct"],
                  result["days_to_outcome"], row["id"]))
            conn.commit()
            updated_count += 1

            if row["discord_message_id"] and JOURNAL_CHANNEL_ID != 0:
                ch = client.get_channel(JOURNAL_CHANNEL_ID)
                if ch:
                    try:
                        msg = await ch.fetch_message(int(row["discord_message_id"]))
                        new_embed = _build_outcome_embed(dict(row), result)
                        await msg.edit(embed=new_embed)
                    except Exception as ex:
                        print(f"[JOURNAL] Edit failed for {row['id']}: {ex}")
                    await asyncio.sleep(0.5)
        except Exception as ex:
            print(f"[JOURNAL] Eval error for {row['id']}: {ex}")

    conn.close()
    print(f"[JOURNAL] Evaluated {updated_count}/{len(pending)} signals")


# ══════════════════════════════════════════════════════════════════════════════
# SIGNAL EMBEDS
# ══════════════════════════════════════════════════════════════════════════════
def signal_embed(r):
    """Concise decision-ready swing signal embed."""
    s = r["signal"]
    c = (0x00e676 if "STRONG BUY" in s else 0x43aa2a if "BUY" in s
         else 0xff1744 if "STRONG SELL" in s else 0xd163a7 if "SELL" in s else 0xe8af34)
    now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    setup = r.get("swing_setup")
    sb = r.get("swing_build")
    _chg = r.get("price_chg", 0)
    _chg_pct = r.get("price_chg_pct", 0)
    _chg_icon = "▲ +" if _chg > 0 else "▼ " if _chg < 0 else "─ "

    _tp = r.get("trend_profile") or {}
    _ti = r.get("trendiness") or {}
    _ff = r.get("foreign_flow_label") or "N/A"
    _rs = r.get("relative_strength") or {}
    _ara = r.get("ara_arb") or {}
    _liq = r.get("liquidity_grade") or "N/A"

    def _trend_context_field():
        """Build combined Trend Profile + IDX Context field value."""
        lines = []
        if _tp.get("state") and _tp["state"] != "UNKNOWN":
            _state_icon = "🟢" if "UPTREND" in _tp["state"] else "🔴" if "DOWNTREND" in _tp["state"] else "🟡"
            _state_lbl = _tp.get("label", _tp["state"].replace("_", " ").title())
            _t_score = _ti.get("score", 50)
            _t_lbl = _ti.get("label", "MIXED")
            _t_icon = "✅" if _t_lbl == "TRENDY" else "⚠️" if _t_lbl == "MIXED" else "❌"
            _diags = []
            if _tp.get("slope_pct") is not None:
                _diags.append(f"slope {_tp['slope_pct']:+.1f}%")
            if _tp.get("hh_count") is not None:
                _diags.append(f"HH/HL {_tp['hh_count']}/{_tp.get('hl_count', 0)}")
            _diag_str = "  ·  " + "  ·  ".join(_diags) if _diags else ""
            lines.append(f"{_state_icon} **{_state_lbl}**{_diag_str}")
            lines.append(f"{_t_icon} Trendiness {_t_score}/100 ({_t_lbl})")
        _rs_diff = _rs.get("rs_diff")
        if _rs.get("sector"):
            _rs_str = f"{_rs['sector'].title()}  {_rs.get('label', '')}"
            if _rs_diff is not None:
                _rs_str += f"  ({_rs_diff:+.1f}%)"
        else:
            _rs_str = ""
        _ara_str = _ara.get("note") or "ARA/ARB: aman"
        ctx_parts = [f"Dana: {_ff}"]
        if _rs_str:
            ctx_parts.append(_rs_str)
        ctx_parts.append(_ara_str)
        ctx_parts.append(f"Likuiditas: {_liq}")
        ctx_parts = [p for p in ctx_parts if p]
        lines.append("  ·  ".join(ctx_parts[:2]))
        if len(ctx_parts) > 2:
            lines.append("  ·  ".join(ctx_parts[2:]))
        return "\n".join(lines)

    if setup and sb:
        _ct = setup.get("counter_trend") or bool(r.get("counter_trend_warnings"))
        _hold = setup.get("holding_days", (0, 0))
        _hold_str = f"{_hold[0]}–{_hold[1]}" if isinstance(_hold, (tuple, list)) else str(_hold)
        _title = f"{'⚠️ ' if _ct else ''}📊 {setup['setup_name']} — {r['code']}"

        e = discord.Embed(
            title=_title,
            description=(
                f"Rp **{r['price']:,.0f}**  {_chg_icon}{abs(_chg):,.0f}  ({_chg_pct:+.2f}%)\n"
                f"**{s}**  ·  Q {setup['quality']}/100  ·  Hold {_hold_str} hari"
                + (f"\n*⚠️ Counter-trend — kurangi size, SL ketat*" if _ct else "")
            ),
            color=c, timestamp=datetime.now())

        sltp = sb["sltp"]
        size = sb["size"]
        bull = setup["direction"] == "bullish"
        ez_lo = setup.get("entry_zone_lo", r["price"])
        ez_hi = setup.get("entry_zone_hi", r["price"])
        entry_str = (f"Rp {ez_lo:,.0f} – {ez_hi:,.0f}" if ez_lo != ez_hi
                     else f"Rp {ez_lo:,.0f}")
        sl_pct = abs(r["price"] - sltp["sl"]) / r["price"] * 100
        tp1_pct = abs(sltp["tp1"] - r["price"]) / r["price"] * 100
        tp2_pct = abs(sltp["tp2"] - r["price"]) / r["price"] * 100
        sign_tp = "+" if bull else "-"
        sign_sl = "-" if bull else "+"

        e.add_field(name="🎯 Entry Plan", value=(
            f"🔵 **Entry:** {entry_str}\n"
            f"🛑 **SL:**    Rp {sltp['sl']:,.0f}  ({sign_sl}{sl_pct:.1f}%)  _{sltp['sl_reason']}_\n"
            f"✅ **TP1:**   Rp {sltp['tp1']:,.0f}  ({sign_tp}{tp1_pct:.1f}%)  _{sltp['tp1_reason']}_\n"
            f"✅ **TP2:**   Rp {sltp['tp2']:,.0f}  ({sign_tp}{tp2_pct:.1f}%)  _{sltp['tp2_reason']}_\n"
            f"⚖️ **R:R:**   1 : {sltp['rr']}"),
            inline=False)

        check = setup.get("checklist", [])
        if check:
            passed = sum(1 for item in check if (item[1] if isinstance(item, (tuple, list)) else item.get("passed", False)))
            cl_lines = []
            for item in check[:6]:
                if isinstance(item, (tuple, list)):
                    lbl, ok = item[0], item[1]
                    det = item[2] if len(item) > 2 else ""
                else:
                    lbl, ok, det = item.get("label", ""), item.get("passed", False), item.get("detail", "")
                cl_lines.append(f"{'✅' if ok else '⚠️'} {lbl}" + (f" _({det})_" if det else ""))
            e.add_field(
                name=f"📋 Checklist  {passed}/{len(check)}",
                value="\n".join(cl_lines), inline=True)

        _ctx = _trend_context_field()
        if _ctx:
            e.add_field(name="📈 Trend & Konteks", value=_ctx, inline=True)

        if size.get("valid") or size.get("shares", 0) > 0:
            e.add_field(name="💼 Sizing  (risiko 1%)", value=(
                f"**{size['lots']} lot**  ·  {size['shares']:,} lembar  ·  "
                f"Rp {size['size_value']/1e6:.1f} jt  ({size['size_pct']:.1f}%)\n"
                f"Worst-case: Rp {size['risk_amount']/1e3:,.0f} rb  ·  Exit: T+2"),
                inline=False)

    else:
        conf = r.get("confluence", 0)
        rs_val = r.get("risk_score", 50)
        e = discord.Embed(
            title=f"📊 Signal — {r['code']}",
            description=(
                f"Rp **{r['price']:,.0f}**  {_chg_icon}{abs(_chg):,.0f}  ({_chg_pct:+.2f}%)\n"
                f"**{s}**\n"
                f"Skor {score_bar(r['score'])}  ·  Konfluensi {confluence_bar(conf)}\n"
                f"Risk {risk_bar(rs_val)}\n"
                f"*Tidak ada swing setup terdeteksi saat ini*"
            ),
            color=c, timestamp=datetime.now())

        _sig_upper = s.upper()
        if "BUY" in _sig_upper:
            be = r.get("best_entry", r["price"])
            be_hi = r.get("best_entry_hi", be)
            be_reason = r.get("best_entry_reason", "")
            be_str = f"Rp {be:,.0f} – {be_hi:,.0f}" if be != be_hi else f"Rp {be:,.0f}"
            sl_pct = abs(r["price"] - r["sl"]) / r["price"] * 100 if r.get("sl") else 0
            e.add_field(name="🎯 Entry", value=(
                f"🔵 **{be_str}**  _{be_reason}_\n"
                f"🛑 SL: Rp {r['sl']:,.0f}  (-{sl_pct:.1f}%)  "
                f"TP1: Rp {r['tp1']:,.0f}  TP2: Rp {r['tp2']:,.0f}  R:R 1:{r['rr']}"),
                inline=False)
        else:
            _supports = r.get("support", [])
            _price = r["price"]
            _ema20 = r.get("ema20", 0)
            _ns = max([lv for lv in _supports if lv < _price], default=None)
            _wlv = _ns or (round(_ema20, 0) if _ema20 else _price)
            _wreason = ("Support terdekat" if _ns else "EMA20 — area pullback")
            e.add_field(name="👀 Watch Level", value=(
                f"**Rp {_wlv:,.0f}**  _{_wreason}_\n"
                f"*Pantau breakout atau bounce di level ini*"),
                inline=False)

        _ctx = _trend_context_field()
        if _ctx:
            e.add_field(name="📈 Trend & Konteks", value=_ctx, inline=False)

    if r.get("warnings"):
        e.add_field(name="⚠️ Peringatan",
                    value="\n".join([f"• {w}" for w in r["warnings"][:4]]),
                    inline=False)

    e.set_footer(text=f"{now}  ·  🔎 Detail utk breakdown lengkap  ·  Edukatif, bukan saran investasi")
    return e


def signal_detail_embed(r):
    """Verbose indicator breakdown embed — accessible via 🔎 Detail button."""
    s = r["signal"]
    c = (0x00e676 if "STRONG BUY" in s else 0x43aa2a if "BUY" in s
         else 0xff1744 if "STRONG SELL" in s else 0xd163a7 if "SELL" in s else 0xe8af34)
    now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    conf = r.get("confluence", 0)
    rs = r.get("risk_score", 50)
    rl = r.get("risk_level", "Sedang")
    _chg = r.get("price_chg", 0)
    _chg_pct = r.get("price_chg_pct", 0)
    _ld = r.get("last_date", "")
    _adx_warn = "\n⚠️ **ADX < 20 — sideways, sinyal rawan false!**" if r["adx"] < 20 else ""

    e = discord.Embed(
        title=f"🔍 Detail Analysis — {r['code']}",
        description=(
            f"Rp **{r['price']:,.0f}**  "
            f"{'▲ +' if _chg > 0 else '▼ '}{abs(_chg):,.0f}  ({_chg_pct:+.2f}%)"
            f"{f'  ·  {_ld}' if _ld else ''}\n"
            f"**{s}**\n"
            f"Skor {score_bar(r['score'])}\n"
            f"Konfluensi {confluence_bar(conf)}  ·  Risk {risk_bar(rs)}"
            f"{_adx_warn}"
        ),
        color=c, timestamp=datetime.now())

    be = r.get("best_entry", r["price"])
    be_hi = r.get("best_entry_hi", be)
    be_reason = r.get("best_entry_reason", "")
    be_diff = round((be - r["price"]) / r["price"] * 100, 1)
    be_str = (f"**Rp {be:,.0f}** – **{be_hi:,.0f}**" if be != be_hi
              else f"**Rp {be:,.0f}**") + (f"  ({be_diff:+.1f}%)" if be != r["price"] else "")
    _sig_upper = s.upper()
    if "BUY" in _sig_upper:
        e.add_field(name="🎯 Entry", value=f"{be_str}\n_{be_reason}_", inline=False)
    elif "SELL" in _sig_upper:
        e.add_field(name="⚠️ Bounce Level", value=f"{be_str}\n_{be_reason}_", inline=False)
    else:
        e.add_field(name="👀 Watch Level", value=f"{be_str}\n_{be_reason}_\n*Pantau konfirmasi sebelum entry*", inline=False)

    def _a(p, v):
        return "▲" if p > v else "▼"
    e.add_field(name="📐 EMA Stack", value=(
        f"20  **{r['ema20']:,.0f}** {_a(r['price'],r['ema20'])}  "
        f"50  **{r['ema50']:,.0f}** {_a(r['price'],r['ema50'])}\n"
        f"100 **{r['ema100']:,.0f}** {_a(r['price'],r['ema100'])}  "
        f"200 **{r['ema200']:,.0f}** {_a(r['price'],r['ema200'])}\n"
        f"{'🟢 Golden (20>50)' if r['golden20_50'] else '🔴 Death (20<50)'}  ·  "
        f"{r['ema_bull']}/4 bull  ·  "
        f"{'✅ >EMA200' if r['above_ema200'] else '⚠️ <EMA200'}"
    ), inline=True)

    _rsi_lbl = "⚠️ OB" if r['rsi'] > 70 else "✅ OS" if r['rsi'] < 30 else ""
    e.add_field(name="⚡ Momentum", value=(
        f"RSI  **{r['rsi']}** {_rsi_lbl}\n"
        f"StochRSI K/D  **{r['srsi_k']}/{r['srsi_d']}** "
        f"{'🟢' if r['srsi_k']<20 else '🔴' if r['srsi_k']>80 else ''}\n"
        f"MACD  **{r['macd']:+.2f}**  Hist **{r['macd_hist']:+.2f}** "
        f"{'📈' if r['macd_hist']>0 else '📉'}\n"
        f"MFI  **{r['mfi']}**  CMF  **{r['cmf']:+.3f}**"
    ), inline=True)

    _pdi = r['pdi']; _ndi = r['ndi']
    _atrp = r.get('atr_pctile', 50)
    _atr_cat = "🔥 Tinggi" if _atrp >= 70 else "📊 Normal" if _atrp >= 30 else "💤 Rendah"
    _bbp = r['bb_pos']
    _bb_lbl = "dekat upper ⚠️" if _bbp >= 80 else "dekat lower ✅" if _bbp <= 20 else "tengah"
    _di_lbl = "🟢 bull dom." if _pdi > _ndi else "🔴 bear dom." if _ndi > _pdi else "⚪ seimbang"
    e.add_field(name="📉 Volatilitas & ADX", value=(
        f"ADX  **{r['adx']}** {'🟢' if r['adx']>25 else '🟡' if r['adx']>18 else '🔴'}\n"
        f"+DI /**-DI  {_pdi:.1f}/{_ndi:.1f}**  {_di_lbl}\n"
        f"ATR  **{r['atr']:,.0f}**  {_atr_cat} (P{_atrp:.0f})\n"
        f"BB pos  **{_bbp}%** {_bb_lbl}  ·  Width {r.get('bb_width',0):.1f}% ({r.get('vol_regime','N/A')})"
    ), inline=True)

    ichi = r.get("ichi") or {}
    ichi_status = ("Di atas Cloud 🟢" if ichi.get("above_cloud") else
                   "Di dalam Cloud 🟡" if ichi.get("in_cloud") else
                   "Di bawah Cloud 🔴" if ichi.get("above_cloud") is False else "N/A")
    e.add_field(name="🔮 ST / PSAR / Ichi", value=(
        f"ST  {'🟢 BULL' if r['st_bull'] else '🔴 BEAR'}  Rp {r['st_line']:,.0f}\n"
        f"PSAR  {'🟢 Bull' if r['psar_bull'] else '🔴 Bear'}  Rp {r['psar']:,.0f}\n"
        f"Ichi  {ichi_status}\n"
        f"Tenkan **{ichi.get('tenkan','N/A')}**  Kijun **{ichi.get('kijun','N/A')}**"
    ), inline=True)

    _pvt = r.get("pivot") or {}
    _dp = _pvt.get("daily") or {}
    _wp = _pvt.get("weekly")
    if _dp:
        _pzone = _pvt.get("zone", "N/A")
        pvt_val = (
            f"`{_pzone}`\n"
            f"**Daily** R1 {_dp['r1']:,.0f}  PP **{_dp['pp']:,.0f}**  S1 {_dp['s1']:,.0f}\n"
            f"R2 {_dp['r2']:,.0f}  R3 {_dp['r3']:,.0f}  S2 {_dp['s2']:,.0f}  S3 {_dp['s3']:,.0f}"
        )
        if _wp:
            pvt_val += f"\n**Weekly** R1 {_wp['r1']:,.0f}  PP **{_wp['pp']:,.0f}**  S1 {_wp['s1']:,.0f}"
        e.add_field(name="📍 Pivot Points", value=pvt_val, inline=False)

    vl = "🔥 Tinggi" if r['vol_ratio'] > 1.5 else "📉 Rendah" if r['vol_ratio'] < 0.7 else "📊 Normal"
    e.add_field(name="📊 Volume", value=(
        f"{vl}  **{r['vol_ratio']}x** rata-20\n"
        f"OBV  **{r['obv_trend']}** {'✅' if r['obv_confirm'] else '⚠️'}\n"
        f"Likuiditas  {r.get('liquidity_grade','N/A')}  (Rp {r.get('avg_turnover',0)/1e9:.1f}M/hari)"
    ), inline=True)

    _mf1 = r.get("mf_1d", 0); _mf5 = r.get("mf_5d", 0); _mf20 = r.get("mf_20d", 0)
    _mfs = r.get("mf_streak", 0)
    _flow = ("✅ Akumulasi" if _mf5 > 0 and _mf20 > 0 else
             "⚠️ Distribusi" if _mf5 < 0 and _mf20 < 0 else
             "🔄 Reversal In" if _mf5 > 0 else
             "🔄 Reversal Out" if _mf5 < 0 else "⚪ Netral")
    _ic = lambda v: "🟢" if v > 0 else "🔴" if v < 0 else "⚪"
    e.add_field(name="💰 Arus Dana", value=(
        f"1D  {_ic(_mf1)} {_fmt_rupiah_short(_mf1)}  "
        f"5D  {_ic(_mf5)} {_fmt_rupiah_short(_mf5)}  "
        f"20D {_ic(_mf20)} {_fmt_rupiah_short(_mf20)}\n"
        f"{_flow}  ·  Streak {abs(_mfs)}d {'📈' if _mfs>0 else '📉' if _mfs<0 else ''}"
    ), inline=True)

    sl_m = r.get("sl_method", "ATR")
    tp3_str = f"  TP3  **{r['tp3']:,.0f}**" if r.get("tp3") else ""
    e.add_field(name="🎯 Target", value=(
        f"TP1  **{r['tp1']:,.0f}**  (+{round((r['tp1']-r['price'])/r['price']*100,1)}%)\n"
        f"TP2  **{r['tp2']:,.0f}**  (+{round((r['tp2']-r['price'])/r['price']*100,1)}%)"
        f"{tp3_str}\n"
        f"SL   **{r['sl']:,.0f}**  (-{round((r['price']-r['sl'])/r['price']*100,1)}%)  [{sl_m}]\n"
        f"R:R  **1 : {r['rr']}**"
    ), inline=True)
    e.add_field(name="🛡️ Trailing SL", value=(
        f"Konservatif  **{r['trail_konservatif']:,.0f}**\n"
        f"Normal       **{r['trail_normal']:,.0f}**\n"
        f"Agresif      **{r['trail_agresif']:,.0f}**"
    ), inline=True)

    mtf_data = r.get("mtf_data", {})
    if mtf_data:
        mtf_lines = []
        for tf, d in mtf_data.items():
            tf_icon = "🟢" if d["bull"] >= 2 else "🔴" if d["bull"] == 0 else "🟡"
            mtf_lines.append(f"{tf_icon} **{tf}**  {d['bull']}/3 bull  RSI {d['rsi']}  {'📈' if d['macd_pos'] else '📉'}")
        mtf_bonus = r.get("mtf_penalty", 0)
        mtf_status = "✅ Selaras" if mtf_bonus > 0 else "⚠️ Berlawanan" if mtf_bonus < 0 else "🟡 Netral"
        mtf_lines.append(f"Alignment: **{mtf_status}**  (adj {mtf_bonus:+.2f})")
        e.add_field(name="🕐 MTF", value="\n".join(mtf_lines), inline=False)

    candle_lines = []
    if r.get("candle_confirm_label"):
        candle_lines.append(r["candle_confirm_label"])
    if r.get("candles"):
        candle_lines.extend(r["candles"][:2])
    if r.get("divergence"):
        candle_lines.append(f"⚡ {r['divergence']}")
    if candle_lines:
        e.add_field(name="🕯️ Candle & Divergence", value="\n".join(f"• {l}" for l in candle_lines), inline=False)

    risk_factors = r.get("risk_factors", [])
    if risk_factors:
        e.add_field(name=f"🚨 Faktor Risiko  {rl}  ({rs}/100)",
                    value="\n".join(f"• {rf}" for rf in risk_factors[:5]), inline=False)

    if r.get("warnings"):
        e.add_field(name="⚠️ Peringatan",
                    value="\n".join(f"• {w}" for w in r["warnings"][:4]), inline=False)

    _cb = r.get("confluence_breakdown") or []
    if _cb:
        _cb_lines = [f"{'✅' if passed else '❌'} {label}" for label, passed in _cb]
        e.add_field(name=f"📋 Confluence  {conf}/12",
                    value="\n".join(_cb_lines), inline=False)

    e.set_footer(text=f"{now}  ·  {random.choice(TIPS)}")
    return e


def sr_embed(r):
    now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"📐 S/R — {r['code']}",
        description=(
            f"Rp **{r['price']:,.0f}**  ·  {r['zona']}\n"
            f"Posisi **{r['price_pct']}%** dari 52W Low"
        ),
        color=0x4f98a3, timestamp=datetime.now())

    if r["resist"]:
        e.add_field(name="🔴 Resistance", inline=True, value="\n".join(
            f"**{rv:,.0f}**  (+{round((rv-r['price'])/r['price']*100,1)}%)"
            + (" ◄" if rv == r["nr"] else "")
            for rv in r["resist"]))
    if r["support"]:
        e.add_field(name="🟢 Support", inline=True, value="\n".join(
            f"**{sv:,.0f}**  (-{round((r['price']-sv)/r['price']*100,1)}%)"
            + (" ◄" if sv == r["ns"] else "")
            for sv in r["support"]))

    rng = r["h52"] - r["l52"]
    rp = round((r["price"] - r["l52"]) / rng * 100, 1) if rng else 0
    e.add_field(name="📅 52-Week Range", inline=False,
                value=f"**{r['l52']:,.0f}** `{_bar(rp)}` **{r['h52']:,.0f}**  ·  {rp}% dari Low")
    e.set_footer(text=f"{now}  ·  Edukatif")
    return e


# ══════════════════════════════════════════════════════════════════════════════
# FUNDAMENTAL EMBED
# ══════════════════════════════════════════════════════════════════════════════
def fundamental_embed(r, fa):
    now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    mcap_str = _rp_b(r["market_cap"]) if r.get("market_cap") else "N/A"
    color = (0x00c853 if fa["score"] >= 70 else 0x8bc34a if fa["score"] >= 55 else
             0xffc107 if fa["score"] >= 40 else 0xff9800 if fa["score"] >= 25 else 0xf44336)

    e = discord.Embed(
        title=f"🔬 Analisis Fundamental — {r['code']}",
        description=(
            f"**{r['name']}**\n"
            f"📌 Sektor: {r['sector']} | Industri: {r['industry']}\n"
            f"💰 Harga: **{_rp(r['price'])}** | Market Cap: **{mcap_str}**"
        ),
        color=color, timestamp=datetime.now())

    e.add_field(name="📊 Valuasi",
        value=(
            f"• P/E (TTM):      **{_x(r.get('pe'))}**\n"
            f"• Forward P/E:    **{_x(r.get('forward_pe'))}**\n"
            f"• P/B:            **{_x(r.get('pb'))}**\n"
            f"• P/S:            **{_x(r.get('ps'))}**\n"
            f"• EV/EBITDA:      **{_x(r.get('ev_ebitda'))}**\n"
            f"• PEG Ratio:      **{_x(r.get('peg'))}**"
        ), inline=True)

    gn = r.get("graham")
    gm = fa.get("graham_margin")
    if gn:
        gn_status = ("🟢 Di bawah Graham Number (MoS {:.1f}%)".format(gm) if gm and gm > 0
                     else "🔴 Di atas Graham Number ({:.1f}% overpriced)".format(abs(gm)) if gm
                     else "⚪ N/A")
        e.add_field(name="🏆 Graham Number",
            value=(
                f"• EPS:            **{_rp(r.get('eps'))}**\n"
                f"• Book Value/shr: **{_rp(r.get('bvps'))}**\n"
                f"• Graham Number:  **{_rp(gn)}**\n"
                f"• Harga saat ini: **{_rp(r['price'])}**\n"
                f"• Status: {gn_status}"
            ), inline=True)
    else:
        e.add_field(name="🏆 Graham Number",
            value="⚪ Data EPS/Book Value tidak tersedia", inline=True)

    e.add_field(name="📈 Profitabilitas",
        value=(
            f"• ROE:            **{_pct(r.get('roe'))}**\n"
            f"• ROA:            **{_pct(r.get('roa'))}**\n"
            f"• Net Margin:     **{_pct(r.get('net_margin'))}**\n"
            f"• Gross Margin:   **{_pct(r.get('gross_margin'))}**\n"
            f"• EBITDA Margin:  **{_pct(r.get('ebitda_margin'))}**"
        ), inline=True)

    de = r.get("de_ratio")
    de_str = f"{de:.1f}" if de is not None else "N/A"
    e.add_field(name="🏦 Kesehatan Keuangan",
        value=(
            f"• Debt/Equity:    **{de_str}**\n"
            f"• Current Ratio:  **{_x(r.get('current_ratio'))}**\n"
            f"• Quick Ratio:    **{_x(r.get('quick_ratio'))}**\n"
            f"• Total Utang:    **{_rp_b(r.get('total_debt'))}**"
        ), inline=True)

    e.add_field(name="🚀 Pertumbuhan (YoY)",
        value=(
            f"• Revenue Growth: **{_pct(r.get('rev_growth'))}**\n"
            f"• EPS Growth:     **{_pct(r.get('eps_growth'))}**\n"
            f"• EPS (TTM):      **{_rp(r.get('eps'))}**\n"
            f"• Forward EPS:    **{_rp(r.get('forward_eps'))}**"
        ), inline=True)

    dy = r.get("div_yield"); pr = r.get("payout_ratio")
    e.add_field(name="💰 Dividen",
        value=(
            f"• Dividend Yield: **{_pct(dy) if dy else 'Tidak ada dividen'}**\n"
            f"• Payout Ratio:   **{_pct(pr) if pr else 'N/A'}**"
        ), inline=True)

    h52 = r.get("high52"); l52 = r.get("low52"); p = r.get("price")
    if h52 and l52 and p:
        rng = h52 - l52
        pos = round((p - l52) / rng * 100, 1) if rng else 0
        bf = int(pos / 10); bar = "█" * bf + "░" * (10 - bf)
        e.add_field(name="📉 52-Week Range",
            value=f"Low: **{_rp(l52)}** [{bar}] High: **{_rp(h52)}**\nPosisi: **{pos}%** dari 52W Low",
            inline=False)

    d = fa["details"]
    e.add_field(name="🎯 Skor Fundamental",
        value=(
            f"{score_bar(fa['score'])}\n"
            f"Valuasi   {d['valuation']}/30  ·  Profit  {d['profitability']}/25\n"
            f"Kesehatan {d['health']}/25  ·  Growth  {d['growth']}/20"
        ), inline=True)
    e.add_field(name="📝 Kesimpulan",
        value=fa["verdict"], inline=True)

    e.set_footer(text=f"{now}  ·  Bukan rekomendasi investasi. DYOR!")
    return e


async def build_weekly_brief():
    """Scan seluruh watchlist untuk fundamental undervalued — Senin pagi."""
    now = datetime.now(WIB)
    date_str = now.strftime("%A, %d %B %Y")
    results = []
    for code in WATCHLIST_FLAT:
        r = await asyncio.to_thread(get_fundamental, code)
        if r:
            fa = analyze_fundamental(r)
            results.append((r, fa))
    results.sort(key=lambda x: x[1]["score"], reverse=True)

    e = discord.Embed(
        title=f"📅 WEEKLY FUNDAMENTAL BRIEF — {date_str}",
        description="Ringkasan saham paling menarik secara fundamental dari watchlist minggu ini",
        color=0x4f98a3, timestamp=datetime.now())

    undervalued = [(r, fa) for r, fa in results if fa["score"] >= 55][:8]
    overvalued = [(r, fa) for r, fa in results if fa["score"] < 40][:5]

    if undervalued:
        lines = []
        for r, fa in undervalued:
            gm = fa.get("graham_margin")
            gm_str = f" | MoS {gm:.0f}%" if gm and gm > 0 else ""
            lines.append(
                f"`{r['code']}` — {fa['verdict'].split(' ')[0]} **{fa['score']}pts** | "
                f"P/E {_x(r.get('pe'))} | P/B {_x(r.get('pb'))} | ROE {_pct(r.get('roe'))}{gm_str}"
            )
        e.add_field(name=f"🟢 Undervalued / Cukup Murah ({len(undervalued)})",
            value="\n".join(lines), inline=False)

    if overvalued:
        lines = [
            f"`{r['code']}` — {fa['verdict'].split(' ')[0]} **{fa['score']}pts** | P/E {_x(r.get('pe'))} | P/B {_x(r.get('pb'))}"
            for r, fa in overvalued
        ]
        e.add_field(name=f"🔴 Overvalued / Mahal ({len(overvalued)})",
            value="\n".join(lines), inline=False)

    e.add_field(name="💡 Tips",
        value="Gunakan `!fa [KODE]` untuk analisa fundamental lengkap\n`!fascan` untuk scan lengkap dengan filter",
        inline=False)
    e.set_footer(text=f"Orion Alpha v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e


# ══════════════════════════════════════════════════════════════════════════════
# MARKET BRIEF
# ══════════════════════════════════════════════════════════════════════════════
async def build_morning_brief():
    now = datetime.now(WIB)
    date_str = now.strftime("%A, %d %B %Y")
    macro = await asyncio.to_thread(get_macro)

    def mfmt(k, prefix="", suffix="", decimals=2):
        d = macro.get(k)
        if d is None:
            return "N/A"
        a = "▲" if d['change'] >= 0 else "▼"
        return f"{prefix}{d['price']:,.{decimals}f}{suffix}  {a} {abs(d['pct']):.2f}%"

    e = discord.Embed(
        title=f"🌅 MARKET BRIEF PAGI — {date_str}",
        description="Ringkasan pasar sebelum sesi pembukaan BEI",
        color=0x4f98a3, timestamp=datetime.now())

    ih = macro.get("IHSG")
    if ih:
        a = "▲" if ih['change'] >= 0 else "▼"
        sent = "🟢 Bullish" if ih['change'] >= 0 else "🔴 Bearish"
        e.add_field(name="🇮🇩 IHSG",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)\nSentimen: {sent}",
            inline=False)

    _reg_data = await asyncio.to_thread(_get_cached_regime_data)
    _eido = (_reg_data or {}).get("eido")
    if _eido:
        _p1 = _eido.get("pct_1d") or 0.0
        _icon = "🟢" if _p1 > 0 else "🔴" if _p1 < 0 else "⚪"
        _hint_lines = [
            f"**${_eido['price']:.2f}**  {_icon} **{_p1:+.2f}%** overnight",
            f"_Close NYSE {_eido['last_date_nyt']} ≈ {_eido['wib_close_date']} 04:00 WIB_",
        ]
        _flags = (_reg_data or {}).get("eido_flags") or []
        for _f in _flags:
            _hint_lines.append(_f)
        if not _flags:
            _hint_lines.append("_Pergerakan masih dalam range normal — tidak ada flag overnight._")
        e.add_field(name="🌎 Sentimen Asing (EIDO — leading indicator)",
            value="\n".join(_hint_lines), inline=False)

    e.add_field(name="💱 Data Makro",
        value=(f"• USD/IDR: **{mfmt('USDIDR','Rp ','/USD',0)}**\n"
               f"• Brent Oil: **{mfmt('OIL','$','/bbl')}**\n"
               f"• Gold: **{mfmt('GOLD','$','/oz',1)}**"),
        inline=True)

    QUICK_SCAN = ["BBCA", "BBRI", "TLKM", "ASII", "ARCI", "BREN", "UNTR", "BMRI", "EMAS", "GOTO"]
    picks = []
    for code in QUICK_SCAN:
        r = await asyncio.to_thread(generate_signal, code)
        if r and "BUY" in r["signal"]:
            picks.append(r)
    picks.sort(key=lambda x: x["score"], reverse=True)
    if picks:
        e.add_field(name="🎯 Top Pick Pagi Ini",
            value="\n".join([f"{i+1}. `{r['code']}` — {r['signal']} (Skor {r['score']}%)"
                             for i, r in enumerate(picks[:5])]),
            inline=True)

    e.add_field(name="📅 Jadwal Market",
        value="• 09:00 WIB — Sesi 1 Dibuka\n• 12:00–13:30 WIB — Istirahat\n• 13:30 WIB — Sesi 2 Dibuka\n• 15:50 WIB — Pre-closing\n• 16:00 WIB — Penutupan",
        inline=False)
    global_news, id_news = await asyncio.gather(
        asyncio.to_thread(get_global_news, 5),
        asyncio.to_thread(get_indonesia_news, 5),
    )
    e.add_field(name="🌐 News Pasar Global", value=fmt_news(global_news), inline=False)
    e.add_field(name="🇮🇩 News Pasar Modal Indonesia", value=fmt_news(id_news), inline=False)

    e.add_field(name="",
        value=f"⚡ Gunakan `!signal [KODE]` untuk analisa lengkap\n🔍 `!scan` untuk scan seluruh watchlist\n📰 `!news [KODE]` untuk berita emiten",
        inline=False)
    e.set_footer(text=f"Orion Alpha v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e


async def build_midday_brief():
    now = datetime.now(WIB)
    date_str = now.strftime("%A, %d %B %Y")
    ih = await asyncio.to_thread(get_price, "^JKSE")
    e = discord.Embed(title=f"🌤 RINGKASAN SESI PAGI — {date_str}",
        description="Update tengah hari — persiapan sesi 2",
        color=0xe8af34, timestamp=datetime.now())
    if ih:
        a = "▲" if ih['change'] >= 0 else "▼"
        e.add_field(name="🇮🇩 IHSG Terkini",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)", inline=False)
    e.add_field(name="💡 Strategi Sesi 2",
        value=("• Perhatikan saham dengan volume tiba-tiba naik\n"
               "• Waspadai reversal di saham yang sudah naik >5% sejak pagi\n"
               "• Gunakan `!scan` untuk cek sinyal terbaru"), inline=False)
    e.set_footer(text=f"Orion Alpha v2.0.6 • {now.strftime('%H:%M WIB')}")
    return e


async def build_closing_brief():
    now = datetime.now(WIB)
    date_str = now.strftime("%A, %d %B %Y")
    ih = await asyncio.to_thread(get_price, "^JKSE")
    macro = await asyncio.to_thread(get_macro)
    CLOSE_SCAN = ["BBCA", "BBRI", "TLKM", "ASII", "ARCI", "BREN", "UNTR", "EMAS", "AADI", "PTBA"]
    results = []
    for code in CLOSE_SCAN:
        r = await asyncio.to_thread(generate_signal, code)
        if r:
            results.append(r)
    buys = sorted([r for r in results if "BUY" in r["signal"]], key=lambda x: x["score"], reverse=True)
    e = discord.Embed(title=f"🌆 CLOSING BRIEF — {date_str}",
        description="Ringkasan akhir perdagangan hari ini",
        color=0x4f98a3, timestamp=datetime.now())
    if ih:
        a = "▲" if ih['change'] >= 0 else "▼"
        e.add_field(name="🇮🇩 IHSG Penutupan",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)", inline=False)
    if buys:
        e.add_field(name="🎯 Watchlist Besok",
            value="\n".join([f"{i+1}. `{r['code']}` — {r['signal']} | Skor {r['score']}% | SL Rp {r['sl']:,.0f}"
                             for i, r in enumerate(buys[:5])]),
            inline=False)
    g = macro.get("GOLD"); usd = macro.get("USDIDR")
    macro_txt = []
    if g:
        macro_txt.append(f"🥇 Gold: **${g['price']:,.1f}** ({g['pct']:+.2f}%)")
    if usd:
        macro_txt.append(f"💵 USD/IDR: **{usd['price']:,.0f}** ({usd['pct']:+.2f}%)")
    if macro_txt:
        e.add_field(name="🌏 Update Makro", value="\n".join(macro_txt), inline=False)

    global_news, id_news = await asyncio.gather(
        asyncio.to_thread(get_global_news, 5),
        asyncio.to_thread(get_indonesia_news, 5),
    )
    e.add_field(name="🌐 News Pasar Global", value=fmt_news(global_news), inline=False)
    e.add_field(name="🇮🇩 News Pasar Modal Indonesia", value=fmt_news(id_news), inline=False)

    top_codes = [r["code"] for r in buys[:3]]
    for code in top_codes:
        emiten_news = await asyncio.to_thread(get_emiten_news, code, 3)
        if emiten_news:
            e.add_field(name=f"📋 News {code}", value=fmt_news(emiten_news), inline=False)

    e.add_field(name="💡 Reminder",
        value="Pasar besok buka 09:00 WIB\nGunakan `!signal [KODE]` sebelum entry\n⚠️ Selalu pasang Stop Loss!",
        inline=False)
    e.set_footer(text=f"Orion Alpha v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e


# ══════════════════════════════════════════════════════════════════════════════
# EDU EMBEDS
# ══════════════════════════════════════════════════════════════════════════════
def edu_topic_embed(key: str):
    t = EDU_TOPICS[key]
    e = discord.Embed(
        title=f"{t['emoji']} {t['judul']}",
        description=f"**Kategori:** {t['kategori']}\n\n{t['deskripsi']}",
        color=t["color"], timestamp=datetime.now())
    poin_str = "\n".join([f"• {p}" for p in t["poin"]])
    e.add_field(name="📌 Poin Utama", value=poin_str, inline=False)
    if t.get("contoh"):
        e.add_field(name="📘 Contoh", value=t["contoh"], inline=False)
    if t.get("terkait"):
        e.add_field(name="🔗 Topik Terkait",
            value=" ".join([f"`!edu {k}`" for k in t["terkait"]]), inline=False)
    e.set_footer(text="Orion Alpha — Edukasi Saham | !kamus [istilah] | !edu [topik]")
    return e


def daily_tip_embed(weekday: int):
    tips = DAILY_TIPS.get(weekday, DAILY_TIPS[4])
    week_num = datetime.now(WIB).isocalendar()[1]
    title, body = tips[week_num % len(tips)]
    date_str = datetime.now(WIB).strftime("%A, %d %B %Y")
    colors = {0: 0xef5350, 1: 0x66bb6a, 2: 0x4f98a3, 3: 0x7c4dff, 4: 0xffa726}
    e = discord.Embed(
        title=f"☀️ Tip Pagi — {date_str}",
        description=f"**{title}**\n\n{body}",
        color=colors.get(weekday, 0x4f98a3), timestamp=datetime.now())
    e.add_field(name="", value=(
        "📚 Pelajari lebih lanjut: `!edu [topik]`\n"
        "📖 Cari istilah: `!kamus [istilah]`\n"
        "📚 Belajar lebih: `!edu [topik]`"), inline=False)
    e.set_footer(text=f"Orion Alpha — Edukasi Saham | {datetime.now(WIB).strftime('%H:%M WIB')}")
    return e


async def build_weekly_lesson():
    """Lesson mingguan — topik berputar setiap minggu."""
    keys = list(EDU_TOPICS.keys())
    week_num = datetime.now(WIB).isocalendar()[1]
    key = keys[week_num % len(keys)]
    date_str = datetime.now(WIB).strftime("%A, %d %B %Y")
    t = EDU_TOPICS[key]
    e = discord.Embed(
        title=f"📅 Weekly Lesson — {date_str}",
        description=f"Topik minggu ini: **{t['emoji']} {t['judul']}** ({t['kategori']})\n\n{t['deskripsi']}",
        color=t["color"], timestamp=datetime.now())
    poin_str = "\n".join([f"• {p}" for p in t["poin"]])
    e.add_field(name="📌 Poin Utama", value=poin_str, inline=False)
    if t.get("contoh"):
        e.add_field(name="📘 Contoh Nyata", value=t["contoh"], inline=False)
    e.add_field(name="🧠 Self-Test",
        value=f"Ketik `!edu {key}` untuk baca ulang kapanpun, atau `!edu` untuk lihat semua topik.", inline=False)
    e.set_footer(text="Orion Alpha — Edukasi Saham | Lesson berputar tiap minggu")
    return e


# ══════════════════════════════════════════════════════════════════════════════
# HELP EMBEDS
# ══════════════════════════════════════════════════════════════════════════════
def _help_home() -> discord.Embed:
    e = discord.Embed(
        title="🤖 Orion Alpha — Discord Demo",
        description=(
            f"```\n"
            f"  Bursa Efek Indonesia\n"
            f"  Demo: 5 saham · Akses penuh: Telegram\n"
            f"```\n"
            "**Discord = preview & komunitas.** Untuk fitur lengkap (semua saham IDX, swing, "
            "FA, backtest, auto-alert), buka [Orion Alpha di Telegram](https://t.me/orion_idx_bot).\n"
        ),
        color=0x4f98a3)
    e.add_field(
        name="✅ Demo tersedia di Discord (5 saham)",
        value=(
            "`BBCA` · `TLKM` · `BBRI` · `ASII` · `GOTO`\n"
            "Commands: `!signal` `!chart` `!sr` `!mtf` `!fullchart` `!pattern`"
        ),
        inline=False)
    e.add_field(
        name="🆓 Public (semua boleh)",
        value=(
            "`!ihsg` `!regime` `!brief` `!weeklybrief` `!price`\n"
            "`!news` `!edu` `!kamus` `!stats` `!journal` `!winrate`"
        ),
        inline=False)
    e.add_field(
        name="🔒 Khusus Telegram (Starter / Pro)",
        value=(
            "Starter: `!fa` `!swing` `!sizing` `!fascan` `!scan` `!compare` `!dividend` `!breakout` `!volume` `!correlasi` `!trail`\n"
            "Pro: `!backtest` `!btswing` `!wfbt` `!lab` `!labmatrix` `!replay`"
        ),
        inline=False)
    e.add_field(
        name="📋 Kategori Command (info)",
        value=(
            "📟 **Teknikal** — signal, chart, swing, scan, pattern\n"
            "🔬 **Fundamental** — FA scoring, compare, scan undervalue\n"
            "🛡 **Risk & Lab** — sizing, backtest, strategy lab, correlasi\n"
            "📚 **Edukasi** — 30 topik, kamus istilah, weekly lesson\n"
            "📰 **News & Brief** — market brief, news emiten, IHSG\n"
            "📦 **Lainnya** — volume, dividen, replay, journal, ping"
        ),
        inline=False)
    e.add_field(
        name="⏰ Jadwal Otomatis (WIB)",
        value=(
            "`07:30` Tip Pagi harian\n"
            "`08:00` Weekly Lesson (Senin)\n"
            "`08:30` Weekly Brief (Senin)\n"
            "`08:45` Morning Brief\n"
            "`09:15 & 15:45` Auto Signal Scan\n"
            "`09:00–16:00` Swing Alert tiap 15 menit\n"
            "`12:15` Midday Brief · `16:15` Closing Brief"
        ),
        inline=True)
    e.add_field(
        name="🆕 v2.0.6 Highlights",
        value=(
            "🎯 Swing Setup Engine 16 named setups\n"
            "🔔 Alert = identik `!signal` (quality ≥ 60)\n"
            "📚 30 topik edu: corporate action + strategi\n"
            "🔬 Strategy Lab: 11 strategi, walk-forward\n"
            "📰 News: Reuters + CNBC ID + Bisnis + Kontan"
        ),
        inline=True)
    e.set_footer(text="⚠️ Bukan rekomendasi investasi · DYOR · Orion Alpha v2.0.6")
    return e


def _help_teknikal() -> discord.Embed:
    e = discord.Embed(title="📟 Analisis Teknikal", color=0x00bcd4)
    e.add_field(name="Sinyal & Screener", value=(
        "`!signal [KODE]` — Full TA · 16 swing setup · SL/TP · Ichimoku\n"
        "`!scan` / `!scan [sektor]` — Scan BUY terkuat dari watchlist\n"
        "`!swing [KODE/sektor/idx30/lq45]` — Swing screener 1–4 minggu\n"
        "`!breakout [KODE/sektor]` — Deteksi breakout resistance/support"
    ), inline=False)
    e.add_field(name="Chart & Pattern", value=(
        "`!chart [KODE] [period]` — Candlestick + indikator (PNG)\n"
        "`!fullchart [KODE] [period]` — Chart teknikal + pattern gabungan\n"
        "`!pattern [KODE] [period]` — Double Top/Bottom, Triangle, Flag\n"
        "`!sr [KODE]` — Support & Resistance levels\n"
        "`!mtf [KODE]` — Multi-Timeframe Daily / Weekly / 4H"
    ), inline=False)
    e.add_field(name="📅 Period yang valid",
        value="`1mo`  `3mo` *(default)*  `6mo`  `1y`  `ytd`  `3y`  `5y`",
        inline=False)
    e.add_field(name="🏭 Sektor untuk !scan / !swing",
        value="`perbankan` `energi` `industri` `telko` `consumer` `emas` `ebt` `properti` `keuangan` `logistik`",
        inline=False)
    e.set_footer(text="← Kembali: !help · Orion Alpha v2.0.6")
    return e


def _help_fundamental() -> discord.Embed:
    e = discord.Embed(title="🔬 Analisis Fundamental", color=0x66bb6a)
    e.add_field(name="Analisis Per Saham", value=(
        "`!fa [KODE]` — Scoring 0–100: Valuasi + Profitabilitas + Kesehatan + Growth\n"
        "`!compare [K1] [K2]` — Perbandingan fundamental 2 saham side-by-side\n"
        "`!dividend [KODE]` — Yield, history dividen, simulasi, cum-date"
    ), inline=False)
    e.add_field(name="Scan & Digest", value=(
        "`!fascan` — Scan undervalue seluruh watchlist (skor FA tinggi)\n"
        "`!fascan under` — Filter hanya yang undervalued (Graham MoS > 0)\n"
        "`!fascan [sektor]` — Filter per sektor\n"
        "`!weeklybrief` — Weekly digest fundamental + top pick Senin"
    ), inline=False)
    e.add_field(name="📊 Komponen FA Scoring", value=(
        "• **Valuasi** (P/E, P/B, PEG) · **Profitabilitas** (ROE, Net Margin, ROA)\n"
        "• **Kesehatan** (D/E, Current Ratio) · **Growth** (EPS & Revenue CAGR)\n"
        "• **Graham Number** — Margin of Safety otomatis"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · Orion Alpha v2.0.6")
    return e


def _help_risk() -> discord.Embed:
    e = discord.Embed(title="🛡 Risk Management & Backtest", color=0xef5350)
    e.add_field(name="Risk Management", value=(
        "`!regime` — Kondisi pasar IHSG: Bull / Bear / Sideways\n"
        "`!sizing [KODE] [modal] [risk%]` — Kalkulasi lot & risiko optimal\n"
        "`!trail [KODE] [entry]` — Trailing stop ATR-based\n"
        "`!correlasi` / `!correlasi [sektor]` — Matriks korelasi antar saham"
    ), inline=False)
    e.add_field(name="Backtest & Strategy Lab", value=(
        "`!backtest [KODE] [period]` — Backtest confluence + equity curve\n"
        "`!btswing [KODE] [period]` — Backtest swing + S/R aware exit\n"
        "`!lab [KODE] [period]` — Strategy Lab: bandingkan 11 strategi TA\n"
        "`!labmatrix [strategy] [period]` — Test 1 strategi di 8 saham sekaligus\n"
        "`!wfbt [KODE] [period]` — Walk-Forward Backtest multi-window\n"
        "`!replay [KODE] [period]` — Validasi akurasi signal historis"
    ), inline=False)
    e.add_field(name="📊 Period Backtest",
        value="`3mo`  `6mo`  `1y` *(default)*  `2y`  `3y`",
        inline=False)
    e.add_field(name="📝 Signal Journal", value=(
        "`!stats [all|7d|30d|90d|regime]` — Win rate & performance statistik\n"
        "`!journal [KODE]` — History sinyal per saham"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · Orion Alpha v2.0.6")
    return e


def _help_edukasi() -> discord.Embed:
    e = discord.Embed(title="📚 Edukasi Pasar Saham", color=0x7c4dff)
    e.add_field(name="Command Edukasi", value=(
        "`!edu` — Daftar semua 30 topik\n"
        "`!edu [topik]` — Materi lengkap per topik\n"
        "`!kamus [istilah]` — Definisi istilah keuangan (30+ istilah)"
    ), inline=False)
    e.add_field(name="📖 Topik Tersedia", value=(
        "**Teknikal:** `rsi` `macd` `ema` `bollinger` `support_resistance` `candlestick` `volume`\n"
        "**Fundamental:** `pe` `pb` `roe` `graham` `lapkeu` `dividen`\n"
        "**Makro:** `inflasi` `suku_bunga` `fed` `nilai_tukar` `komoditas`\n"
        "**Emiten:** `moat` `manajemen`\n"
        "**Corporate Action:** `corporate_action` `rights_issue` `waran` `stock_split` `buyback` `ipo`\n"
        "**Strategi:** `trend_following` `swing_setup` `breakout_trading` `pullback_entry` `risk_management` `position_sizing` `vcp`"
    ), inline=False)
    e.add_field(name="⏰ Jadwal Otomatis", value=(
        "`07:30` — Tip Pagi harian (channel edu)\n"
        "`08:00 Senin` — Weekly Lesson: topik berputar tiap minggu"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · Orion Alpha v2.0.6")
    return e


def _help_news() -> discord.Embed:
    e = discord.Embed(title="📰 News & Market Brief", color=0xffa726)
    e.add_field(name="News", value=(
        "`!news` — News global + Indonesia terbaru\n"
        "`!news global` — Reuters, Investing.com\n"
        "`!news id` — CNBC Indonesia, Bisnis.com, Kontan\n"
        "`!news [KODE]` — News spesifik per emiten"
    ), inline=False)
    e.add_field(name="Market Brief", value=(
        "`!brief` — Market Brief manual (IHSG + top pick)\n"
        "`!ihsg` — Data IHSG terkini + chart\n"
        "`!watchlist` — Daftar semua saham per sektor\n"
        "`!ping` — Cek latensi & status bot"
    ), inline=False)
    e.add_field(name="⏰ Brief Otomatis (WIB)", value=(
        "`08:30 Senin` — Weekly Fundamental Brief\n"
        "`08:45` — Morning Brief: IHSG, makro, top pick\n"
        "`12:15` — Midday Brief: update tengah hari\n"
        "`16:15` — Closing Brief: rangkuman penutupan"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · Orion Alpha v2.0.6")
    return e


def _help_lainnya() -> discord.Embed:
    e = discord.Embed(title="📦 Volume, Dividen & Lainnya", color=0x26a69a)
    e.add_field(name="Volume & Dividen", value=(
        "`!volume` — Scan volume spike seluruh watchlist\n"
        "`!volume [sektor/idx30/lq45]` — Filter per grup\n"
        "`!volume [KODE]` — Detail volume + money flow (OBV/CMF/MFI)\n"
        "`!dividend [KODE]` — Yield, history, cum-date, simulasi investasi"
    ), inline=False)
    e.add_field(name="Signal Journal", value=(
        "`!stats` / `!stats [7d|30d|90d|regime]` — Statistik win rate\n"
        "`!journal [KODE]` — History sinyal per saham"
    ), inline=False)
    e.add_field(name="Utilitas", value=(
        "`!watchlist` — Daftar 70+ saham per sektor\n"
        "`!ihsg` — Data IHSG + chart 6 bulan\n"
        "`!ping` — Cek latensi & uptime bot\n"
        "`!price [KODE]` — Harga cepat tanpa analisis"
    ), inline=False)
    e.set_footer(text="← Kembali: !help · Orion Alpha v2.0.6")
    return e
