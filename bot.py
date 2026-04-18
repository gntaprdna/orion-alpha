#!/usr/bin/env python3
"""
Orion v2.0.6 — Full Edition
════════════════════════════════════════════════════════════

ANALISIS TEKNIKAL
  - !signal [KODE]  → Full TA: RSI/MACD/BB/EMA/ATR/OBV/MFI/CMF/Supertrend/PSAR/Divergence/Candle
  - !chart [KODE]   → Candlestick + EMA + BB + Supertrend + Volume + RSI + MACD (PNG)
  - !sr [KODE]      → Support & Resistance + 52-Week Range
  - !mtf [KODE]     → Multi-Timeframe (Daily / Weekly / 4H)
  - !scan [sektor]  → Scan 60 saham watchlist, filter per sektor
  - !swing [KODE/sektor/idx30/lq45] → Swing screener 1 minggu–1 bulan
  - !pattern [KODE] [period]  → Chart pattern: Double Top/Bottom, Triangle + gambar
  - !fullchart [KODE] [period] → Chart gabungan: teknikal + pattern dalam 1 gambar
  - Buttons interaktif: [Chart] [S&R] [MTF] [Scan Sektor] di setiap signal

ANALISIS FUNDAMENTAL
  - !fa [KODE]         → Scoring 0-100: Valuasi / Profitabilitas / Kesehatan / Growth + Graham Number
  - !compare [K1] [K2] → Perbandingan fundamental 2 saham side-by-side
  - !fascan [filter]   → Scan undervalue seluruh watchlist (filter: under/over/sektor)
  - !weeklybrief       → Digest mingguan top undervalue dari watchlist
  - Buttons FAView: [Chart] [Signal TA] [News] [FA Sektor]

MARKET BRIEF OTOMATIS (BRIEF_CHANNEL)
  - 08:30 Senin → Weekly Fundamental Brief
  - 08:45 harian → Morning Brief: IHSG, Makro, Top Pick, News Global+Indonesia
  - 12:15 harian → Midday Brief: Update sesi pagi
  - 16:15 harian → Closing Brief: Penutupan, Watchlist besok, News per emiten

NEWS
  - !news            → News pasar Global + Indonesia (RSS + yfinance)
  - !news global     → Hanya Reuters / Investing.com
  - !news id         → Hanya CNBC Indonesia / Bisnis.com / Kontan
  - !news [KODE]     → News emiten: yfinance + RSS keyword search
  - Sumber: Reuters, Investing.com, CNBC Indonesia, Bisnis.com, Kontan

EDUKASI (EDU_CHANNEL)
  - 07:30 harian → Tip Pagi (rotasi: Makro/Fundamental/Teknikal/Mikro/Mindset)
  - Senin 08:00  → Weekly Lesson (topik berputar tiap minggu)
  - 13:00 harian → Quiz Siang interaktif
  - !edu [topik]     → Materi lengkap (30 topik: teknikal, fundamental, makro, corporate action, strategi)
  - !kamus [istilah] → Definisi 30+ istilah keuangan
  - !edu [topik]     → Materi edukasi 30 topik (teknikal, fundamental, strategi, corporate action)

VOLUME & DIVIDEN
  - !volume [KODE/sektor/idx30/lq45] → Scan volume spike >2x (akumulasi/distribusi)
  - !dividend [KODE]                 → Info dividen: yield, payout ratio, history, simulasi

SIGNAL REPLAY
  - !replay [KODE] [period]  → Validasi akurasi signal historis (1mo/3mo/6mo)

LAINNYA
  - !price [KODE]  → Harga terkini
  - !ihsg          → Info IHSG
  - !watchlist     → Daftar 60 saham per sektor
  - !brief         → Trigger manual market brief
  - !ping          → Cek latensi
  - Status bot rotasi otomatis
  - Footnote edukatif acak di setiap signal
"""
import os, asyncio, io, discord, random, statistics
from discord.ext import commands, tasks
from discord import ui
from dotenv import load_dotenv
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import pytz
import matplotlib
matplotlib.use("Agg")  # Non-GUI backend — aman untuk thread
import mplfinance as mpf
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
import sqlite3
from pathlib import Path
import warnings
warnings.filterwarnings("ignore", category=UserWarning, message=".*Glyph.*")

load_dotenv()

# ══════════════════════════════════════════════════════════════════════════════
# CORE MODULES — semua logika analisis dipecah ke core/ (refactor Apr 2026)
# ══════════════════════════════════════════════════════════════════════════════
from core.config import (
    DISCORD_TOKEN, SIGNAL_CHANNEL, BRIEF_CHANNEL, EDU_CHANNEL, ALERT_CHANNEL,
    JOURNAL_CHANNEL_ID, JOURNAL_DB_PATH, WIB, EIDO_OVERNIGHT_THRESHOLD,
    WATCHLIST, WATCHLIST_FLAT, SEKTOR_MAP, IDX30, LQ45, ALL_IDX_STOCKS,
    TIPS, EDU_TOPICS, EDU_ALIASES, KAMUS,
    DAILY_TIPS,
)
from core.data import (
    _safe_float, _flatten_yf, get_df, get_price, get_macro,
    get_global_news, get_emiten_news, get_indonesia_news, fmt_news,
    _fetch_rss, _parse_yf_news_item, idx_prefilter_bullish_volume,
    RSS_GLOBAL, RSS_INDONESIA,
)
from core.indicators import (
    calc_rsi, calc_macd, calc_bb, calc_stoch, calc_adx, calc_atr,
    calc_obv, calc_mfi, calc_cmf, calc_supertrend, calc_psar,
    calc_ichimoku, calc_stoch_rsi, calc_stoch_rsi_series, calc_pivot_points,
    find_sr_levels, find_peaks_troughs,
    detect_candle_pattern, detect_rsi_divergence,
)
from core.patterns import (
    detect_double_top, detect_double_bottom, detect_triangle,
    detect_head_shoulders, detect_channel, detect_wedge,
    detect_flag_pennant, detect_cup_handle, detect_rectangle,
    detect_chart_patterns, generate_pattern_chart,
    _annotate_patterns_on_ax,
)
from core.market import (
    get_vwap_intraday, get_eido_data, get_market_regime,
    calc_confluence, calc_confluence_breakdown,
    _cache_load, _cache_save, _get_cached_regime, _get_cached_regime_data,
    get_adaptive_weights,
    _REGIME_CACHE, _SWING_ALERTED, _CACHE_DIR, _CACHE_FILE, _DEFAULT_WEIGHTS,
)
from core.swing_helpers import (
    _rsi_score_adaptive, _get_sector_for_code, _calc_relative_strength,
    _detect_ara_arb, _detect_recent_gap, _calc_position_size,
    _classify_trend_profile, _calc_trendiness_score, _chandelier_trail,
    _swing_sltp,
    SWING_DEFAULT_CAPITAL, SWING_DEFAULT_RISK_PCT,
    SWING_MIN_QUALITY, SWING_STRONG_QUALITY,
)
from core.swing_setups import (
    _setup_pullback_uptrend, _setup_breakout_volume, _setup_golden_cross_fresh,
    _setup_reversal_support, _setup_ichimoku_break, _setup_cup_handle,
    _setup_flag_continuation, _setup_weakness_recovery, _setup_donchian_breakout,
    _setup_ema200_bounce, _setup_supertrend_flip, _setup_bb_squeeze_breakout,
    _setup_52week_high_breakout, _setup_inside_bar_breakout, _setup_accumulation_zone,
    _setup_vcp, _setup_flat_base, _setup_rejection_downtrend,
    _setup_breakdown_volume, _setup_reversal_resistance,
)
from core.swing import (
    detect_breakout, analyze_swing, calc_smart_sltp,
    detect_swing_setup, build_swing_signal,
)
from core.fundamental import get_fundamental, analyze_fundamental
from core.journal import (
    _journal_init_db, SETUP_MEMORY_EXPIRY_DAYS,
    setup_memory_save, setup_memory_check_reentry, setup_memory_mark_alerted,
    setup_memory_expire_old, setup_memory_get_active, setup_memory_close,
    setup_memory_get_history, setup_memory_evaluate,
    journal_insert_signal, journal_evaluate_outcome,
)
from core.charts import generate_full_chart, generate_chart
from core.backtest import run_backtest_json
from core.signal_engine import generate_signal, mtf_signal, analyze_sr

# ══════════════════════════════════════════════════════════════════════════════


intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
bot.remove_command("help")









def breakout_embed(b, is_alert=False):
    """Embed untuk satu event breakout/near-breakout."""
    status = b["status"]
    color  = (0x00e676 if status == "breakout" else
              0xff1744 if status == "breakdown" else
              0xffa726 if status == "near_up"   else 0xef9a9a)
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    prefix  = "🔔 **ALERT** — " if is_alert else ""

    pct_move = round((b["price"] - b["prev"]) / b["prev"] * 100, 2)
    e = discord.Embed(
        title=f"{prefix}{b['type']} — {b['code']}",
        description=(
            f"**Level:** Rp {b['level']:,.0f}\n"
            f"**Harga:** Rp {b['price']:,.0f}  "
            f"({'▲' if pct_move>=0 else '▼'} {abs(pct_move):.2f}% dari kemarin)"),
        color=color, timestamp=datetime.now())

    vol_str = f"{'✅' if b['vol_ok'] else '⚠️'} **{b['vol_ratio']}x** rata-rata 20 hari"
    adx_str = f"{'🟢 Kuat' if b['adx']>25 else '🟡 Sedang' if b['adx']>18 else '🔴 Lemah'} ({b['adx']})"

    e.add_field(name="📊 Konfirmasi", value=(
        f"• Volume: {vol_str}\n"
        f"• ADX: {adx_str}\n"
        f"• ATR(14): Rp {b['atr']:,.0f}"), inline=True)

    if status in ("breakout", "breakdown") and b.get("tp1") and b.get("sl"):
        e.add_field(name="🎯 Level Trading", value=(
            f"• TP1 (2×ATR): **Rp {b['tp1']:,.0f}**\n"
            f"• Stop Loss:   **Rp {b['sl']:,.0f}**\n"
            f"• Risk:Reward: **1:{b['rr']}**"), inline=True)
    elif b.get("pct_to_level"):
        direction = "resistance" if status == "near_up" else "support"
        e.add_field(name="📐 Jarak ke Level",
            value=f"**{b['pct_to_level']:.2f}%** dari {direction} Rp {b['level']:,.0f}",
            inline=True)

    # Panduan
    guides = {
        "breakout":  "✅ Volume konfirmasi breakout. Bisa entry dengan SL di bawah level lama.",
        "breakdown": "⚠️ Volume konfirmasi breakdown. Hindari BUY, waspadai penurunan lanjutan.",
        "near_up":   "👀 Harga mendekati resistance. Pantau volume, siap entry jika tembus.",
        "near_down": "⚠️ Harga mendekati support. Siap pantau apakah mantul atau jebol.",
    }
    if not b["vol_ok"] and status in ("breakout","breakdown"):
        guide = "⚠️ Volume LEMAH — breakout belum terkonfirmasi. Tunggu volume naik."
    else:
        guide = guides.get(status, "")
    e.add_field(name="💡 Panduan", value=guide, inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    return e


def swing_embed(r):
    """Embed detail untuk satu saham hasil swing screener."""
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    color = 0x00e676 if r["score"] >= 8 else 0x66bb6a if r["score"] >= 6.5 else 0xffc107
    e = discord.Embed(
        title=f"🔄 Swing Setup — {r['code']}",
        description=(
            f"**{r['rating']}** | Skor {r['score']}/10\n"
            f"Harga: **Rp {r['price']:,.0f}**"
        ),
        color=color, timestamp=datetime.now())

    # Alasan lolos filter
    e.add_field(name="✅ Alasan Swing",
        value="\n".join([f"• {rsn}" for rsn in r["reasons"]]),
        inline=False)

    # Indikator ringkas
    ema_status = []
    if r["price"] > r["ema20"]:  ema_status.append("EMA20 ✅")
    if r["price"] > r["ema50"]:  ema_status.append("EMA50 ✅")
    if r["price"] > r["ema200"]: ema_status.append("EMA200 ✅")
    _obv_lbl = "Akumulasi ✅ (uang masuk)" if r['obv_confirm'] else "Distribusi ⚠️ (uang keluar)"
    e.add_field(name="📊 Indikator", value=(
        f"• RSI: **{r['rsi']}**\n"
        f"• MACD Hist: **{r['macd_hist']:+.2f}** {'✨ Golden Cross' if r['golden_cross'] else ''}\n"
        f"• ADX: **{r['adx']}** {'🔥' if r['adx'] >= 25 else ''}\n"
        f"• Volume: **{r['vol_ratio']}x** avg\n"
        f"• Supertrend: **{'Bullish ✅' if r['st_bull'] else 'Bearish ❌'}** (Rp {r['st_line']:,.0f})\n"
        f"• CMF: **{r['cmf']:+.4f}** | OBV: **{_obv_lbl}**\n"
        f"• EMA: {' | '.join(ema_status)}"
    ), inline=False)

    # Entry plan
    risk_pct = round((r["price"] - r["sl"]) / r["price"] * 100, 1)
    tp1_pct = round((r["tp1"] - r["price"]) / r["price"] * 100, 1)
    tp2_pct = round((r["tp2"] - r["price"]) / r["price"] * 100, 1)
    e.add_field(name="🎯 Swing Plan", value=(
        f"• Entry: **Rp {r['price']:,.0f}**\n"
        f"• Stop Loss: **Rp {r['sl']:,.0f}** (-{risk_pct}%)\n"
        f"• Target 1: **Rp {r['tp1']:,.0f}** (+{tp1_pct}%)\n"
        f"• Target 2: **Rp {r['tp2']:,.0f}** (+{tp2_pct}%)\n"
        f"• R:R Ratio: **1:{r['rr']}**\n"
        f"• ATR: **Rp {r['atr']:,.0f}** (volatilitas harian)"
    ), inline=False)

    # S/R
    sr_lines = []
    if r["support"]:  sr_lines.append(f"Support: **Rp {r['support']:,.0f}**")
    if r["resist"]:   sr_lines.append(f"Resistance: **Rp {r['resist']:,.0f}**")
    if sr_lines:
        e.add_field(name="📐 Support & Resistance", value=" | ".join(sr_lines), inline=False)

    e.add_field(name="⏱ Timeframe", value="Swing **1 minggu – 1 bulan** (daily)", inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
    return e


def swing_scan_embed(results, label):
    """Embed ringkasan hasil scan swing untuk banyak saham."""
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    results = sorted(results, key=lambda x: x["score"], reverse=True)
    e = discord.Embed(
        title=f"🔄 Swing Screener — {label}",
        description=(
            f"{now_str} | **{len(results)}** saham lolos filter swing\n"
            f"Timeframe: 1 minggu – 1 bulan (daily)"
        ),
        color=0x66bb6a, timestamp=datetime.now())

    if results:
        lines = []
        for r in results[:15]:
            stars = "⭐⭐⭐" if r["score"] >= 8 else "⭐⭐" if r["score"] >= 6.5 else "⭐"
            rr_str = f"R:R 1:{r['rr']}" if r['rr'] > 0 else ""
            lines.append(
                f"`{r['code']}` Rp {r['price']:,.0f} | "
                f"Skor **{r['score']}** {stars} | "
                f"RSI {r['rsi']} | Vol {r['vol_ratio']}x | {rr_str}"
            )
        e.add_field(name="🟢 Swing Candidates", value="\n".join(lines), inline=False)

        # Top pick detail
        top = results[0]
        e.add_field(name=f"🏆 Top Pick: {top['code']}", value=(
            f"• Entry: Rp {top['price']:,.0f} → SL: Rp {top['sl']:,.0f} → TP: Rp {top['tp1']:,.0f}\n"
            f"• R:R **1:{top['rr']}** | {' | '.join(top['reasons'][:3])}"
        ), inline=False)
    else:
        e.add_field(name="", value="Tidak ada saham yang lolos filter swing saat ini.", inline=False)

    e.set_footer(text=f"⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
    return e


# ═══════════════════════════════════════════════════════════════════════════════
# SMART SL/TP — S/R-aware Stop Loss & Take Profit
# ═══════════════════════════════════════════════════════════════════════════════



# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL JOURNAL — SQLite storage + Discord channel view
# ═══════════════════════════════════════════════════════════════════════════════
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
        title=f"\U0001f4dd #{row_id} \u00b7 {r['code']} \u00b7 {r['signal']}",
        description=(
            f"Entry Ideal: {_entry_str} \u00b7 "
            f"SL: Rp {r.get('sl', 0):,.0f} \u00b7 "
            f"TP1: Rp {r.get('tp1', 0):,.0f} \u00b7 "
            f"TP2: Rp {r.get('tp2', 0):,.0f}\n"
            f"R:R 1:{r.get('rr', 0)} \u00b7 "
            f"Score: {r.get('score', 0)}% \u00b7 "
            f"Confluence: {r.get('confluence', 0)}/12\n"
            f"Regime: {_get_cached_regime()}\n"
            f"\u23f3 Outcome: pending"
        ),
        color=0x95a5a6,
        timestamp=datetime.now(),
    )
    e.set_footer(text=f"Signal #{row_id} \u00b7 Journal")

    try:
        msg = await ch.send(embed=e)
        conn = sqlite3.connect(JOURNAL_DB_PATH)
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
    emoji = {"tp1_hit": "\u2705", "tp2_hit": "\u2705\u2705", "tp3_hit": "\U0001f3af",
             "sl_hit": "\u274c", "expired": "\u231b"}.get(outcome, "\u2753")
    color = {"tp3_hit": 0x00c853, "tp2_hit": 0x00c853,
             "tp1_hit": 0x8bc34a, "sl_hit": 0xf44336,
             "expired": 0x95a5a6}.get(outcome, 0x95a5a6)

    pnl = result["pnl_pct"]
    pnl_str = f"{'+' if pnl >= 0 else ''}{pnl:.2f}%"

    e = discord.Embed(
        title=f"\U0001f4dd #{row['id']} \u00b7 {row['code']} \u00b7 {row['signal']} \u00b7 {emoji}",
        description=(
            f"Entry: Rp {row['entry_price']:,.0f} \u2192 "
            f"Exit: Rp {result['outcome_price']:,.0f} ({pnl_str})\n"
            f"SL: Rp {row['sl']:,.0f} \u00b7 TP1: Rp {row['tp1']:,.0f}\n"
            f"Outcome: **{outcome}** setelah {result['days_to_outcome']} hari\n"
            f"Score: {row['pct_score']}% \u00b7 Confluence: {row['confluence']}/12\n"
            f"Regime: {row['regime']}"
        ),
        color=color,
        timestamp=datetime.now(),
    )
    e.set_footer(text=f"Signal #{row['id']} \u00b7 Evaluated")
    return e

async def evaluate_pending_signals(client):
    """Evaluasi semua sinyal pending, update DB + Discord."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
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




# ═══════════════════════════════════════════════════════════════════════════════
# BUTTONS VIEW
# ═══════════════════════════════════════════════════════════════════════════════
class SignalView(ui.View):
    def __init__(self, code: str):
        super().__init__(timeout=300)
        self.code = code

    @ui.button(label="📈 Chart", style=discord.ButtonStyle.primary)
    async def chart_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        buf, _, _ = await asyncio.to_thread(generate_full_chart, self.code, "6mo")
        if buf is None:
            await interaction.followup.send(f"❌ Chart **{self.code}** tidak tersedia", ephemeral=True); return
        file = discord.File(buf, filename=f"{self.code}_fullchart.png")
        await interaction.followup.send(file=file)

    @ui.button(label="📐 S&R", style=discord.ButtonStyle.secondary)
    async def sr_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(analyze_sr, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data S/R **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=sr_embed(r))

    @ui.button(label="🕐 MTF", style=discord.ButtonStyle.secondary)
    async def mtf_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(mtf_signal, self.code)
        now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(title=f"🕐 Multi-Timeframe — {self.code}", color=0x4f98a3, timestamp=datetime.now())
        icons = {"Daily":"📅","Weekly":"📆","4H":"⏰"}; bulls=0
        for tf,d in r.items():
            if d is None: e.add_field(name=f"{icons[tf]} {tf}", value="❌ Data tidak tersedia", inline=True); continue
            b=d['bull_count']; bulls+=b
            trend="🟢 BULLISH" if b>=3 else "🔴 BEARISH" if b<=1 else "🟡 NETRAL"
            e.add_field(name=f"{icons[tf]} {tf}",
                value=f"{trend} ({b}/4)\nRSI: **{d['rsi']}** | MACD: {'📈' if d['macd_pos'] else '📉'}\nEMA20: {'✅' if d['above_ema'] else '❌'}",
                inline=True)
        overall=("🟢 KUAT BULLISH" if bulls>=9 else "🟩 BULLISH" if bulls>=6 else
                 "🔴 KUAT BEARISH" if bulls<=3 else "🟥 BEARISH" if bulls<=5 else "🟡 MIXED")
        e.add_field(name="📊 Konsensus MTF", value=f"**{overall}** (total bull: {bulls}/12)", inline=False)
        e.set_footer(text=f"Orion v2.0.6 • {now} • ⚠️ Edukatif")
        await interaction.followup.send(embed=e)

    @ui.button(label="🔎 Detail", style=discord.ButtonStyle.secondary)
    async def detail_btn(self, interaction: discord.Interaction, button: ui.Button):
        """Tampilkan breakdown indikator lengkap (verbose embed lama)."""
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(generate_signal, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=signal_detail_embed(r))

    @ui.button(label="🔄 Scan Sektor", style=discord.ButtonStyle.success)
    async def scan_sector_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        sektor = next((k for k,v in SEKTOR_MAP.items() if self.code in v), None)
        if sektor is None:
            await interaction.followup.send(f"❌ **{self.code}** tidak ditemukan di sektor manapun", ephemeral=True); return
        codes = SEKTOR_MAP[sektor]
        results=[]
        for c in codes:
            r = await asyncio.to_thread(generate_signal, c)
            if r: results.append(r)
        results.sort(key=lambda x:x["score"], reverse=True)
        now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e=discord.Embed(title=f"🔍 Sektor {sektor.title()} ({len(codes)} saham)",
            description=now, color=0x4f98a3, timestamp=datetime.now())
        for r in results:
            e.add_field(name=f"{r['signal']} {r['code']}",
                value=f"Rp {r['price']:,.0f} | Skor **{r['score']}%**\nTP1: {r['tp1']:,.0f} | SL: {r['sl']:,.0f}",
                inline=True)
        await interaction.followup.send(embed=e)

class FAView(ui.View):
    def __init__(self, code: str):
        super().__init__(timeout=300)
        self.code = code

    @ui.button(label="📈 Chart", style=discord.ButtonStyle.primary)
    async def chart_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        buf = await asyncio.to_thread(generate_chart, self.code, "3mo")
        if buf is None:
            await interaction.followup.send(f"❌ Chart **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(
            content=f"📊 **{self.code}** — Candlestick 3 Bulan",
            file=discord.File(buf, filename=f"{self.code}_chart.png"))

    @ui.button(label="📊 Signal TA", style=discord.ButtonStyle.secondary)
    async def signal_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        r = await asyncio.to_thread(generate_signal, self.code)
        if r is None:
            await interaction.followup.send(f"❌ Data signal **{self.code}** tidak tersedia", ephemeral=True); return
        await interaction.followup.send(embed=signal_embed(r), view=SignalView(self.code))
        await log_signal_to_journal(r, interaction.client)

    @ui.button(label="📰 News", style=discord.ButtonStyle.secondary)
    async def news_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        news = await asyncio.to_thread(get_emiten_news, self.code, 5)
        e = discord.Embed(title=f"📋 News — {self.code}", color=0x4f98a3, timestamp=datetime.now())
        e.add_field(name="", value=fmt_news(news), inline=False)
        e.set_footer(text=f"Orion v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
        await interaction.followup.send(embed=e)

    @ui.button(label="🔬 FA Sektor", style=discord.ButtonStyle.success)
    async def fa_sector_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        sektor = next((k for k, v in SEKTOR_MAP.items() if self.code in v), None)
        if sektor is None:
            await interaction.followup.send(f"❌ **{self.code}** tidak ada di sektor manapun", ephemeral=True); return
        codes = SEKTOR_MAP[sektor]
        results = []
        for c in codes:
            r = await asyncio.to_thread(get_fundamental, c)
            if r:
                fa = analyze_fundamental(r)
                results.append((r, fa))
        results.sort(key=lambda x: x[1]["score"], reverse=True)
        e = discord.Embed(
            title=f"🔬 FA Sektor {sektor.title()} — {len(codes)} saham",
            description=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB"),
            color=0x4f98a3, timestamp=datetime.now())
        for r, fa in results:
            e.add_field(
                name=f"{fa['verdict'].split(' ')[0]} {r['code']} — {fa['score']}pt",
                value=f"P/E: {_x(r.get('pe'))} | P/B: {_x(r.get('pb'))}\nROE: {_pct(r.get('roe'))} | Margin: {_pct(r.get('net_margin'))}",
                inline=True)
        e.set_footer(text="⚠️ Bukan rekomendasi investasi")
        await interaction.followup.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# STRATEGY LAB — Backtest berbagai strategi TA
# ═══════════════════════════════════════════════════════════════════════════════

LAB_STRATEGIES = {
    "ema_cross": {
        "name": "EMA Crossover (20/50)",
        "desc": "Buy saat EMA20 cross di atas EMA50, sell saat cross di bawah",
        "emoji": "📈",
    },
    "rsi_reversal": {
        "name": "RSI Mean Reversion",
        "desc": "Buy saat RSI < 30 (oversold), exit saat RSI > 65 atau hit SL",
        "emoji": "🔄",
    },
    "macd_momentum": {
        "name": "MACD Momentum",
        "desc": "Buy saat MACD histogram cross positif + signal line, exit saat negatif",
        "emoji": "📊",
    },
    "bb_bounce": {
        "name": "Bollinger Band Bounce",
        "desc": "Buy saat harga sentuh lower BB + RSI < 40, exit upper BB atau SL",
        "emoji": "🎯",
    },
    "supertrend_follow": {
        "name": "Supertrend Trend Follow",
        "desc": "Buy saat Supertrend flip bullish, exit saat flip bearish",
        "emoji": "🚀",
    },
    "stochrsi_oversold": {
        "name": "StochRSI Oversold Bounce",
        "desc": "Buy saat StochRSI K < 20 & cross di atas D, exit K > 80",
        "emoji": "⚡",
    },
    "live_signal": {
        "name": "Live Signal (Simplified)",
        "desc": "Replica scoring bot: EMA, RSI, MACD, BB, Supertrend, ADX — threshold ≥+2",
        "emoji": "🤖",
    },
    "pullback_uptrend": {
        "name": "Pullback in Uptrend",
        "desc": "EMA stack bullish (20>50>100) + RSI 38-62 + harga pullback ke EMA20 — highest edge IDX",
        "emoji": "🔵",
    },
    "donchian_break": {
        "name": "Donchian Breakout (Turtle)",
        "desc": "Close > 20-day Donchian high + volume ≥1.2x, exit saat close < 10-day Donchian low",
        "emoji": "🐢",
    },
    "breakout_volume": {
        "name": "Breakout + Volume",
        "desc": "Close > 20-bar high setelah BB squeeze + volume surge ≥1.5x",
        "emoji": "💥",
    },
    "weakness_recovery": {
        "name": "Weakness Recovery",
        "desc": "Koreksi ≥5% dari 20-bar high + fresh golden cross EMA20×EMA50 dalam 7 bar",
        "emoji": "♻️",
    },
}

# ── IDX Transaction Costs ────────────────────────────────────────────────────
IDX_FEE_BUY   = 0.0015   # 0.15% broker fee beli
IDX_FEE_SELL   = 0.0025   # 0.25% broker fee jual
IDX_SLIPPAGE   = 0.0015   # 0.15% slippage estimate


DEFAULT_LABMATRIX_STOCKS = ["BBCA", "TLKM", "ASII", "ANTM", "UNVR",
                            "GOTO", "ADRO", "ICBP"]

_RATING_ORDER = ["F", "D", "C", "B", "A", "A+"]


def _apply_costs(entry_price, exit_price):
    """Hitung net exit price setelah biaya transaksi IDX.
    Returns (net_entry, net_exit, total_cost_pct).
    """
    net_entry = entry_price * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)
    net_exit  = exit_price  * (1 - IDX_FEE_SELL - IDX_SLIPPAGE)
    cost_pct  = round(((net_entry - entry_price) / entry_price +
                       (exit_price - net_exit) / exit_price) * 100, 3)
    return net_entry, net_exit, cost_pct


def _cap_rating(r, cap):
    """Cap rating agar tidak melebihi batas."""
    r_idx = _RATING_ORDER.index(r) if r in _RATING_ORDER else 0
    cap_idx = _RATING_ORDER.index(cap) if cap in _RATING_ORDER else 5
    return _RATING_ORDER[min(r_idx, cap_idx)]


def _compute_risk_metrics_and_rating(results, wr, exp, total_return, max_dd):
    """Hitung risk-adjusted metrics dan honest rating.
    Return dict of extra stats fields.
    """
    # ── Calmar ratio ─────────────────────────────────────────────────
    calmar = round(total_return / abs(max_dd), 2) if max_dd != 0 else 0

    # ── Sharpe-like (per-trade, simplified) ──────────────────────────
    all_gains = [r["gain"] for r in results]
    if len(all_gains) >= 2:
        mean_gain = statistics.mean(all_gains)
        stdev_gain = statistics.stdev(all_gains)
        sharpe_simple = round(mean_gain / stdev_gain, 2) if stdev_gain > 0 else 0
    else:
        sharpe_simple = 0

    # ── Sortino-like (downside deviation only) ───────────────────────
    downside_gains = [g for g in all_gains if g < 0]
    if len(downside_gains) >= 2:
        downside_dev = statistics.stdev(downside_gains)
        sortino_simple = round(statistics.mean(all_gains) / downside_dev, 2) if downside_dev > 0 else 0
    else:
        sortino_simple = 0

    # ── Sample quality ───────────────────────────────────────────────
    n = len(results)
    if n >= 30:   sample_quality = "OK"
    elif n >= 20: sample_quality = "BORDERLINE"
    elif n >= 10: sample_quality = "WEAK"
    else:         sample_quality = "UNRELIABLE"

    # ── Survivability ────────────────────────────────────────────────
    dd_abs = abs(max_dd)
    if dd_abs > 35:   survivability = "POOR"
    elif dd_abs > 25: survivability = "RISKY"
    elif dd_abs > 15: survivability = "ACCEPTABLE"
    else:             survivability = "GOOD"

    # ── Honest rating ────────────────────────────────────────────────
    # Hard caps
    if sample_quality == "UNRELIABLE":    max_allowed = "C"
    elif sample_quality == "WEAK":        max_allowed = "B"
    elif sample_quality == "BORDERLINE":  max_allowed = "A"
    else:                                 max_allowed = "A+"

    if survivability == "POOR":   dd_cap = "C"
    elif survivability == "RISKY": dd_cap = "B"
    else:                          dd_cap = "A+"

    # Base rating dari Calmar (risk-adjusted)
    if calmar >= 3 and wr >= 55 and exp > 0.5:   base_rating = "A+"
    elif calmar >= 2 and wr >= 50 and exp > 0.3:  base_rating = "A"
    elif calmar >= 1.5 and wr >= 45 and exp > 0:  base_rating = "B"
    elif calmar >= 1 and exp > 0:                  base_rating = "C"
    elif total_return > 0:                         base_rating = "D"
    else:                                          base_rating = "F"

    rating = _cap_rating(_cap_rating(base_rating, max_allowed), dd_cap)

    rating_reasons = []
    if base_rating != rating:
        if max_allowed != "A+" and _RATING_ORDER.index(max_allowed) < _RATING_ORDER.index(base_rating):
            rating_reasons.append(f"sample {n} trades ({sample_quality})")
        if dd_cap != "A+" and _RATING_ORDER.index(dd_cap) < _RATING_ORDER.index(base_rating):
            rating_reasons.append(f"max DD {max_dd}% ({survivability})")

    return {
        "calmar": calmar, "sharpe_simple": sharpe_simple, "sortino_simple": sortino_simple,
        "sample_quality": sample_quality, "survivability": survivability,
        "rating": rating, "base_rating": base_rating, "rating_reasons": rating_reasons,
    }


def _run_lab_backtest_v1_legacy(code, period, strategy):
    """LEGACY v1 — tanpa biaya transaksi, entry di close[i]. Disimpan untuk perbandingan."""
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None, None, None

    close = df["Close"].squeeze()
    high  = df["High"].squeeze()
    low   = df["Low"].squeeze()
    vol   = df["Volume"].squeeze()

    rsi_s = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    bb_u, bb_l, bb_m = calc_bb(close)
    ema20_s  = close.ewm(span=20,  adjust=False).mean()
    ema50_s  = close.ewm(span=50,  adjust=False).mean()
    ema200_s = close.ewm(span=200, adjust=False).mean()
    atr_s    = calc_atr(df)
    st_s, _, _ = calc_supertrend(df)
    srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
    vol_avg_s = vol.rolling(20).mean()

    results   = []
    equity    = [100.0]
    position  = None
    hold_days = 0
    MAX_HOLD  = {"3mo": 10, "6mo": 15, "1y": 22, "2y": 30, "3y": 44}.get(period, 22)

    warmup = min(200, len(df) - 20)
    if warmup < 30:
        return None, None, None

    for i in range(warmup, len(df)):
        p   = _safe_float(close.iloc[i])
        dt  = str(df.index[i])[:10]
        h_v = _safe_float(high.iloc[i])
        l_v = _safe_float(low.iloc[i])
        atr_v = _safe_float(atr_s.iloc[i])

        if atr_v != atr_v or atr_v <= 0:
            continue

        if position is not None:
            hold_days += 1
            if l_v <= position["sl"]:
                gain = round((position["sl"] - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "loss", "gain": gain, "entry": position["entry"],
                                "exit": position["sl"], "date_in": position["date"],
                                "date_out": dt, "hold": hold_days, "exit_reason": "hit SL"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue
            elif h_v >= position["tp"]:
                gain = round((position["tp"] - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win", "gain": gain, "entry": position["entry"],
                                "exit": position["tp"], "date_in": position["date"],
                                "date_out": dt, "hold": hold_days, "exit_reason": "hit TP"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue
            elif hold_days >= MAX_HOLD:
                gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                                "entry": position["entry"], "exit": p,
                                "date_in": position["date"], "date_out": dt,
                                "hold": hold_days, "exit_reason": "max hold"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue

            exit_signal = False
            if strategy == "ema_cross":
                if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                    exit_signal = True
            elif strategy == "rsi_reversal":
                if _safe_float(rsi_s.iloc[i]) > 65:
                    exit_signal = True
            elif strategy == "macd_momentum":
                if _safe_float(macd_h.iloc[i]) < 0:
                    exit_signal = True
            elif strategy == "bb_bounce":
                if p >= _safe_float(bb_u.iloc[i]):
                    exit_signal = True
            elif strategy == "supertrend_follow":
                if int(st_s.iloc[i]) != 1:
                    exit_signal = True
            elif strategy == "stochrsi_oversold":
                if _safe_float(srsi_k_s.iloc[i]) > 80:
                    exit_signal = True

            if exit_signal:
                gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                                "entry": position["entry"], "exit": p,
                                "date_in": position["date"], "date_out": dt,
                                "hold": hold_days, "exit_reason": "signal exit"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0
            continue

        entry_signal = False
        if strategy == "ema_cross":
            ema20_now  = _safe_float(ema20_s.iloc[i])
            ema50_now  = _safe_float(ema50_s.iloc[i])
            ema20_prev = _safe_float(ema20_s.iloc[i - 1])
            ema50_prev = _safe_float(ema50_s.iloc[i - 1])
            if ema20_now != ema20_now or ema50_now != ema50_now:
                continue
            if ema20_prev <= ema50_prev and ema20_now > ema50_now:
                vol_now = _safe_float(vol.iloc[i])
                vol_a = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                if vol_a > 0 and vol_now / vol_a >= 0.8:
                    entry_signal = True
        elif strategy == "rsi_reversal":
            rsi_v = _safe_float(rsi_s.iloc[i])
            rsi_prev = _safe_float(rsi_s.iloc[i - 1])
            if rsi_v != rsi_v:
                continue
            if rsi_prev < 30 and rsi_v >= 30 and rsi_v < 40:
                entry_signal = True
            elif rsi_v < 28:
                entry_signal = True
        elif strategy == "macd_momentum":
            mh_now  = _safe_float(macd_h.iloc[i])
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            macd_v  = _safe_float(macd_l.iloc[i])
            msig_v  = _safe_float(macd_sg.iloc[i])
            if mh_now != mh_now:
                continue
            if mh_prev <= 0 and mh_now > 0 and macd_v > msig_v:
                entry_signal = True
        elif strategy == "bb_bounce":
            bbl_v = _safe_float(bb_l.iloc[i])
            rsi_v = _safe_float(rsi_s.iloc[i])
            if bbl_v != bbl_v or rsi_v != rsi_v:
                continue
            if p <= bbl_v * 1.005 and rsi_v < 40:
                entry_signal = True
        elif strategy == "supertrend_follow":
            st_now  = int(st_s.iloc[i])
            st_prev = int(st_s.iloc[i - 1]) if i > 0 else 0
            if st_prev != 1 and st_now == 1:
                entry_signal = True
        elif strategy == "stochrsi_oversold":
            srsi_k = _safe_float(srsi_k_s.iloc[i])
            srsi_d = _safe_float(srsi_d_s.iloc[i])
            srsi_k_prev = _safe_float(srsi_k_s.iloc[i - 1])
            srsi_d_prev = _safe_float(srsi_d_s.iloc[i - 1])
            if srsi_k != srsi_k:
                continue
            if srsi_k < 25 and srsi_k_prev <= srsi_d_prev and srsi_k > srsi_d:
                entry_signal = True

        if entry_signal:
            sl_mult = 1.5
            tp_mult = 2.5 if strategy in ("ema_cross", "supertrend_follow") else 2.0
            sl = round(p - sl_mult * atr_v, 0)
            tp = round(p + tp_mult * atr_v, 0)
            position = {"entry": p, "sl": sl, "tp": tp, "date": dt}
            hold_days = 0

    if position is not None:
        p  = _safe_float(close.iloc[-1])
        dt = str(df.index[-1])[:10]
        gain = round((p - position["entry"]) / position["entry"] * 100, 2)
        results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                        "entry": position["entry"], "exit": p,
                        "date_in": position["date"], "date_out": dt + " (open)",
                        "hold": hold_days, "exit_reason": "still open"})
        equity.append(equity[-1] * (1 + gain / 100))

    if not results:
        return None, None, None

    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr     = round(len(wins) / len(results) * 100, 1)
    avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
    avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
    exp    = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)
    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)
    pk = 100.0; max_dd = 0; cur = 100.0
    for r in results:
        cur *= (1 + r["gain"] / 100)
        if cur > pk: pk = cur
        dd = (cur - pk) / pk * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)
    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out:
            cur_streak += 1
        else:
            cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)
    if wr >= 60 and exp > 0.5 and pf >= 1.5: rating = "A+"
    elif wr >= 55 and exp > 0 and pf >= 1.2: rating = "A"
    elif wr >= 50 and exp > 0: rating = "B"
    elif wr >= 45: rating = "C"
    else: rating = "D"

    stats = {
        "total": len(results), "wins": len(wins), "losses": len(losses),
        "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
        "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
        "max_win_streak": max_win_streak, "max_loss_streak": max_loss_streak,
        "rating": rating, "equity": equity,
    }
    return results, None, stats  # No chart for legacy


def _run_lab_backtest(code, period, strategy):
    """Jalankan backtest v2 — realistic: next-bar entry, gap handling, biaya IDX.
    Return (results, chart_buf, stats).
    """
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None, None, None

    close  = df["Close"].squeeze()
    high   = df["High"].squeeze()
    low    = df["Low"].squeeze()
    opn    = df["Open"].squeeze()
    vol    = df["Volume"].squeeze()

    # ── Pre-compute indikator ────────────────────────────────────────
    rsi_s = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    bb_u, bb_l, bb_m = calc_bb(close)
    ema20_s  = close.ewm(span=20,  adjust=False).mean()
    ema50_s  = close.ewm(span=50,  adjust=False).mean()
    ema100_s = close.ewm(span=100, adjust=False).mean()
    ema200_s = close.ewm(span=200, adjust=False).mean()
    atr_s    = calc_atr(df)
    st_s, _, _ = calc_supertrend(df)
    srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
    vol_avg_s = vol.rolling(20).mean()
    adx_s, _, _, _ = calc_adx(df)
    # ── Series untuk swing setups ────────────────────────────────────
    donch_hi20_s  = close.shift(1).rolling(20).max()   # 20-day high exclude today (no lookahead)
    donch_lo10_s  = close.shift(1).rolling(10).min()   # 10-day low exclude today (Turtle exit)
    high20_s      = df["High"].shift(1).rolling(20).max() if "High" in df.columns else donch_hi20_s
    bb_width_s    = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100)
    bb_width_avg_s = bb_width_s.rolling(50).mean()

    results       = []
    equity        = [100.0]
    equity_gross  = [100.0]   # tanpa biaya, untuk perbandingan
    position      = None
    pending_entry = None      # sinyal hari ini, entry besok di open
    hold_days     = 0
    total_costs   = 0.0       # akumulasi biaya %
    MAX_HOLD  = {"3mo": 10, "6mo": 15, "1y": 22, "2y": 30, "3y": 44}.get(period, 22)

    warmup = min(200, len(df) - 20)
    if warmup < 30:
        return None, None, None

    for i in range(warmup, len(df)):
        p     = _safe_float(close.iloc[i])
        o_v   = _safe_float(opn.iloc[i])
        dt    = str(df.index[i])[:10]
        h_v   = _safe_float(high.iloc[i])
        l_v   = _safe_float(low.iloc[i])
        atr_v = _safe_float(atr_s.iloc[i])

        if atr_v != atr_v or atr_v <= 0:
            continue

        # ── Pending entry: masuk di open hari ini ────────────────────
        if pending_entry is not None and position is None:
            entry_price = o_v  # next-bar entry di open
            sl_mult = pending_entry["sl_mult"]
            tp_mult = pending_entry["tp_mult"]
            atr_at_signal = pending_entry["atr"]
            sl = round(entry_price - sl_mult * atr_at_signal, 0)
            tp = round(entry_price + tp_mult * atr_at_signal, 0)
            if sl >= entry_price or tp <= entry_price:
                pending_entry = None
                continue
            position = {"entry": entry_price, "sl": sl, "tp": tp,
                        "date": dt, "raw_entry": entry_price}
            hold_days = 0
            pending_entry = None

        # ── Exit logic ───────────────────────────────────────────────
        if position is not None:
            hold_days += 1
            exit_price = None
            exit_reason = None

            # Gap handling: open melewati SL/TP → fill di open
            if o_v <= position["sl"]:
                exit_price = o_v  # gap down lewat SL
                exit_reason = "gap SL"
            elif o_v >= position["tp"]:
                exit_price = o_v  # gap up lewat TP
                exit_reason = "gap TP"
            elif l_v <= position["sl"]:
                exit_price = position["sl"]
                exit_reason = "hit SL"
            elif h_v >= position["tp"]:
                exit_price = position["tp"]
                exit_reason = "hit TP"
            elif hold_days >= MAX_HOLD:
                exit_price = p
                exit_reason = "max hold"
            else:
                # Strategy-specific exit
                exit_signal = False
                if strategy == "ema_cross":
                    if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                        exit_signal = True
                elif strategy == "rsi_reversal":
                    if _safe_float(rsi_s.iloc[i]) > 65:
                        exit_signal = True
                elif strategy == "macd_momentum":
                    if _safe_float(macd_h.iloc[i]) < 0:
                        exit_signal = True
                elif strategy == "bb_bounce":
                    if p >= _safe_float(bb_u.iloc[i]):
                        exit_signal = True
                elif strategy == "supertrend_follow":
                    if int(st_s.iloc[i]) != 1:
                        exit_signal = True
                elif strategy == "stochrsi_oversold":
                    if _safe_float(srsi_k_s.iloc[i]) > 80:
                        exit_signal = True
                elif strategy == "live_signal":
                    # Exit saat skor berubah negatif (≤ -1)
                    _ls_score = _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u,
                                                ema20_s, ema50_s, ema200_s, st_s, adx_s)
                    if _ls_score <= -1:
                        exit_signal = True
                elif strategy == "pullback_uptrend":
                    # Exit saat harga tutup di bawah EMA20 (trend entry-level support rusak)
                    if p < _safe_float(ema20_s.iloc[i]):
                        exit_signal = True
                elif strategy == "donchian_break":
                    # Turtle exit: close < 10-day Donchian low
                    _dlo10 = _safe_float(donch_lo10_s.iloc[i])
                    if _dlo10 == _dlo10 and p < _dlo10:
                        exit_signal = True
                elif strategy == "breakout_volume":
                    # Exit saat Supertrend flip bearish
                    if int(st_s.iloc[i]) != 1:
                        exit_signal = True
                elif strategy == "weakness_recovery":
                    # Exit saat EMA20 turun kembali di bawah EMA50 (reversal gagal)
                    if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                        exit_signal = True
                if exit_signal:
                    exit_price = p
                    exit_reason = "signal exit"

            if exit_price is not None:
                # Hitung gross & net gain
                gross_gain = round((exit_price - position["entry"]) / position["entry"] * 100, 2)
                _, net_exit, cost_pct = _apply_costs(position["entry"], exit_price)
                net_gain = round((net_exit - position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE))
                                 / (position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)) * 100, 2)
                total_costs += cost_pct
                outcome = "win" if net_gain > 0 else "loss"

                results.append({
                    "outcome": outcome, "gain": net_gain, "gross_gain": gross_gain,
                    "cost": cost_pct, "entry": position["entry"], "exit": exit_price,
                    "date_in": position["date"], "date_out": dt,
                    "hold": hold_days, "exit_reason": exit_reason,
                })
                equity.append(equity[-1] * (1 + net_gain / 100))
                equity_gross.append(equity_gross[-1] * (1 + gross_gain / 100))
                position = None; hold_days = 0
                continue

            continue  # masih hold, skip entry logic

        # ── Entry logic per strategi (sinyal hari ini → entry besok) ──
        entry_signal = False

        if strategy == "ema_cross":
            ema20_now  = _safe_float(ema20_s.iloc[i])
            ema50_now  = _safe_float(ema50_s.iloc[i])
            ema20_prev = _safe_float(ema20_s.iloc[i - 1])
            ema50_prev = _safe_float(ema50_s.iloc[i - 1])
            if ema20_now != ema20_now or ema50_now != ema50_now:
                continue
            if ema20_prev <= ema50_prev and ema20_now > ema50_now:
                vol_now = _safe_float(vol.iloc[i])
                vol_a = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                if vol_a > 0 and vol_now / vol_a >= 0.8:
                    entry_signal = True

        elif strategy == "rsi_reversal":
            rsi_v = _safe_float(rsi_s.iloc[i])
            rsi_prev = _safe_float(rsi_s.iloc[i - 1])
            if rsi_v != rsi_v:
                continue
            if rsi_prev < 30 and rsi_v >= 30 and rsi_v < 40:
                entry_signal = True
            elif rsi_v < 28:
                entry_signal = True

        elif strategy == "macd_momentum":
            mh_now  = _safe_float(macd_h.iloc[i])
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            macd_v  = _safe_float(macd_l.iloc[i])
            msig_v  = _safe_float(macd_sg.iloc[i])
            if mh_now != mh_now:
                continue
            if mh_prev <= 0 and mh_now > 0 and macd_v > msig_v:
                entry_signal = True

        elif strategy == "bb_bounce":
            bbl_v = _safe_float(bb_l.iloc[i])
            rsi_v = _safe_float(rsi_s.iloc[i])
            if bbl_v != bbl_v or rsi_v != rsi_v:
                continue
            if p <= bbl_v * 1.005 and rsi_v < 40:
                entry_signal = True

        elif strategy == "supertrend_follow":
            st_now  = int(st_s.iloc[i])
            st_prev = int(st_s.iloc[i - 1]) if i > 0 else 0
            if st_prev != 1 and st_now == 1:
                entry_signal = True

        elif strategy == "stochrsi_oversold":
            srsi_k = _safe_float(srsi_k_s.iloc[i])
            srsi_d = _safe_float(srsi_d_s.iloc[i])
            srsi_k_prev = _safe_float(srsi_k_s.iloc[i - 1])
            srsi_d_prev = _safe_float(srsi_d_s.iloc[i - 1])
            if srsi_k != srsi_k:
                continue
            if srsi_k < 25 and srsi_k_prev <= srsi_d_prev and srsi_k > srsi_d:
                entry_signal = True

        elif strategy == "live_signal":
            _ls_score = _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u,
                                        ema20_s, ema50_s, ema200_s, st_s, adx_s)
            if _ls_score >= 2:
                entry_signal = True

        elif strategy == "pullback_uptrend":
            # EMA stack bullish + price pullback ke EMA20 + RSI cooled
            _e20  = _safe_float(ema20_s.iloc[i])
            _e50  = _safe_float(ema50_s.iloc[i])
            _e100 = _safe_float(ema100_s.iloc[i])
            _e200 = _safe_float(ema200_s.iloc[i])
            _rsi  = _safe_float(rsi_s.iloc[i])
            _atv  = _safe_float(atr_s.iloc[i])
            if _e20 != _e20 or _e50 != _e50 or _rsi != _rsi:
                continue
            _ema_stack = _e20 > _e50 > _e100 and p > _e20
            _above200  = p > _e200
            _near_ema20 = 0 <= (p - _e20) <= _atv * 1.2
            _vol_ok = (_safe_float(vol.iloc[i]) /
                       (_safe_float(vol_avg_s.iloc[i]) or 1)) <= 2.5
            if _ema_stack and _above200 and _near_ema20 and 38 <= _rsi <= 62 and _vol_ok:
                entry_signal = True

        elif strategy == "donchian_break":
            # Close > 20-day Donchian high + volume ≥1.2x + channel width ≥3%
            _dhi20 = _safe_float(donch_hi20_s.iloc[i])
            if _dhi20 != _dhi20 or _dhi20 <= 0:
                continue
            _dlo20 = _safe_float(close.shift(1).rolling(20).min().iloc[i])
            _ch_width = (_dhi20 - _dlo20) / _dlo20 * 100 if _dlo20 > 0 else 0
            _vol_a = _safe_float(vol_avg_s.iloc[i])
            _vol_r = _safe_float(vol.iloc[i]) / (_vol_a if _vol_a > 0 else 1)
            if p > _dhi20 and _vol_r >= 1.2 and _ch_width >= 3.0:
                entry_signal = True

        elif strategy == "breakout_volume":
            # Close > 20-bar high setelah squeeze + volume ≥1.5x
            _hi20 = _safe_float(high20_s.iloc[i])
            _bw   = _safe_float(bb_width_s.iloc[i])
            _bwa  = _safe_float(bb_width_avg_s.iloc[i])
            _vol_a = _safe_float(vol_avg_s.iloc[i])
            _vol_r = _safe_float(vol.iloc[i]) / (_vol_a if _vol_a > 0 else 1)
            if _hi20 != _hi20 or _bwa != _bwa:
                continue
            # Cek squeeze di 5-10 bar lalu
            _was_squeeze = False
            if i >= 10 and _bwa > 0:
                _past_bw = _safe_float(bb_width_s.iloc[i - 5:i - 1].mean())
                _was_squeeze = _past_bw < _bwa * 0.85
            if p > _hi20 and _vol_r >= 1.5 and _was_squeeze:
                entry_signal = True

        elif strategy == "weakness_recovery":
            # Koreksi ≥5% dari 20-bar high + EMA20 baru saja golden cross EMA50 (≤7 bar)
            _hi20 = _safe_float(high20_s.iloc[i]) if "High" in df.columns else p
            _e20  = _safe_float(ema20_s.iloc[i])
            _e50  = _safe_float(ema50_s.iloc[i])
            if _hi20 != _hi20 or _e20 != _e20 or _e50 != _e50:
                continue
            _depth = (_hi20 - p) / _hi20 * 100 if _hi20 > 0 else 0
            _has_weakness = _depth >= 5.0
            # Cek fresh golden cross dalam 7 bar terakhir
            _fresh_cross = False
            for _k in range(1, min(8, i)):
                _c = _safe_float(ema20_s.iloc[i - _k]) > _safe_float(ema50_s.iloc[i - _k])
                _pr = _safe_float(ema20_s.iloc[i - _k - 1]) > _safe_float(ema50_s.iloc[i - _k - 1])
                if _c and not _pr:
                    _fresh_cross = True
                    break
            if _has_weakness and _fresh_cross and p > _e20 > _e50:
                entry_signal = True

        if entry_signal and i + 1 < len(df):
            sl_mult = 1.5
            tp_mult = {
                "ema_cross":          2.5,
                "supertrend_follow":  2.5,
                "live_signal":        2.5,
                "donchian_break":     3.0,   # trend following = TP lebih jauh
                "breakout_volume":    2.5,
                "pullback_uptrend":   2.0,
                "weakness_recovery":  2.0,
            }.get(strategy, 2.0)
            pending_entry = {"sl_mult": sl_mult, "tp_mult": tp_mult, "atr": atr_v, "signal_date": dt}

    # ── Close posisi terakhir ────────────────────────────────────────
    if position is not None:
        p  = _safe_float(close.iloc[-1])
        dt = str(df.index[-1])[:10]
        gross_gain = round((p - position["entry"]) / position["entry"] * 100, 2)
        _, net_exit, cost_pct = _apply_costs(position["entry"], p)
        net_gain = round((net_exit - position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE))
                         / (position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)) * 100, 2)
        total_costs += cost_pct
        results.append({
            "outcome": "win" if net_gain > 0 else "loss", "gain": net_gain,
            "gross_gain": gross_gain, "cost": cost_pct,
            "entry": position["entry"], "exit": p,
            "date_in": position["date"], "date_out": dt + " (open)",
            "hold": hold_days, "exit_reason": "still open",
        })
        equity.append(equity[-1] * (1 + net_gain / 100))
        equity_gross.append(equity_gross[-1] * (1 + gross_gain / 100))

    if not results:
        return None, None, None

    # ── Statistik ────────────────────────────────────────────────────
    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr     = round(len(wins) / len(results) * 100, 1)
    avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
    avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
    exp    = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

    # Gross return (tanpa biaya)
    eq_gross_final = 100.0
    for r in results:
        eq_gross_final *= (1 + r["gross_gain"] / 100)
    gross_return = round(eq_gross_final - 100, 2)

    # Net return (dengan biaya)
    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)

    cost_impact = round(gross_return - total_return, 2)

    # Trades per month
    if len(df) >= 2:
        first_date = df.index[warmup]
        last_date  = df.index[-1]
        months = max((last_date - first_date).days / 30.44, 1)
        trades_per_month = round(len(results) / months, 1)
    else:
        trades_per_month = 0

    pk = 100.0; max_dd = 0; cur = 100.0
    for r in results:
        cur *= (1 + r["gain"] / 100)
        if cur > pk: pk = cur
        dd = (cur - pk) / pk * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)

    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out:
            cur_streak += 1
        else:
            cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)

    # ── Risk-adjusted metrics & honest rating ──────────────────────
    _risk = _compute_risk_metrics_and_rating(results, wr, exp, total_return, max_dd)

    stats = {
        "total": len(results), "wins": len(wins), "losses": len(losses),
        "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
        "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
        "max_win_streak": max_win_streak, "max_loss_streak": max_loss_streak,
        "equity": equity,
        # v2 additions
        "gross_return": gross_return, "cost_impact": cost_impact,
        "total_costs": round(total_costs, 2), "trades_per_month": trades_per_month,
        "equity_gross": equity_gross,
        # risk-adjusted
        **_risk,
    }

    # ── Generate chart ───────────────────────────────────────────────
    fig, axes = plt.subplots(3, 1, figsize=(14, 8),
                             gridspec_kw={"height_ratios": [3, 1, 1]}, sharex=False)
    strat_name = LAB_STRATEGIES[strategy]["name"]
    fig.suptitle(f"Strategy Lab v2 — {code.upper()} ({period}) — {strat_name}\n"
                 f"Incl. biaya IDX: buy {IDX_FEE_BUY*100:.2f}% + sell {IDX_FEE_SELL*100:.2f}% + slippage {IDX_SLIPPAGE*100:.2f}%",
                 fontsize=12, fontweight="bold")

    # Panel 1: Equity curve (gross vs net)
    ax1 = axes[0]
    eq_x = list(range(len(equity)))
    ax1.fill_between(eq_x, 100, equity, where=[e >= 100 for e in equity],
                     alpha=0.15, color="#00c853")
    ax1.fill_between(eq_x, 100, equity, where=[e < 100 for e in equity],
                     alpha=0.15, color="#f44336")
    ax1.plot(eq_x, equity, color="#1976d2", linewidth=1.5, label=f"Net ({total_return:+.1f}%)")
    # Gross equity overlay
    eq_gx = list(range(len(equity_gross)))
    ax1.plot(eq_gx, equity_gross, color="#888888", linewidth=1, linestyle="--",
             alpha=0.6, label=f"Gross ({gross_return:+.1f}%)")
    ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
    ax1.set_ylabel("Equity (%)", fontsize=10)
    ax1.set_title(f"Modal 100% → Net {equity[-1]:.1f}% (biaya total ~{cost_impact:+.1f}%)",
                  fontsize=11)
    ax1.legend(loc="upper left", fontsize=8)
    ax1.grid(True, alpha=0.3)
    for j, r in enumerate(results):
        c = "#00c853" if r["outcome"] == "win" else "#f44336"
        ax1.plot(j + 1, equity[j + 1], marker="^", color=c, markersize=6, alpha=0.7)

    # Panel 2: Per-trade gain/loss (net)
    ax2 = axes[1]
    gains = [r["gain"] for r in results]
    ax2.bar(range(len(gains)), gains,
            color=["#00c853" if g > 0 else "#f44336" for g in gains], width=0.8)
    ax2.axhline(0, color="gray", linewidth=0.8)
    ax2.set_ylabel("Net Gain %", fontsize=9)
    ax2.set_title("Per-Trade Return (setelah biaya)", fontsize=10)
    ax2.grid(True, alpha=0.3)

    # Panel 3: Drawdown
    ax3 = axes[2]
    pk_c = equity[0]; dds = []
    for ev in equity:
        if ev > pk_c: pk_c = ev
        dds.append((ev - pk_c) / pk_c * 100)
    ax3.fill_between(range(len(dds)), 0, dds, color="#f44336", alpha=0.3)
    ax3.plot(range(len(dds)), dds, color="#f44336", linewidth=1)
    ax3.set_ylabel("Drawdown %", fontsize=9)
    ax3.set_xlabel("Trade #", fontsize=9)
    ax3.grid(True, alpha=0.3)

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return results, buf, stats


def _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u, ema20_s, ema50_s, ema200_s, st_s, adx_s):
    """Simplified replica of generate_signal scoring untuk backtest.
    Return: integer score (≥+2 = BUY, ≤-2 = SELL).
    """
    score = 0
    p = _safe_float(close.iloc[i])

    # EMA trend
    e20 = _safe_float(ema20_s.iloc[i])
    e50 = _safe_float(ema50_s.iloc[i])
    e200 = _safe_float(ema200_s.iloc[i])
    if p > e20 > e50: score += 1
    elif p < e20 < e50: score -= 1
    if p > e200: score += 1
    elif p < e200: score -= 1

    # RSI
    rsi_v = _safe_float(rsi_s.iloc[i])
    if rsi_v == rsi_v:
        if rsi_v < 30: score += 1
        elif rsi_v > 70: score -= 1

    # MACD histogram
    mh = _safe_float(macd_h.iloc[i])
    if mh == mh:
        if i > 0:
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            if mh_prev == mh_prev:
                if mh_prev <= 0 and mh > 0: score += 1
                elif mh_prev >= 0 and mh < 0: score -= 1

    # Bollinger Band
    bbl = _safe_float(bb_l.iloc[i])
    bbu = _safe_float(bb_u.iloc[i])
    if bbl == bbl and bbu == bbu:
        if p <= bbl * 1.005: score += 1
        elif p >= bbu * 0.995: score -= 1

    # Supertrend
    try:
        st_v = int(st_s.iloc[i])
        if st_v == 1: score += 1
        else: score -= 1
    except (ValueError, TypeError):
        pass

    # ADX (trend strength bonus)
    adx_v = _safe_float(adx_s.iloc[i])
    if adx_v == adx_v and adx_v > 25:
        if score > 0: score += 1
        elif score < 0: score -= 1

    return score


def _lab_compare_chart(code, period, all_stats):
    """Generate perbandingan equity curve semua strategi yang sudah ditest."""
    fig, axes = plt.subplots(2, 1, figsize=(14, 7),
                             gridspec_kw={"height_ratios": [3, 2]}, sharex=False)
    fig.suptitle(f"Strategy Lab — Perbandingan {code.upper()} ({period})",
                 fontsize=13, fontweight="bold")

    colors = ["#1976d2", "#00c853", "#ff9800", "#e040fb", "#00bcd4", "#f44336",
              "#7c4dff", "#ffeb3b"]

    # Panel 1: Equity overlay
    ax1 = axes[0]
    for idx, (strat_key, st) in enumerate(all_stats.items()):
        eq = st["equity"]
        c = colors[idx % len(colors)]
        label = LAB_STRATEGIES[strat_key]["name"]
        ax1.plot(range(len(eq)), eq, color=c, linewidth=1.5,
                 label=f"{label} ({eq[-1]:.1f}%)")
    ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
    ax1.set_ylabel("Equity (%)", fontsize=10)
    ax1.set_title("Equity Curve Overlay", fontsize=11)
    ax1.legend(loc="upper left", fontsize=7, ncol=2)
    ax1.grid(True, alpha=0.3)

    # Panel 2: Bar chart comparison
    ax2 = axes[1]
    strat_names = [LAB_STRATEGIES[k]["name"][:15] for k in all_stats]
    returns = [all_stats[k]["total_return"] for k in all_stats]
    bar_c = ["#00c853" if r > 0 else "#f44336" for r in returns]
    bars = ax2.bar(range(len(strat_names)), returns, color=bar_c, width=0.6)
    ax2.set_xticks(range(len(strat_names)))
    ax2.set_xticklabels(strat_names, rotation=30, ha="right", fontsize=8)
    ax2.set_ylabel("Total Return %", fontsize=9)
    ax2.set_title("Perbandingan Return", fontsize=10)
    ax2.axhline(0, color="gray", linewidth=0.8)
    ax2.grid(True, alpha=0.3, axis="y")
    for bar, val in zip(bars, returns):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                 f"{val:+.1f}%", ha="center", va="bottom" if val >= 0 else "top",
                 fontsize=8, fontweight="bold")

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


class LabView(ui.View):
    def __init__(self, code: str, period: str):
        super().__init__(timeout=600)
        self.code = code
        self.period = period
        self.tested = {}  # {strategy_key: stats}

        opts = [discord.SelectOption(
            label=s["name"], value=k, description=s["desc"][:100], emoji=s["emoji"]
        ) for k, s in LAB_STRATEGIES.items()]
        self.select = ui.Select(placeholder="Pilih strategi untuk backtest...",
                                options=opts, min_values=1, max_values=1)
        self.select.callback = self.on_select
        self.add_item(self.select)

    @ui.button(label="📊 Bandingkan Semua", style=discord.ButtonStyle.success, row=2)
    async def compare_btn(self, interaction: discord.Interaction, button: ui.Button):
        if len(self.tested) < 2:
            await interaction.response.send_message(
                "⚠️ Pilih minimal **2 strategi** dulu untuk dibandingkan!", ephemeral=True)
            return
        await interaction.response.defer(thinking=True)
        buf = await asyncio.to_thread(_lab_compare_chart, self.code, self.period, self.tested)
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        e = discord.Embed(
            title=f"🔬 Strategy Lab — Perbandingan {self.code} ({self.period})",
            description=f"**{len(self.tested)} strategi** diuji | Klik strategi lain untuk menambah",
            color=0x7c4dff, timestamp=datetime.now())

        # Ranking table — format 1 baris compact supaya tidak melebihi 1024 char
        ranked = sorted(self.tested.items(), key=lambda x: x[1]["total_return"], reverse=True)
        table_lines = []
        medals = ["🥇", "🥈", "🥉"]
        for idx, (k, st) in enumerate(ranked):
            medal = medals[idx] if idx < 3 else f"`#{idx+1}`"
            sname = LAB_STRATEGIES[k]["name"][:20]  # cap nama agar tidak terlalu panjang
            table_lines.append(
                f"{medal} **{sname}** — {st['total_return']:+.1f}% | "
                f"WR {st['wr']}% | DD {st['max_dd']}% | **{st['rating']}**")
        e.add_field(name="🏆 Ranking", value=_trunc("\n".join(table_lines)), inline=False)

        # Best strategy recommendation
        best_k, best_st = ranked[0]
        best_name = LAB_STRATEGIES[best_k]["name"]
        e.add_field(name="💡 Rekomendasi",
                    value=f"**{best_name}** memberikan return terbaik {best_st['total_return']:+.2f}% "
                          f"dengan win rate {best_st['wr']}% dan max drawdown {best_st['max_dd']}%.\n"
                          f"⚠️ Past performance ≠ future results.",
                    inline=False)
        e.set_footer(text=f"Orion v2.0.6 • Strategy Lab • {now_str}")

        await interaction.followup.send(
            embed=e, file=discord.File(buf, f"lab_compare_{self.code}.png"))

    @ui.button(label="🔄 Test Semua (6 Strategi)", style=discord.ButtonStyle.primary, row=2)
    async def test_all_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        for strat_key in LAB_STRATEGIES:
            if strat_key not in self.tested:
                _, _, stats = await asyncio.to_thread(
                    _run_lab_backtest, self.code, self.period, strat_key)
                if stats:
                    self.tested[strat_key] = stats

        if len(self.tested) < 2:
            await interaction.followup.send(
                f"⚠️ Tidak cukup data untuk backtest **{self.code}** dalam {self.period}.")
            return

        buf = await asyncio.to_thread(_lab_compare_chart, self.code, self.period, self.tested)
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        e = discord.Embed(
            title=f"🔬 Strategy Lab — {self.code} ({self.period}) — Semua Strategi",
            description=f"**{len(self.tested)}/{len(LAB_STRATEGIES)} strategi** berhasil ditest",
            color=0x7c4dff, timestamp=datetime.now())

        ranked = sorted(self.tested.items(), key=lambda x: x[1]["total_return"], reverse=True)
        medals = ["🥇", "🥈", "🥉"]
        # Tampilkan semua sebagai satu field tabel compact
        rank_lines = []
        for idx, (k, st) in enumerate(ranked):
            medal = medals[idx] if idx < 3 else f"`#{idx+1}`"
            sname = LAB_STRATEGIES[k]["name"][:20]
            rank_lines.append(
                f"{medal} **{sname}** — {st['total_return']:+.1f}% | "
                f"WR {st['wr']}% | DD {st['max_dd']}% | **{st['rating']}**")
        e.add_field(name="🏆 Ranking Semua Strategi",
                    value=_trunc("\n".join(rank_lines)), inline=False)

        best_k, best_st = ranked[0]
        e.add_field(name="💡 Strategi Terbaik",
                    value=f"**{LAB_STRATEGIES[best_k]['name']}** — "
                          f"return {best_st['total_return']:+.2f}%, WR {best_st['wr']}%, "
                          f"PF {best_st['pf']}x\n⚠️ Past performance ≠ future results.",
                    inline=False)
        e.set_footer(text=f"Orion v2.0.6 • Strategy Lab • {now_str}")

        await interaction.followup.send(
            embed=e, file=discord.File(buf, f"lab_all_{self.code}.png"))

    async def on_select(self, interaction: discord.Interaction):
        strat_key = self.select.values[0]
        strat = LAB_STRATEGIES[strat_key]
        await interaction.response.defer(thinking=True)

        results, chart_buf, stats = await asyncio.to_thread(
            _run_lab_backtest, self.code, self.period, strat_key)

        if not results:
            await interaction.followup.send(
                f"⚠️ Tidak cukup sinyal **{strat['name']}** untuk {self.code} dalam {self.period}.")
            return

        self.tested[strat_key] = stats
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        exit_reasons = {}
        for r in results:
            reason = r.get("exit_reason", "unknown")
            exit_reasons[reason] = exit_reasons.get(reason, 0) + 1
        reason_text = " | ".join([f"{k}: {v}" for k, v in exit_reasons.items()])

        color = 0x00c853 if stats["wr"] >= 55 else 0xffc107 if stats["wr"] >= 45 else 0xf44336

        e = discord.Embed(
            title=f"🔬 Lab: {strat['emoji']} {strat['name']} — {self.code} ({self.period})",
            description=f"{strat['desc']}\n{stats['total']} sinyal | SL 1.5x ATR | Incl. biaya IDX ~0.55%/trade",
            color=color, timestamp=datetime.now())

        e.add_field(name="📈 Statistik", value=(
            f"Total trade: **{stats['total']}**\n"
            f"Win: **{stats['wins']}** | Loss: **{stats['losses']}**\n"
            f"Win Rate: **{stats['wr']}%**\n"
            f"Profit Factor: **{stats['pf']}x**\n"
            f"Avg Hold: **{stats['avg_hold']} hari**"), inline=True)

        _rr_str = f"1:{round(abs(stats['avg_g']/stats['avg_l']),2)}" if stats['avg_l'] else "N/A"
        _cost_line = ""
        if "gross_return" in stats:
            _cost_line = (f"Gross Return: **{stats['gross_return']:+.2f}%**\n"
                         f"Biaya IDX: **{stats['cost_impact']:+.2f}%** ({stats['trades_per_month']:.1f} trades/bln)\n")
        e.add_field(name="💰 Return & Risk", value=(
            f"{_cost_line}"
            f"Net Return: **{stats['total_return']:+.2f}%**\n"
            f"Avg Gain: **+{stats['avg_g']}%** | Avg Loss: **{stats['avg_l']}%**\n"
            f"Expected: **{stats['exp']:+.2f}%/trade**\n"
            f"Max Drawdown: **{stats['max_dd']}%**\n"
            f"R:R: **{_rr_str}**"),
            inline=True)

        # Risk-adjusted metrics
        _calmar = stats.get("calmar", 0)
        _sharpe = stats.get("sharpe_simple", 0)
        _sortino = stats.get("sortino_simple", 0)
        _sq = stats.get("sample_quality", "?")
        _sv = stats.get("survivability", "?")
        _sq_icon = "🟢" if _sq == "OK" else "🟡" if _sq in ("BORDERLINE", "WEAK") else "🔴"
        _sv_icon = "🟢" if _sv == "GOOD" else "🟡" if _sv == "ACCEPTABLE" else "🟠" if _sv == "RISKY" else "🔴"

        e.add_field(name="⚖️ Risk-Adjusted", value=(
            f"Calmar: **{_calmar:.2f}** {'🔥' if _calmar >= 2 else ''}\n"
            f"Sharpe: **{_sharpe:.2f}** | Sortino: **{_sortino:.2f}**\n"
            f"Max DD: **{stats['max_dd']}%** {_sv_icon} {_sv}\n"
            f"Sample: **{stats['total']}** trades {_sq_icon} {_sq}"),
            inline=False)

        e.add_field(name="🔥 Streak & Exit", value=(
            f"Win Streak: **{stats['max_win_streak']}** | "
            f"Loss Streak: **{stats['max_loss_streak']}**\n"
            f"Exit: {reason_text}"), inline=False)

        # 5 trade terakhir
        sample = results[-5:]
        trade_lines = [
            f"`{r['date_in']}` {r['entry']:,.0f}→{r['exit']:,.0f} "
            f"({r['hold']}d) {'✅' if r['outcome']=='win' else '❌'} {r['gain']:+.1f}% "
            f"[{r.get('exit_reason','')}]"
            for r in sample]
        e.add_field(name="📋 5 Trade Terakhir",
                    value=_trunc("\n".join(trade_lines)), inline=False)

        # Rating with cap reasons
        _base = stats.get("base_rating", stats["rating"])
        _reasons = stats.get("rating_reasons", [])
        _rating_text = f"**{stats['rating']}**"
        if _base != stats["rating"]:
            _rating_text += f" (base: {_base})"
        if _reasons:
            _rating_text += f"\n⚠️ Capped: {'; '.join(_reasons)}"
        e.add_field(name="⭐ Rating", value=_rating_text, inline=True)
        e.add_field(name="🧪 Tested",
                    value=f"**{len(self.tested)}/{len(LAB_STRATEGIES)}** strategi",
                    inline=True)

        e.set_footer(text=f"Orion v2.0.6 • Strategy Lab v2 • {now_str}")

        if chart_buf:
            await interaction.followup.send(
                embed=e, file=discord.File(chart_buf, f"lab_{strat_key}_{self.code}.png"))
        else:
            await interaction.followup.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# EMBED HELPERS
# ═══════════════════════════════════════════════════════════════════════════════
def _trunc(text: str, n: int = 1024) -> str:
    """Truncate embed field value agar tidak melebihi batas Discord (1024 char)."""
    if len(text) <= n:
        return text
    return text[:n - 3] + "…"

# ═══════════════════════════════════════════════════════════════════════════════
# EMBED BUILDERS
# ═══════════════════════════════════════════════════════════════════════════════
def score_bar(score):
    filled = int(score/10)
    icons = {range(0,30):"🟥", range(30,50):"🟨", range(50,70):"🟩", range(70,101):"🟩"}
    icon = next((v for k,v in icons.items() if int(score) in k), "⬜")
    return f"{icon*filled}{'⬜'*(10-filled)} {score:.0f}%"

def score_label(score):
    """Label kualitas Skor TA — beri user baseline untuk interpretasi."""
    if score >= 75: return "Sangat Kuat"
    if score >= 60: return "Kuat"
    if score >= 50: return "Sedang"
    if score >= 40: return "Lemah"
    return "Sangat Lemah"

def confluence_bar(c, total=12):
    filled = c; empty = total - c
    icon = "🟢" if c >= 8 else "🟡" if c >= 5 else "🔴"
    return f"{icon*filled}{'⬜'*empty} {c}/{total}"

def risk_bar(risk_score):
    """Render risk meter bar 0-100."""
    filled = int(risk_score / 10)
    if risk_score <= 25: icon = "🟩"
    elif risk_score <= 45: icon = "🟨"
    elif risk_score <= 65: icon = "🟧"
    else: icon = "🟥"
    return f"{icon * filled}{'⬜' * (10 - filled)} {risk_score}/100"

def _fmt_rupiah_short(val):
    """Format Rupiah singkat: jt / M / T."""
    sign = "+" if val > 0 else ""
    av = abs(val)
    if av >= 1e12:   return f"{sign}{val/1e12:.1f}T"
    if av >= 1e9:    return f"{sign}{val/1e9:.1f}M"
    if av >= 1e6:    return f"{sign}{val/1e6:.1f}jt"
    return f"{sign}{val:,.0f}"

def signal_embed(r):
    """Concise decision-ready swing signal embed (v2.0.6)."""
    s = r["signal"]
    c = (0x00e676 if "STRONG BUY" in s else 0x43aa2a if "BUY" in s
         else 0xff1744 if "STRONG SELL" in s else 0xd163a7 if "SELL" in s else 0xe8af34)
    now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    setup = r.get("swing_setup")
    sb = r.get("swing_build")
    _chg = r.get("price_chg", 0)
    _chg_pct = r.get("price_chg_pct", 0)
    _chg_icon = "🟢 +" if _chg > 0 else "🔴 " if _chg < 0 else "⚪ "

    # ── Title + Description ──────────────────────────────────────────────
    if setup:
        _ct = setup.get("counter_trend") or bool(r.get("counter_trend_warnings"))
        _ct_badge = "  ⚠️ COUNTER-TREND" if _ct else ""
        e = discord.Embed(
            title=f"📊 SWING SETUP — {r['code']}{_ct_badge}",
            description=(
                f"**Harga:** Rp {r['price']:,.0f} ({_chg_icon}{_chg:,.0f} / {_chg_pct:+.2f}%)\n"
                f"**Setup:** {setup['setup_name']}  |  **Quality:** {setup['quality']}/100\n"
                f"**Bias:** {s}  |  **Horizon:** {setup['holding_days'][0]}–{setup['holding_days'][1]} hari"
                + (f"\n_⚠️ Setup melawan tren mayor — kurangi size, SL ketat_" if _ct else "")),
            color=c, timestamp=datetime.now())

        # ── Entry / SL / TP ──────────────────────────────────────────────
        sltp = sb["sltp"]
        size = sb["size"]
        direction_bull = setup["direction"] == "bullish"
        entry_lo = setup.get("entry_zone_lo", r["price"])
        entry_hi = setup.get("entry_zone_hi", r["price"])
        if entry_lo != entry_hi:
            entry_str = f"Rp {entry_lo:,.0f} _(limit ideal)_  |  maks Rp {entry_hi:,.0f}"
        else:
            entry_str = f"Rp {entry_lo:,.0f}"

        sl_pct = abs(r["price"] - sltp["sl"]) / r["price"] * 100
        tp1_pct = abs(sltp["tp1"] - r["price"]) / r["price"] * 100
        tp2_pct = abs(sltp["tp2"] - r["price"]) / r["price"] * 100

        if direction_bull:
            e.add_field(name="💰 Entry & Risk Plan", value=(
                f"🎯 **Entry Ideal:** {entry_str}\n"
                f"🛡️ **Stop Loss:** Rp {sltp['sl']:,.0f} (-{sl_pct:.1f}%) _{sltp['sl_reason']}_\n"
                f"🎯 **TP1:** Rp {sltp['tp1']:,.0f} (+{tp1_pct:.1f}%) _{sltp['tp1_reason']}_ → exit 50%\n"
                f"🎯 **TP2:** Rp {sltp['tp2']:,.0f} (+{tp2_pct:.1f}%) _{sltp['tp2_reason']}_ → trail sisa\n"
                f"📐 **R:R = 1 : {sltp['rr']}**"),
                inline=False)
        else:
            e.add_field(name="💰 Entry & Risk Plan", value=(
                f"⚠️ **Bounce Zone:** {entry_str}\n"
                f"🛡️ **Stop Loss:** Rp {sltp['sl']:,.0f} (+{sl_pct:.1f}%) _{sltp['sl_reason']}_\n"
                f"🎯 **TP1:** Rp {sltp['tp1']:,.0f} (-{tp1_pct:.1f}%) _{sltp['tp1_reason']}_\n"
                f"🎯 **TP2:** Rp {sltp['tp2']:,.0f} (-{tp2_pct:.1f}%) _{sltp['tp2_reason']}_\n"
                f"📐 **R:R = 1 : {sltp['rr']}**"),
                inline=False)

        # ── Setup Checklist ──────────────────────────────────────────────
        check = setup.get("checklist", [])
        if check:
            passed = sum(1 for _, ok, _ in check if ok)
            cl_lines = []
            for label, ok, detail in check:
                icon = "✅" if ok else "⚠️"
                line = f"{icon} {label}"
                if detail:
                    line += f" _({detail})_"
                cl_lines.append(line)
            e.add_field(
                name=f"📋 Setup Checklist ({passed}/{len(check)})",
                value="\n".join(cl_lines), inline=False)

        # ── Trend Profile (per-emiten trend-following diagnostics) ──────
        _tp = r.get("trend_profile") or {}
        _ti = r.get("trendiness") or {}
        if _tp.get("state") and _tp["state"] != "UNKNOWN":
            _state = _tp.get("state", "")
            _state_label = _tp.get("label", _state.replace("_", " ").title())
            _slope_pct = _tp.get("slope_pct")
            _dist_atr = _tp.get("dist_ema200_atr")
            _hh_count = _tp.get("hh_count")
            _hl_count = _tp.get("hl_count")
            _days_200 = _tp.get("days_above_200")

            # State icon
            _state_icon = ("🟢" if "UPTREND" in _state else
                           "🔴" if "DOWNTREND" in _state else "🟡")

            tp_lines = [f"{_state_icon} **State:** {_state_label}"]

            _diag_parts = []
            if _slope_pct is not None:
                _diag_parts.append(f"EMA50 slope {_slope_pct:+.1f}%")
            if _dist_atr is not None:
                _diag_parts.append(f"dist EMA200 {_dist_atr:+.1f} ATR")
            if _hh_count is not None and _hl_count is not None:
                _diag_parts.append(f"HH/HL {_hh_count}/{_hl_count}")
            if _days_200:
                _diag_parts.append(f"{_days_200}d > EMA200")
            if _diag_parts:
                tp_lines.append("• " + " • ".join(_diag_parts))

            # Trendiness score bar
            _t_score = _ti.get("score", 50)
            _t_label = _ti.get("label", "MIXED")
            _t_icon = ("✅" if _t_label == "TRENDY" else
                       "⚠️" if _t_label == "MIXED" else "❌")
            _avg_len = _ti.get("avg_trend_len")
            _t_line = f"{_t_icon} **Trendiness:** {_t_score}/100 ({_t_label})"
            if _avg_len:
                _t_line += f" • avg episode {_avg_len:.0f}d"
            tp_lines.append(_t_line)

            e.add_field(name="📈 Trend Profile",
                        value="\n".join(tp_lines), inline=False)

        # ── IDX Context ──────────────────────────────────────────────────
        idx_lines = []
        _ff = r.get("foreign_flow_label", "N/A")
        idx_lines.append(f"• Arus Dana 5D: {_ff}")
        _rs = r.get("relative_strength") or {}
        if _rs.get("sector"):
            idx_lines.append(
                f"• Sektor: {_rs['sector'].title()} "
                f"(RS vs sektor {_rs['rs_diff']:+.1f}%, {_rs['label']})")
        _ara = r.get("ara_arb") or {}
        if _ara.get("note"):
            idx_lines.append(f"• {_ara['note']}")
        else:
            idx_lines.append("• ARA/ARB: aman")
        idx_lines.append(
            f"• Likuiditas: {r.get('liquidity_grade', 'N/A')} "
            f"(Rp {r.get('avg_turnover', 0)/1e9:.1f}M/hari)")
        e.add_field(name="📊 Context IDX", value="\n".join(idx_lines), inline=False)

        # ── Position Sizing ──────────────────────────────────────────────
        if size.get("valid") or size.get("shares", 0) > 0:
            cap_label = f"Rp {SWING_DEFAULT_CAPITAL/1e6:.0f} jt"
            e.add_field(name="💼 Sizing (risiko 1%)", value=(
                f"• Size: **{size['lots']} lot** ({size['shares']:,} lembar) "
                f"= Rp {size['size_value']/1e6:.1f} jt ({size['size_pct']:.1f}% capital)\n"
                f"• Worst-case loss: Rp {size['risk_amount']/1e3:,.0f} rb "
                f"per {cap_label} capital\n"
                f"• Earliest exit: **T+2** dari entry"),
                inline=False)

    else:
        # No setup found — fallback ke simple info embed
        conf = r.get("confluence", 0)
        conf_label = ("✅ Tinggi" if conf >= 8 else "⚠️ Sedang" if conf >= 5 else "❌ Rendah")
        rs = r.get("risk_score", 50)
        rl = r.get("risk_level", "🟡 SEDANG")
        e = discord.Embed(
            title=f"📊 Signal — {r['code']}",
            description=(
                f"**Harga:** Rp {r['price']:,.0f} ({_chg_icon}{_chg:,.0f} / {_chg_pct:+.2f}%)\n"
                f"**Sinyal:** {s}  (skor {r['score']:.0f}%)\n"
                f"**Confluence:** {confluence_bar(conf)}  {conf_label}\n"
                f"**Risk:** {risk_bar(rs)}  {rl}\n"
                f"_Tidak ada swing setup yang terdeteksi saat ini._"),
            color=c, timestamp=datetime.now())

        # Best entry / Watch Level — context-aware
        _sig_upper = s.upper()
        if "BUY" in _sig_upper:
            _be_name = "🎯 Best Entry"
            be = r.get("best_entry", r["price"])
            be_reason = r.get("best_entry_reason", "")
            sl_pct = abs(r["price"] - r["sl"]) / r["price"] * 100 if r.get("sl") else 0
            e.add_field(name=_be_name, value=(
                f"**Rp {be:,.0f}** _{be_reason}_\n"
                f"SL: Rp {r['sl']:,.0f} (-{sl_pct:.1f}%) | "
                f"TP1: Rp {r['tp1']:,.0f} | TP2: Rp {r['tp2']:,.0f} | "
                f"R:R 1:{r['rr']}"),
                inline=False)
        else:
            # HOLD / SKIP / SELL — tampilkan level support / EMA20 sebagai watch level
            # Prioritas: support terdekat di bawah harga, lalu EMA20
            _supports = r.get("support", [])
            _price = r["price"]
            _ema20 = r.get("ema20", 0)
            _ns = max([s for s in _supports if s < _price], default=None)
            if _ns:
                _watch_level = _ns
                _watch_reason = f"Support terdekat — tunggu bounce/close di atas sini"
            elif _ema20 and _ema20 < _price:
                _watch_level = round(_ema20, 0)
                _watch_reason = "EMA20 — area pullback untuk potensi entry"
            else:
                _watch_level = round(_ema20, 0) if _ema20 else _price
                _watch_reason = "EMA20"
            e.add_field(name="👀 Watch Level", value=(
                f"**Rp {_watch_level:,.0f}** _{_watch_reason}_\n"
                f"_Belum ada setup — pantau breakout atau pullback ke level ini_"),
                inline=False)

        # Trend profile ringkas (penting kalau setup tidak ketemu)
        _tp = r.get("trend_profile") or {}
        _ti = r.get("trendiness") or {}
        if _tp.get("state") and _tp["state"] != "UNKNOWN":
            _state_label = _tp.get("label", _tp["state"].replace("_", " ").title())
            _state_icon = ("🟢" if "UPTREND" in _tp["state"] else
                           "🔴" if "DOWNTREND" in _tp["state"] else "🟡")
            _t_score = _ti.get("score", 50)
            _t_label = _ti.get("label", "MIXED")
            _t_icon = ("✅" if _t_label == "TRENDY" else
                       "⚠️" if _t_label == "MIXED" else "❌")
            e.add_field(name="📈 Trend Profile", value=(
                f"{_state_icon} {_state_label}  |  "
                f"{_t_icon} Trendiness {_t_score}/100 ({_t_label})"),
                inline=False)

        # IDX context ringkas
        _ff = r.get("foreign_flow_label", "N/A")
        _rs = r.get("relative_strength") or {}
        _rs_str = f"{_rs['sector'].title()} {_rs['label']}" if _rs.get("sector") else "N/A"
        e.add_field(name="📊 IDX Context", value=(
            f"Arus Dana: {_ff} | Sektor: {_rs_str} | "
            f"Likuiditas: {r.get('liquidity_grade', 'N/A')}"),
            inline=False)

    # ── Warnings (selalu tampilkan) ──────────────────────────────────────
    if r.get("warnings"):
        e.add_field(name="⚠️ Peringatan",
                    value="\n".join([f"• {w}" for w in r["warnings"][:6]]),
                    inline=False)

    e.set_footer(text=(
        f"Orion v2.0.6 • {now} • "
        f"Klik 🔎 Detail utk breakdown lengkap • "
        f"⚠️ Edukatif, bukan saran investasi"))
    return e


def signal_detail_embed(r):
    """Verbose indicator breakdown embed (old signal_embed, now under Detail button)."""
    s=r["signal"]
    c=(0x00e676 if "STRONG BUY" in s else 0x43aa2a if "BUY" in s
       else 0xff1744 if "STRONG SELL" in s else 0xd163a7 if "SELL" in s else 0xe8af34)
    now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    conf  = r.get("confluence", 0)
    conf_label = ("✅ Tinggi" if conf >= 8 else "⚠️ Sedang" if conf >= 5 else "❌ Rendah")
    adx_warn = "\n⚠️ **ADX < 20 — Pasar Sideways, sinyal rawan false!**" if r["adx"] < 20 else ""

    # v1.6: Risk level in title color override
    rs = r.get("risk_score", 50)
    rl = r.get("risk_level", "🟡 SEDANG")

    _chg = r.get("price_chg", 0)
    _chg_pct = r.get("price_chg_pct", 0)
    _chg_icon = "🟢 +" if _chg > 0 else "🔴 " if _chg < 0 else "⚪ "
    _ld = r.get("last_date", "")
    _harga_line = (f"**Harga Close:** Rp {r['price']:,.0f} "
                   f"({_chg_icon}{_chg:,.0f} / {_chg_pct:+.2f}%)"
                   f"{f' — {_ld}' if _ld else ''}")

    e=discord.Embed(
        title=f"📊 Full Analysis — {r['code']}",
        description=(
            f"{_harga_line}\n"
            f"**Sinyal:** {s}\n"
            f"**Skor TA:** {score_bar(r['score'])}  _({score_label(r['score'])})_\n"
            f"**Confluence:** {confluence_bar(conf)}  {conf_label}\n"
            f"**Risk Meter:** {risk_bar(rs)}  {rl}"
            f"{adx_warn}"),
        color=c, timestamp=datetime.now())

    # Best Entry / Watch Level / Bounce Level — context-aware
    be    = r.get("best_entry", r["price"])
    be_hi = r.get("best_entry_hi", be)
    be_reason = r.get("best_entry_reason", "")
    be_diff = round((be - r["price"]) / r["price"] * 100, 1)
    be_diff_str = f" ({be_diff:+.1f}%)" if be != r["price"] else ""
    if be != be_hi:
        be_str = f"**Rp {be:,.0f}** _(limit ideal)_{be_diff_str}  |  maks **Rp {be_hi:,.0f}**"
    else:
        be_str = f"**Rp {be:,.0f}**{be_diff_str}"
    _sig_upper = s.upper()
    if "BUY" in _sig_upper:
        _be_name = "🎯 Entry Ideal"
        _be_value = f"{be_str}\n_{be_reason}_"
    elif "SELL" in _sig_upper:
        _be_name = "⚠️ Bounce Level (Hindari Entry Long)"
        _be_value = (f"**Rp {be:,.0f}**{be_diff_str}\n"
                     f"_Tunggu bounce ke level ini sebelum exit posisi long — "
                     f"bukan sinyal entry baru._\n_{be_reason}_")
    else:  # NETRAL / SKIP — belum actionable, hanya watch level
        _be_name = "👀 Watch Level"
        _be_value = (f"{be_str}\n"
                     f"_Belum ada sinyal entry — pantau jika harga sentuh level ini "
                     f"untuk konfirmasi ulang._\n_{be_reason}_")
    e.add_field(name=_be_name, value=_be_value, inline=False)

    def ea(p,e_): return "▲" if p>e_ else "▼"
    e.add_field(name="📐 EMA Swing Stack", value=(
        f"EMA20 **{r['ema20']:,.0f}** {ea(r['price'],r['ema20'])}  "
        f"EMA50 **{r['ema50']:,.0f}** {ea(r['price'],r['ema50'])}\n"
        f"EMA100 **{r['ema100']:,.0f}** {ea(r['price'],r['ema100'])}  "
        f"EMA200 **{r['ema200']:,.0f}** {ea(r['price'],r['ema200'])}\n"
        f"{'🟢 EMA20>50 (Golden)' if r['golden20_50'] else '🔴 EMA20<50 (Death)'} | "
        f"{r['ema_bull']}/4 EMA bullish | "
        f"{'✅ Di atas EMA200' if r['above_ema200'] else '⚠️ Di bawah EMA200'}"),
        inline=False)

    _rsi_v = r['rsi']
    _rsi_lbl = ("⚠️ Overbought" if _rsi_v > 70
                else "✅ Oversold" if _rsi_v < 30
                else "Netral")
    e.add_field(name="⚡ Momentum", value=(
        f"• RSI(14): **{_rsi_v}** ({_rsi_lbl})\n"
        f"• StochRSI K/D: **{r['srsi_k']}/{r['srsi_d']}** "
        f"{'🟢' if r['srsi_k']<20 else '🔴' if r['srsi_k']>80 else ''}\n"
        f"• MACD: **{r['macd']:+.2f}** | Hist: **{r['macd_hist']:+.2f}** "
        f"{'📈' if r['macd_hist']>0 else '📉'}\n"
        f"• MFI: **{r['mfi']}** | CMF: **{r['cmf']:+.3f}**"), inline=True)

    # +DI vs -DI: arah dominan berdasarkan mana yang lebih besar
    _pdi = r['pdi']; _ndi = r['ndi']
    _di_arrow = "🟢 bull dominan" if _pdi > _ndi else "🔴 bear dominan" if _ndi > _pdi else "⚪ seimbang"
    # ATR percentile → kategori volatilitas (hindari ambiguitas "P75 = 75%")
    _atrp = r.get('atr_pctile', 50)
    _atr_cat = ("🔥 Tinggi" if _atrp >= 70
                else "📊 Normal" if _atrp >= 30
                else "💤 Rendah")
    # BB pos → interpretasi posisi relatif terhadap band
    _bbp = r['bb_pos']
    _bb_lbl = ("⚠️ dekat upper band" if _bbp >= 80
               else "✅ dekat lower band" if _bbp <= 20
               else "di tengah band")
    e.add_field(name="📉 Volatilitas & Trend", value=(
        f"• ADX: **{r['adx']}** {'🟢 Kuat' if r['adx']>25 else '🟡 Sedang' if r['adx']>18 else '🔴 Lemah'}\n"
        f"• +DI (bull): **{_pdi:.1f}** | -DI (bear): **{_ndi:.1f}**  → {_di_arrow}\n"
        f"• ATR(14): **{r['atr']:,.0f}** — volatilitas {_atr_cat} (P{_atrp:.0f})\n"
        f"• BB pos: **{_bbp}%** ({_bb_lbl}) | Width: {r.get('bb_width', 0):.1f}% ({r.get('vol_regime', 'N/A')})"),
        inline=True)

    ichi = r.get("ichi") or {}
    ichi_status = ("☁️ Di atas Cloud 🟢" if ichi.get("above_cloud") else
                   "☁️ Di dalam Cloud 🟡" if ichi.get("in_cloud") else
                   "☁️ Di bawah Cloud 🔴" if ichi.get("above_cloud") is False else "N/A")
    e.add_field(name="🔮 Supertrend / PSAR / Ichimoku", value=(
        f"• Supertrend: {'🟢 BULL' if r['st_bull'] else '🔴 BEAR'} ({r['st_line']:,.0f})\n"
        f"• PSAR: {'🟢 Bull' if r['psar_bull'] else '🔴 Bear'} ({r['psar']:,.0f})\n"
        f"• Ichimoku: {ichi_status}\n"
        f"  Tenkan: **{ichi.get('tenkan','N/A'):,}** | Kijun: **{ichi.get('kijun','N/A'):,}**"),
        inline=False)

    # Pivot Points
    _pvt = r.get("pivot") or {}
    _dp = _pvt.get("daily") or {}
    _wp = _pvt.get("weekly")
    _pzone = _pvt.get("zone", "N/A")
    if _dp:
        _pvt_lines = [
            f"**Posisi harga saat ini:** {_pzone}",
            f"**Daily:**  R3 {_dp['r3']:,.0f} | R2 {_dp['r2']:,.0f} | R1 {_dp['r1']:,.0f} | **PP {_dp['pp']:,.0f}** | S1 {_dp['s1']:,.0f} | S2 {_dp['s2']:,.0f} | S3 {_dp['s3']:,.0f}",
        ]
        if _wp:
            _pvt_lines.append(
                f"**Weekly:** R2 {_wp['r2']:,.0f} | R1 {_wp['r1']:,.0f} | **PP {_wp['pp']:,.0f}** | S1 {_wp['s1']:,.0f} | S2 {_wp['s2']:,.0f}"
            )
        e.add_field(name="📍 Pivot Points", value="\n".join(_pvt_lines), inline=False)

    vl="🔥 Tinggi!" if r['vol_ratio']>1.5 else "📉 Rendah" if r['vol_ratio']<0.7 else "📊 Normal"
    e.add_field(name="📊 Volume & Likuiditas", value=(
        f"• Volume: {vl} ({r['vol_ratio']}x rata-20)\n"
        f"• OBV trend: **{r['obv_trend']}** {'✅' if r['obv_confirm'] else '⚠️'}\n"
        f"• Likuiditas: {r.get('liquidity_grade', 'N/A')} "
        f"(avg Rp {r.get('avg_turnover', 0)/1e9:.1f}M/hari)"),
        inline=True)

    # Estimasi Arus Dana (Net Foreign/Institutional proxy)
    _mf1 = r.get("mf_1d", 0); _mf5 = r.get("mf_5d", 0); _mf20 = r.get("mf_20d", 0)
    _mfs = r.get("mf_streak", 0)
    _ic1 = "🟢" if _mf1 > 0 else "🔴" if _mf1 < 0 else "⚪"
    _ic5 = "🟢" if _mf5 > 0 else "🔴" if _mf5 < 0 else "⚪"
    _ic20 = "🟢" if _mf20 > 0 else "🔴" if _mf20 < 0 else "⚪"
    _streak_lbl = (f"**{abs(_mfs)} hari** net {'inflow 📈' if _mfs > 0 else 'outflow 📉'}"
                   if _mfs != 0 else "Netral")
    # Status akumulasi/distribusi
    if _mf5 > 0 and _mf20 > 0:
        _flow_status = "✅ **Akumulasi** (smart money masuk)"
    elif _mf5 < 0 and _mf20 < 0:
        _flow_status = "⚠️ **Distribusi** (smart money keluar)"
    elif _mf5 > 0 and _mf20 < 0:
        _flow_status = "🔄 **Reversal Inflow** (mulai masuk)"
    elif _mf5 < 0 and _mf20 > 0:
        _flow_status = "🔄 **Reversal Outflow** (mulai keluar)"
    else:
        _flow_status = "⚪ Netral"
    e.add_field(name="💰 Estimasi Arus Dana", value=(
        f"• Hari ini: {_ic1} Rp {_fmt_rupiah_short(_mf1)}\n"
        f"• 5 Hari: {_ic5} Rp {_fmt_rupiah_short(_mf5)}\n"
        f"• 20 Hari: {_ic20} Rp {_fmt_rupiah_short(_mf20)}\n"
        f"• Streak: {_streak_lbl}\n"
        f"• {_flow_status}\n"
        f"_Estimasi Akumulasi/Distribusi dari volume × perubahan harga._\n"
        f"_Positif = uang masuk, Negatif = uang keluar._"),
        inline=True)

    sl_m = r.get("sl_method", "ATR")
    tp3_line = f"• TP3 (Resist): **Rp {r['tp3']:,.0f}**\n" if r.get('tp3') else ''
    e.add_field(name="🎯 Target & Smart SL", value=(
        f"• TP1: **Rp {r['tp1']:,.0f}** (+{round((r['tp1']-r['price'])/r['price']*100,1)}%)\n"
        f"• TP2: **Rp {r['tp2']:,.0f}** (+{round((r['tp2']-r['price'])/r['price']*100,1)}%)\n"
        f"{tp3_line}"
        f"• Stop Loss: **Rp {r['sl']:,.0f}** (-{round((r['price']-r['sl'])/r['price']*100,1)}%) "
        f"[{sl_m}]\n"
        f"• Risk:Reward = **1 : {r['rr']}**"), inline=True)

    e.add_field(name="🛡 Trailing Stop (ATR-based)", value=(
        f"• Konservatif (2×ATR): **Rp {r['trail_konservatif']:,.0f}**\n"
        f"• Normal (1.5×ATR):    **Rp {r['trail_normal']:,.0f}**\n"
        f"• Agresif (1×ATR):     **Rp {r['trail_agresif']:,.0f}**\n"
        f"_Geser ke atas mengikuti harga untuk lock profit_"), inline=False)

    # v1.6: MTF Quick Summary
    mtf_data = r.get("mtf_data", {})
    if mtf_data:
        mtf_lines = []
        for tf, d in mtf_data.items():
            tf_icon = "🟢" if d["bull"] >= 2 else "🔴" if d["bull"] == 0 else "🟡"
            mtf_lines.append(f"{tf_icon} {tf}: {d['bull']}/3 bull | RSI {d['rsi']} | MACD {'📈' if d['macd_pos'] else '📉'}")
        mtf_bonus = r.get("mtf_penalty", 0)
        mtf_status = "✅ Selaras" if mtf_bonus > 0 else "⚠️ Berlawanan" if mtf_bonus < 0 else "🟡 Netral"
        mtf_lines.append(f"**MTF Alignment: {mtf_status}** (adj: {mtf_bonus:+.2f})")
        e.add_field(name="🕐 MTF Quick Check", value="\n".join(mtf_lines), inline=False)

    # v1.6: Confirmation candle
    candle_lines = []
    if r.get('candle_confirm_label'):
        candle_lines.append(f"• {r['candle_confirm_label']}")
    if r.get('candles'):
        candle_lines.extend([f"• {cp}" for cp in r['candles'][:3]])
    if candle_lines:
        e.add_field(name="🕯 Konfirmasi Candle", value="\n".join(candle_lines), inline=False)

    if r['divergence']:
        e.add_field(name="⚡ RSI Divergence", value=r['divergence'], inline=False)

    # v1.6: Risk Factors detail
    risk_factors = r.get("risk_factors", [])
    if risk_factors:
        e.add_field(name=f"🚨 Faktor Risiko ({rs}/100 — {rl})",
            value="\n".join([f"• {rf}" for rf in risk_factors[:6]]),
            inline=False)

    if r.get('warnings'):
        e.add_field(name="⚠️ Peringatan",
            value="\n".join([f"• {w}" for w in r['warnings']]),
            inline=False)

    # Confluence checklist — supaya skor X/12 transparan, user tahu apa yg dicek
    _cb = r.get("confluence_breakdown") or []
    if _cb:
        _cb_lines = [f"{'✅' if passed else '❌'} {label}" for label, passed in _cb]
        e.add_field(name=f"📋 Confluence Checklist ({conf}/12)",
            value="\n".join(_cb_lines), inline=False)

    e.set_footer(text=f"Orion v2.0.6 • {now} • {random.choice(TIPS)}")
    return e

def sr_embed(r):
    now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e=discord.Embed(title=f"📐 Support & Resistance — {r['code']}",
        description=f"**Harga:** Rp {r['price']:,.0f}\n**Zona:** {r['zona']}\n**Posisi:** {r['price_pct']}% dari titik terendah",
        color=0x4f98a3, timestamp=datetime.now())
    if r['resist']:
        e.add_field(name="🔴 Resistance",
            value="\n".join([f"🔴 Rp {rv:,.0f}  _(+{round((rv-r['price'])/r['price']*100,2)}%)_"
                             +(" ← **TERDEKAT**" if rv==r['nr'] else "") for rv in r['resist']]),
            inline=False)
    if r['support']:
        e.add_field(name="🟢 Support",
            value="\n".join([f"🟢 Rp {sv:,.0f}  _(-{round((r['price']-sv)/r['price']*100,2)}%)_"
                             +(" ← **TERDEKAT**" if sv==r['ns'] else "") for sv in r['support']]),
            inline=False)
    rng=r['h52']-r['l52']; rp=round((r['price']-r['l52'])/rng*100,1) if rng else 0
    bf=int(rp/10); bar="█"*bf+"░"*(10-bf)
    e.add_field(name="📅 52-Week Range",
        value=f"Low: **Rp {r['l52']:,.0f}** [{bar}] High: **Rp {r['h52']:,.0f}**\nPosisi: **{rp}%** dari 52W Low",
        inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now} • ⚠️ Edukatif")
    return e


def _pct(v):   return f"{v*100:.1f}%" if v is not None else "N/A"
def _x(v):     return f"{v:.2f}x"     if v is not None else "N/A"
def _rp(v):    return f"Rp {v:,.0f}"  if v is not None else "N/A"
def _rp_b(v):  return f"Rp {v/1e9:,.1f}M" if v is not None else "N/A"  # miliar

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

    # Valuation
    e.add_field(name="📊 Valuasi",
        value=(
            f"• P/E (TTM):      **{_x(r.get('pe'))}**\n"
            f"• Forward P/E:    **{_x(r.get('forward_pe'))}**\n"
            f"• P/B:            **{_x(r.get('pb'))}**\n"
            f"• P/S:            **{_x(r.get('ps'))}**\n"
            f"• EV/EBITDA:      **{_x(r.get('ev_ebitda'))}**\n"
            f"• PEG Ratio:      **{_x(r.get('peg'))}**"
        ), inline=True)

    # Graham Number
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

    # Profitability
    e.add_field(name="📈 Profitabilitas",
        value=(
            f"• ROE:            **{_pct(r.get('roe'))}**\n"
            f"• ROA:            **{_pct(r.get('roa'))}**\n"
            f"• Net Margin:     **{_pct(r.get('net_margin'))}**\n"
            f"• Gross Margin:   **{_pct(r.get('gross_margin'))}**\n"
            f"• EBITDA Margin:  **{_pct(r.get('ebitda_margin'))}**"
        ), inline=True)

    # Financial Health
    de = r.get("de_ratio")
    de_str = f"{de:.1f}" if de is not None else "N/A"
    e.add_field(name="🏦 Kesehatan Keuangan",
        value=(
            f"• Debt/Equity:    **{de_str}**\n"
            f"• Current Ratio:  **{_x(r.get('current_ratio'))}**\n"
            f"• Quick Ratio:    **{_x(r.get('quick_ratio'))}**\n"
            f"• Total Utang:    **{_rp_b(r.get('total_debt'))}**"
        ), inline=True)

    # Growth
    e.add_field(name="🚀 Pertumbuhan (YoY)",
        value=(
            f"• Revenue Growth: **{_pct(r.get('rev_growth'))}**\n"
            f"• EPS Growth:     **{_pct(r.get('eps_growth'))}**\n"
            f"• EPS (TTM):      **{_rp(r.get('eps'))}**\n"
            f"• Forward EPS:    **{_rp(r.get('forward_eps'))}**"
        ), inline=True)

    # Dividend
    dy = r.get("div_yield"); pr = r.get("payout_ratio")
    e.add_field(name="💰 Dividen",
        value=(
            f"• Dividend Yield: **{_pct(dy) if dy else 'Tidak ada dividen'}**\n"
            f"• Payout Ratio:   **{_pct(pr) if pr else 'N/A'}**"
        ), inline=True)

    # 52-Week
    h52 = r.get("high52"); l52 = r.get("low52"); p = r.get("price")
    if h52 and l52 and p:
        rng = h52 - l52
        pos = round((p - l52) / rng * 100, 1) if rng else 0
        bf  = int(pos / 10); bar = "█" * bf + "░" * (10 - bf)
        e.add_field(name="📉 52-Week Range",
            value=f"Low: **{_rp(l52)}** [{bar}] High: **{_rp(h52)}**\nPosisi: **{pos}%** dari 52W Low",
            inline=False)

    # Score & Verdict
    d = fa["details"]
    e.add_field(name="🎯 Skor Fundamental",
        value=(
            f"{score_bar(fa['score'])}\n\n"
            f"📊 Valuasi:    {d['valuation']}/30\n"
            f"📈 Profit:     {d['profitability']}/25\n"
            f"🏦 Kesehatan:  {d['health']}/25\n"
            f"🚀 Growth:     {d['growth']}/20"
        ), inline=True)
    e.add_field(name="📝 Kesimpulan",
        value=fa["verdict"], inline=True)

    e.set_footer(text=f"Orion v2.0.6 • {now} • ⚠️ Bukan rekomendasi investasi. DYOR!")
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
    overvalued  = [(r, fa) for r, fa in results if fa["score"] < 40][:5]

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
    e.set_footer(text=f"Orion v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e

# ═══════════════════════════════════════════════════════════════════════════════
# MARKET BRIEF
# ═══════════════════════════════════════════════════════════════════════════════
async def build_morning_brief():
    now = datetime.now(WIB)
    date_str = now.strftime("%A, %d %B %Y")
    macro = await asyncio.to_thread(get_macro)

    def mfmt(k, prefix="", suffix="", decimals=2):
        d=macro.get(k)
        if d is None: return "N/A"
        a="▲" if d['change']>=0 else "▼"
        cl=0x00e676 if d['change']>=0 else 0xff1744
        return f"{prefix}{d['price']:,.{decimals}f}{suffix}  {a} {abs(d['pct']):.2f}%"

    e=discord.Embed(
        title=f"🌅 MARKET BRIEF PAGI — {date_str}",
        description="Ringkasan pasar sebelum sesi pembukaan BEI",
        color=0x4f98a3, timestamp=datetime.now())

    # IHSG
    ih=macro.get("IHSG")
    if ih:
        a="▲" if ih['change']>=0 else "▼"; sent="🟢 Bullish" if ih['change']>=0 else "🔴 Bearish"
        e.add_field(name="🇮🇩 IHSG",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)\nSentimen: {sent}",
            inline=False)

    # EIDO overnight — early warning sentimen asing sebelum sesi buka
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

    # Makro Global
    e.add_field(name="💱 Data Makro",
        value=(f"• USD/IDR: **{mfmt('USDIDR','Rp ','/USD',0)}**\n"
               f"• Brent Oil: **{mfmt('OIL','$','/bbl')}**\n"
               f"• Gold: **{mfmt('GOLD','$','/oz',1)}**"),
        inline=True)

    # Top Pick (scan cepat 10 saham LQ45)
    QUICK_SCAN = ["BBCA","BBRI","TLKM","ASII","ARCI","BREN","UNTR","BMRI","EMAS","GOTO"]
    picks=[]
    for code in QUICK_SCAN:
        r=await asyncio.to_thread(generate_signal, code)
        if r and "BUY" in r["signal"]: picks.append(r)
    picks.sort(key=lambda x:x["score"],reverse=True)
    if picks:
        e.add_field(name="🎯 Top Pick Pagi Ini",
            value="\n".join([f"{i+1}. `{r['code']}` — {r['signal']} (Skor {r['score']}%)"
                             for i,r in enumerate(picks[:5])]),
            inline=True)

    # Jadwal & Tips
    e.add_field(name="📅 Jadwal Market",
        value="• 09:00 WIB — Sesi 1 Dibuka\n• 12:00–13:30 WIB — Istirahat\n• 13:30 WIB — Sesi 2 Dibuka\n• 15:50 WIB — Pre-closing\n• 16:00 WIB — Penutupan",
        inline=False)
    # News Pasar Global + Indonesia
    global_news, id_news = await asyncio.gather(
        asyncio.to_thread(get_global_news, 5),
        asyncio.to_thread(get_indonesia_news, 5),
    )
    e.add_field(name="🌐 News Pasar Global", value=fmt_news(global_news), inline=False)
    e.add_field(name="🇮🇩 News Pasar Modal Indonesia", value=fmt_news(id_news), inline=False)

    e.add_field(name="",
        value=f"⚡ Gunakan `!signal [KODE]` untuk analisa lengkap\n🔍 `!scan` untuk scan seluruh watchlist\n📰 `!news [KODE]` untuk berita emiten",
        inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e

async def build_midday_brief():
    now=datetime.now(WIB); date_str=now.strftime("%A, %d %B %Y")
    ih=await asyncio.to_thread(get_price,"^JKSE")
    e=discord.Embed(title=f"🌤 RINGKASAN SESI PAGI — {date_str}",
        description="Update tengah hari — persiapan sesi 2",
        color=0xe8af34, timestamp=datetime.now())
    if ih:
        a="▲" if ih['change']>=0 else "▼"
        e.add_field(name="🇮🇩 IHSG Terkini",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)", inline=False)
    e.add_field(name="💡 Strategi Sesi 2",
        value=("• Perhatikan saham dengan volume tiba-tiba naik\n"
               "• Waspadai reversal di saham yang sudah naik >5% sejak pagi\n"
               "• Gunakan `!scan` untuk cek sinyal terbaru"), inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now.strftime('%H:%M WIB')}")
    return e

async def build_closing_brief():
    now=datetime.now(WIB); date_str=now.strftime("%A, %d %B %Y")
    ih=await asyncio.to_thread(get_price,"^JKSE"); macro=await asyncio.to_thread(get_macro)
    CLOSE_SCAN=["BBCA","BBRI","TLKM","ASII","ARCI","BREN","UNTR","EMAS","AADI","PTBA"]
    results=[]
    for code in CLOSE_SCAN:
        r=await asyncio.to_thread(generate_signal, code)
        if r: results.append(r)
    buys=sorted([r for r in results if "BUY" in r["signal"]],key=lambda x:x["score"],reverse=True)
    e=discord.Embed(title=f"🌆 CLOSING BRIEF — {date_str}",
        description="Ringkasan akhir perdagangan hari ini",
        color=0x4f98a3, timestamp=datetime.now())
    if ih:
        a="▲" if ih['change']>=0 else "▼"
        e.add_field(name="🇮🇩 IHSG Penutupan",
            value=f"**{ih['price']:,.2f}**  {a} {abs(ih['change']):,.2f} ({ih['pct']:+.2f}%)", inline=False)
    if buys:
        e.add_field(name="🎯 Watchlist Besok",
            value="\n".join([f"{i+1}. `{r['code']}` — {r['signal']} | Skor {r['score']}% | SL Rp {r['sl']:,.0f}"
                             for i,r in enumerate(buys[:5])]),
            inline=False)
    g=macro.get("GOLD"); usd=macro.get("USDIDR")
    macro_txt=[]
    if g: macro_txt.append(f"🥇 Gold: **${g['price']:,.1f}** ({g['pct']:+.2f}%)")
    if usd: macro_txt.append(f"💵 USD/IDR: **{usd['price']:,.0f}** ({usd['pct']:+.2f}%)")
    if macro_txt: e.add_field(name="🌏 Update Makro",value="\n".join(macro_txt),inline=False)

    # News Pasar Global + Indonesia
    global_news, id_news = await asyncio.gather(
        asyncio.to_thread(get_global_news, 5),
        asyncio.to_thread(get_indonesia_news, 5),
    )
    e.add_field(name="🌐 News Pasar Global", value=fmt_news(global_news), inline=False)
    e.add_field(name="🇮🇩 News Pasar Modal Indonesia", value=fmt_news(id_news), inline=False)

    # News Per Emiten (top BUY picks)
    top_codes = [r["code"] for r in buys[:3]]
    for code in top_codes:
        emiten_news = await asyncio.to_thread(get_emiten_news, code, 3)
        if emiten_news:
            e.add_field(name=f"📋 News {code}", value=fmt_news(emiten_news), inline=False)

    e.add_field(name="💡 Reminder",
        value="Pasar besok buka 09:00 WIB\nGunakan `!signal [KODE]` sebelum entry\n⚠️ Selalu pasang Stop Loss!",
        inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    return e

# ═══════════════════════════════════════════════════════════════════════════════
# COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════
@bot.event
async def on_ready():
    print(f"✅ Orion v2.0.6 Online: {bot.user}")
    _journal_init_db()
    _cache_load()  # restore cache dari restart sebelumnya
    auto_signal_loop.start()
    market_brief_loop.start()
    edu_loop.start()
    breakout_alert_loop.start()
    reentry_alert_loop.start()
    journal_eval_loop.start()
    status_rotation.start()
    print(f"📋 Watchlist: {len(WATCHLIST_FLAT)} saham")
    print("🕐 Auto Brief: 08:45 / 12:15 / 16:15 WIB (Senin-Jumat)")
    print("📚 Edu Loop: 07:30 tip harian | Senin 08:00 weekly lesson | 13:00 quiz siang")
    print("🔔 Breakout Alert: setiap 15 menit jam 09:00–16:00 WIB (Senin-Jumat)")
    print(f"📝 Signal Journal: aktif" + (f" → channel {JOURNAL_CHANNEL_ID}" if JOURNAL_CHANNEL_ID else " (SQLite only)"))

@tasks.loop(seconds=30)
async def status_rotation():
    statuses = [
        f"📈 {len(WATCHLIST_FLAT)} saham BEI | !help",
        "🔍 !signal [KODE] — Full TA",
        "📊 !chart [KODE] — Candlestick Chart",
        "🕐 !mtf [KODE] — Multi-Timeframe",
        "📐 !sr [KODE] — Support & Resistance",
        "🔄 !scan — Scan 60 Saham",
    ]
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching, name=random.choice(statuses)))

# ── Help Embed Builders ───────────────────────────────────────────────────────

def _help_home() -> discord.Embed:
    e = discord.Embed(
        title="🤖 Orion v2.0.6",
        description=(
            f"```\n"
            f"  Bursa Efek Indonesia — Full Edition\n"
            f"  {len(WATCHLIST_FLAT)} Saham · 10 Sektor · IDX30 / LQ45\n"
            f"```\n"
            "Pilih kategori di bawah untuk melihat daftar command.\n"
        ),
        color=0x4f98a3)
    e.add_field(
        name="📋 Kategori Command",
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
    e.set_footer(text="⚠️ Bukan rekomendasi investasi · DYOR · Orion v2.0.6")
    return e

def _help_teknikal() -> discord.Embed:
    e = discord.Embed(
        title="📟 Analisis Teknikal",
        color=0x00bcd4)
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
    e.set_footer(text="← Kembali: !help · Orion v2.0.6")
    return e

def _help_fundamental() -> discord.Embed:
    e = discord.Embed(
        title="🔬 Analisis Fundamental",
        color=0x66bb6a)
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
    e.set_footer(text="← Kembali: !help · Orion v2.0.6")
    return e

def _help_risk() -> discord.Embed:
    e = discord.Embed(
        title="🛡 Risk Management & Backtest",
        color=0xef5350)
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
    e.set_footer(text="← Kembali: !help · Orion v2.0.6")
    return e

def _help_edukasi() -> discord.Embed:
    e = discord.Embed(
        title="📚 Edukasi Pasar Saham",
        color=0x7c4dff)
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
    e.set_footer(text="← Kembali: !help · Orion v2.0.6")
    return e

def _help_news() -> discord.Embed:
    e = discord.Embed(
        title="📰 News & Market Brief",
        color=0xffa726)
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
    e.set_footer(text="← Kembali: !help · Orion v2.0.6")
    return e

def _help_lainnya() -> discord.Embed:
    e = discord.Embed(
        title="📦 Volume, Dividen & Lainnya",
        color=0x26a69a)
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
    e.set_footer(text="← Kembali: !help · Orion v2.0.6")
    return e

# ── HelpView ──────────────────────────────────────────────────────────────────

class HelpView(ui.View):
    def __init__(self):
        super().__init__(timeout=120)

    @ui.button(label="📟 Teknikal", style=discord.ButtonStyle.primary, row=0)
    async def btn_teknikal(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_teknikal(), view=self)

    @ui.button(label="🔬 Fundamental", style=discord.ButtonStyle.success, row=0)
    async def btn_fundamental(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_fundamental(), view=self)

    @ui.button(label="🛡 Risk & Lab", style=discord.ButtonStyle.danger, row=0)
    async def btn_risk(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_risk(), view=self)

    @ui.button(label="📚 Edukasi", style=discord.ButtonStyle.secondary, row=1)
    async def btn_edukasi(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_edukasi(), view=self)

    @ui.button(label="📰 News & Brief", style=discord.ButtonStyle.secondary, row=1)
    async def btn_news(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_news(), view=self)

    @ui.button(label="📦 Lainnya", style=discord.ButtonStyle.secondary, row=1)
    async def btn_lainnya(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_lainnya(), view=self)

    @ui.button(label="🏠 Home", style=discord.ButtonStyle.primary, row=1)
    async def btn_home(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.edit_message(embed=_help_home(), view=self)

@bot.command(name="help")
async def help_cmd(ctx):
    await ctx.send(embed=_help_home(), view=HelpView())

@bot.command(name="signal")
async def signal_cmd(ctx, code: str = "BBCA"):
    async with ctx.typing():
        r = await asyncio.to_thread(generate_signal, code)
    if r is None:
        await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia")
        return
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=signal_embed(r), view=SignalView(code.upper()))
    await log_signal_to_journal(r, bot)
    # Simpan swing setup ke memory untuk re-entry alert
    if r.get("swing_setup"):
        try:
            setup_memory_save(r)
        except Exception:
            pass

@bot.command(name="chart")
async def chart_cmd(ctx, code: str = "BBCA", period: str = "3mo"):
    valid_periods = ["1mo","3mo","6mo","1y","ytd","3y","5y"]
    if period not in valid_periods:
        await ctx.send(f"⚠️ Period tidak valid. Pilih: `{'` `'.join(valid_periods)}`"); return
    await ctx.message.add_reaction("⏳")
    async with ctx.typing():
        buf = await asyncio.to_thread(generate_chart, code, period)
    await ctx.message.remove_reaction("⏳", bot.user)
    if buf is None:
        await ctx.send(f"❌ Chart **{code.upper()}** tidak tersedia")
        await ctx.message.add_reaction("❌"); return
    file = discord.File(buf, filename=f"{code.upper()}_chart.png")
    await ctx.message.add_reaction("✅")
    await ctx.send(
        content=f"📊 **{code.upper()}** — {period} | EMA 20/50/100/200 + BB + Supertrend + Volume + RSI + MACD",
        file=file)

@bot.command(name="sr")
async def sr_cmd(ctx, code: str = "BBCA"):
    async with ctx.typing():
        r = await asyncio.to_thread(analyze_sr, code)
    if r is None:
        await ctx.send(f"❌ Data S/R **{code.upper()}** tidak tersedia"); return
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=sr_embed(r))

@bot.command(name="mtf")
async def mtf_cmd(ctx, code: str = "BBCA"):
    async with ctx.typing():
        r = await asyncio.to_thread(mtf_signal, code)
    now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e=discord.Embed(title=f"🕐 Multi-Timeframe — {code.upper()}", color=0x4f98a3, timestamp=datetime.now())
    icons={"Daily":"📅","Weekly":"📆","4H":"⏰"}; bulls=0
    for tf,d in r.items():
        if d is None: e.add_field(name=f"{icons[tf]} {tf}", value="❌ N/A", inline=True); continue
        b=d['bull_count']; bulls+=b
        trend="🟢 BULLISH" if b>=3 else "🔴 BEARISH" if b<=1 else "🟡 NETRAL"
        e.add_field(name=f"{icons[tf]} {tf}",
            value=f"{trend} ({b}/4)\nRSI: **{d['rsi']}** | MACD: {'📈' if d['macd_pos'] else '📉'}\nEMA20: {'✅' if d['above_ema'] else '❌'}",
            inline=True)
    overall=("🟢 KUAT BULLISH" if bulls>=9 else "🟩 BULLISH" if bulls>=6 else
             "🔴 KUAT BEARISH" if bulls<=3 else "🟥 BEARISH" if bulls<=5 else "🟡 MIXED")
    e.add_field(name="📊 Konsensus MTF", value=f"**{overall}** (total bull: {bulls}/12)", inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now} • ⚠️ Edukatif")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="price")
async def price_cmd(ctx, code: str = "BBCA"):
    async with ctx.typing():
        r = await asyncio.to_thread(get_price, code)
    if r is None:
        await ctx.send(f"❌ Gagal mengambil harga **{code.upper()}**"); return
    c=0x43aa2a if r['change']>=0 else 0xd163a7; a="▲" if r['change']>=0 else "▼"
    e=discord.Embed(title=f"💰 Harga — {r['code']}", color=c, timestamp=datetime.now())
    e.add_field(name="Harga", value=f"**Rp {r['price']:,.0f}**", inline=True)
    e.add_field(name="Perubahan", value=f"**{a} Rp {abs(r['change']):,.0f} ({r['pct']:+.2f}%)**", inline=True)
    e.add_field(name="Volume", value=f"{r['volume']:,}", inline=True)
    e.set_footer(text=f"Orion v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="ihsg")
async def ihsg_cmd(ctx):
    async with ctx.typing():
        r = await asyncio.to_thread(get_price, "^JKSE")
    if r is None:
        await ctx.send("❌ Gagal mengambil data IHSG"); return
    c=0x43aa2a if r['change']>=0 else 0xd163a7; a="▲" if r['change']>=0 else "▼"
    e=discord.Embed(title="🇮🇩 Indeks Harga Saham Gabungan (IHSG)", color=c, timestamp=datetime.now())
    e.add_field(name="Level", value=f"**{r['price']:,.2f}**", inline=True)
    e.add_field(name="Perubahan", value=f"**{a} {abs(r['change']):,.2f} ({r['pct']:+.2f}%)**", inline=True)
    e.add_field(name="Sentimen", value="🟢 **Bullish**" if r['change']>=0 else "🔴 **Bearish**", inline=True)
    e.set_footer(text=f"Orion v2.0.6 • {datetime.now(WIB).strftime('%d %b %Y %H:%M WIB')}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="scan")
async def scan_cmd(ctx, sektor: str = None):
    # Filter mode: !scan hot / !scan bullish / !scan volume → scan SELURUH IDX
    _hot_aliases = {"hot", "bullish", "volume", "pick", "top"}
    hot_mode = sektor and sektor.lower() in _hot_aliases
    if hot_mode:
        sektor = None

    target=SEKTOR_MAP.get(sektor.lower(),WATCHLIST_FLAT) if sektor else WATCHLIST_FLAT
    label=sektor.upper() if sektor and sektor.lower() in SEKTOR_MAP else f"Semua ({len(WATCHLIST_FLAT)})"

    if hot_mode:
        total_stocks = len(ALL_IDX_STOCKS)
        m = await ctx.send(f"⏳ **Swing Scan seluruh IDX** ({total_stocks} saham)...\n"
                           f"Tahap 1: Batch pre-filter swing (~10 detik)\n"
                           f"Tahap 2: Full analysis pada yang lolos filter")

        # Tahap 1: Batch pre-filter swing (cepat, ~5-10 detik)
        prefilter = await asyncio.to_thread(idx_prefilter_bullish_volume, ALL_IDX_STOCKS, "3mo", 1.3)
        pre_codes = [h["code"] for h in prefilter]
        # Buat lookup pre-filter data
        _pf_map = {h["code"]: h for h in prefilter}

        await m.edit(content=(
            f"⏳ **Swing Scan seluruh IDX** ({total_stocks} saham)\n"
            f"✅ Tahap 1: {len(pre_codes)} saham lolos pre-filter dari {total_stocks}\n"
            f"⏳ Tahap 2: Full analysis {len(pre_codes)} saham... (~{len(pre_codes)*3}s)"))

        # Tahap 2: Full signal hanya pada yang lolos pre-filter
        results = []
        for code in pre_codes:
            r = await asyncio.to_thread(generate_signal, code)
            if r:
                results.append(r)

        # Filter final: hanya yang ada swing setup terdeteksi
        hot_picks = [r for r in results if r.get("swing_build") is not None]
        hot_picks.sort(
            key=lambda x: (
                x["swing_setup"].get("quality", 0),
                x.get("vol_ratio", 0)
            ), reverse=True)

        # Watch: lolos pre-filter, punya setup tapi belum BUY, atau belum ada setup
        _watch = [r for r in results if r.get("swing_build") is None]
        _watch.sort(key=lambda x: x.get("score", 0), reverse=True)

        now = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title="🔥 Swing Scan — Seluruh IDX",
            description=(f"{now}\n"
                         f"📊 **{total_stocks}** saham di-scan → "
                         f"**{len(pre_codes)}** lolos pre-filter → "
                         f"**{len(hot_picks)}** ada swing setup\n\n"
                         f"_Hanya saham dengan setup engine aktif (VCP, Donchian, Flat-Base, dll.)_"),
            color=0xff6d00, timestamp=datetime.now())

        if hot_picks:
            lines = []
            for r in hot_picks[:15]:
                _sb   = r["swing_build"]
                _sp   = r["swing_setup"]
                _q    = _sp.get("quality", 0)
                _sname = _sp.get("setup_type", "")
                _elo  = _sp.get("entry_zone_lo", r["price"])
                _ehi  = _sp.get("entry_zone_hi", _elo)
                _mf5  = r.get("mf_5d", 0)
                _flow = "📈" if _mf5 > 0 else "📉" if _mf5 < 0 else "➖"
                if _elo != _ehi:
                    _entry_str = f"{_elo:,.0f}–{_ehi:,.0f}"
                else:
                    _entry_str = f"{_elo:,.0f}"
                lines.append(
                    f"`{r['code']}` Rp {r['price']:,.0f} | "
                    f"**{_sname}** Q={_q}% | "
                    f"Entry {_entry_str} | "
                    f"Vol **{r['vol_ratio']}x** {_flow}"
                )
            e.add_field(name=f"🟢 Swing Setup Aktif ({len(hot_picks)})",
                value="\n".join(lines), inline=False)
        else:
            e.add_field(name="❌ Tidak ada setup",
                value="Tidak ada swing setup yang terdeteksi saat ini. Coba lagi besok.",
                inline=False)

        # Watch: lolos pre-filter tapi belum ada setup
        if _watch:
            e.add_field(
                name=f"👀 Pantau — Belum Ada Setup ({len(_watch)})",
                value=", ".join([
                    f"`{r['code']}` (RSI {r['rsi']}, {r['vol_ratio']}x)"
                    for r in _watch[:12]]),
                inline=False)

        e.set_footer(text=f"!scan hot | !signal [KODE] untuk detail • {random.choice(TIPS)}")
        await m.delete()
        await ctx.send(embed=e)
        return

    # Normal scan mode (non-hot)
    m=await ctx.send(f"⏳ Scanning **{label}**... (~{len(target)*3}s)")
    results=[]
    for code in target:
        r=await asyncio.to_thread(generate_signal, code)
        if r: results.append(r)
    buys=sorted([r for r in results if "BUY" in r["signal"]],key=lambda x:x["score"],reverse=True)
    sells=[r for r in results if "SELL" in r["signal"]]
    watch=[r for r in results if "BUY" not in r["signal"] and "SELL" not in r["signal"]]
    now=datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e=discord.Embed(title=f"🔍 Scan Result — {label}",
        description=f"{now} | {len(results)} dianalisa", color=0x4f98a3, timestamp=datetime.now())
    if buys:
        e.add_field(name=f"🟢 BUY ({len(buys)})",
            value="\n".join([f"`{r['code']}` Rp {r['price']:,.0f} | {score_bar(r['score'])} | {r['signal']}"
                             for r in buys[:10]]), inline=False)
    if sells:
        e.add_field(name=f"🔴 SELL ({len(sells)})",
            value="\n".join([f"`{r['code']}` Rp {r['price']:,.0f} | Skor {r['score']}% | {r['signal']}"
                             for r in sells[:5]]), inline=False)
    if watch:
        e.add_field(name=f"🟡 NETRAL / SKIP ({len(watch)})",
            value=", ".join([f"`{r['code']}`" for r in watch[:12]]), inline=False)
    e.set_footer(text=f"⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
    await m.delete()
    await ctx.send(embed=e)

@bot.command(name="brief")
async def brief_cmd(ctx):
    async with ctx.typing():
        e = await build_morning_brief()
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="news")
async def news_cmd(ctx, code: str = None):
    """
    !news         → semua (global + Indonesia)
    !news global  → hanya berita global
    !news id      → hanya berita Indonesia
    !news [KODE]  → berita per emiten (yfinance + RSS keyword)
    """
    async with ctx.typing():
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(color=0x4f98a3, timestamp=datetime.now())
        e.set_footer(text=f"Orion v2.0.6 • {now_str}")

        if code is None:
            # Semua: global + Indonesia paralel
            global_news, id_news = await asyncio.gather(
                asyncio.to_thread(get_global_news, 7),
                asyncio.to_thread(get_indonesia_news, 7),
            )
            e.title = "📰 News Pasar — Global & Indonesia"
            e.description = "Berita terkini dari sumber global dan lokal"
            e.add_field(name="🌐 Global", value=fmt_news(global_news), inline=False)
            e.add_field(name="🇮🇩 Indonesia", value=fmt_news(id_news), inline=False)
        elif code.lower() == "global":
            news = await asyncio.to_thread(get_global_news, 7)
            e.title = "🌐 News Pasar Global"
            e.description = "Reuters · Investing.com · Yahoo Finance"
            e.add_field(name="", value=fmt_news(news), inline=False)
        elif code.lower() in ("id", "indonesia"):
            news = await asyncio.to_thread(get_indonesia_news, 7)
            e.title = "🇮🇩 News Pasar Modal Indonesia"
            e.description = "CNBC Indonesia · Bisnis.com · Kontan"
            e.add_field(name="", value=fmt_news(news), inline=False)
        else:
            news = await asyncio.to_thread(get_emiten_news, code.upper(), 5)
            e.title = f"📋 News — {code.upper()}"
            e.description = f"Yahoo Finance + RSS Indonesia (keyword: **{code.upper()}**)"
            e.add_field(name="", value=fmt_news(news), inline=False)

    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="watchlist")
async def wl_cmd(ctx):
    e=discord.Embed(title=f"📋 Watchlist — {len(WATCHLIST_FLAT)} Saham",
        description="LQ45 + IDX30 + IDX80 (Feb–Apr 2026)", color=0x4f98a3)
    for sek,codes in WATCHLIST.items():
        e.add_field(name=sek, value=" ".join([f"`{c}`" for c in codes]), inline=False)
    e.set_footer(text="!scan [sektor] | !signal [KODE] | !mtf [KODE] | !chart [KODE]")
    await ctx.send(embed=e)

@bot.command(name="fa")
async def fa_cmd(ctx, code: str = "BBCA"):
    m = await ctx.send(f"⏳ Menganalisa fundamental **{code.upper()}**...")
    async with ctx.typing():
        r = await asyncio.to_thread(get_fundamental, code)
    await m.delete()
    if r is None:
        await ctx.send(f"❌ Data fundamental **{code.upper()}** tidak tersedia"); return
    fa = analyze_fundamental(r)
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=fundamental_embed(r, fa), view=FAView(code.upper()))

@bot.command(name="compare")
async def compare_cmd(ctx, code1: str = "BBCA", code2: str = "BBRI"):
    c1, c2 = code1.upper(), code2.upper()
    m = await ctx.send(f"⏳ Membandingkan **{c1}** vs **{c2}**...")
    async with ctx.typing():
        r1, r2 = await asyncio.gather(
            asyncio.to_thread(get_fundamental, c1),
            asyncio.to_thread(get_fundamental, c2),
        )
    await m.delete()
    if r1 is None or r2 is None:
        missing = c1 if r1 is None else c2
        await ctx.send(f"❌ Data fundamental **{missing}** tidak tersedia"); return

    fa1, fa2 = analyze_fundamental(r1), analyze_fundamental(r2)
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    def winner(v1, v2, lower_better=False):
        if v1 is None and v2 is None: return "⚪", "⚪"
        if v1 is None: return "⚪", "✅"
        if v2 is None: return "✅", "⚪"
        if lower_better:
            return ("✅", "❌") if v1 < v2 else ("❌", "✅") if v2 < v1 else ("✅", "✅")
        return ("✅", "❌") if v1 > v2 else ("❌", "✅") if v2 > v1 else ("✅", "✅")

    color = 0x4f98a3
    e = discord.Embed(
        title=f"⚔️ Perbandingan Fundamental — {c1} vs {c2}",
        description=(
            f"**{c1}**: {r1['name']} | Skor **{fa1['score']}pt** {fa1['verdict'].split(' ')[0]}\n"
            f"**{c2}**: {r2['name']} | Skor **{fa2['score']}pt** {fa2['verdict'].split(' ')[0]}"
        ),
        color=color, timestamp=datetime.now())

    # ── Valuasi ──────────────────────────────────────────────────────────
    def row(label, k, lower_better=True, fmt=_x):
        w1, w2 = winner(r1.get(k), r2.get(k), lower_better=lower_better)
        return f"`{label:<12}` {w1} **{fmt(r1.get(k))}** vs {w2} **{fmt(r2.get(k))}**"

    e.add_field(name="📊 Valuasi",
        value="\n".join([
            row("P/E",       "pe"),
            row("Forward P/E","forward_pe"),
            row("P/B",       "pb"),
            row("P/S",       "ps"),
            row("EV/EBITDA", "ev_ebitda"),
            row("PEG",       "peg"),
        ]), inline=False)

    # Graham Number
    gn1, gn2 = r1.get("graham"), r2.get("graham")
    gm1, gm2 = fa1.get("graham_margin"), fa2.get("graham_margin")
    w1, w2 = winner(gm1, gm2, lower_better=False)
    e.add_field(name="🏆 Graham Number",
        value=(
            f"`Graham #   ` **{_rp(gn1)}** vs **{_rp(gn2)}**\n"
            f"`Margin of Safety` {w1} **{f'{gm1:.1f}%' if gm1 else 'N/A'}** vs {w2} **{f'{gm2:.1f}%' if gm2 else 'N/A'}**"
        ), inline=False)

    # Profitabilitas
    e.add_field(name="📈 Profitabilitas",
        value="\n".join([
            row("ROE",          "roe",          lower_better=False, fmt=_pct),
            row("ROA",          "roa",          lower_better=False, fmt=_pct),
            row("Net Margin",   "net_margin",   lower_better=False, fmt=_pct),
            row("Gross Margin", "gross_margin", lower_better=False, fmt=_pct),
        ]), inline=False)

    # Kesehatan Keuangan
    e.add_field(name="🏦 Kesehatan Keuangan",
        value="\n".join([
            row("D/E Ratio",    "de_ratio",     lower_better=True,  fmt=lambda v: f"{v:.1f}" if v else "N/A"),
            row("Current Ratio","current_ratio",lower_better=False, fmt=_x),
            row("Quick Ratio",  "quick_ratio",  lower_better=False, fmt=_x),
        ]), inline=False)

    # Pertumbuhan
    e.add_field(name="🚀 Pertumbuhan (YoY)",
        value="\n".join([
            row("Rev Growth",  "rev_growth", lower_better=False, fmt=_pct),
            row("EPS Growth",  "eps_growth", lower_better=False, fmt=_pct),
        ]), inline=False)

    # Dividen
    e.add_field(name="💰 Dividen",
        value="\n".join([
            row("Div Yield",   "div_yield",    lower_better=False, fmt=_pct),
            row("Payout Ratio","payout_ratio", lower_better=True,  fmt=_pct),
        ]), inline=False)

    # Skor akhir
    w1, w2 = winner(fa1["score"], fa2["score"], lower_better=False)
    e.add_field(name="🎯 Skor Akhir",
        value=(
            f"{w1} **{c1}**: {score_bar(fa1['score'])} — {fa1['verdict']}\n"
            f"{w2} **{c2}**: {score_bar(fa2['score'])} — {fa2['verdict']}"
        ), inline=False)

    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="fascan")
async def fascan_cmd(ctx, filter_str: str = "all"):
    """
    !fascan            → semua (default)
    !fascan under      → hanya undervalued (skor ≥ 55)
    !fascan over       → hanya overvalued (skor < 40)
    !fascan [sektor]   → filter per sektor
    """
    target_codes = WATCHLIST_FLAT
    label = f"Semua ({len(WATCHLIST_FLAT)} saham)"
    if filter_str.lower() in SEKTOR_MAP:
        target_codes = SEKTOR_MAP[filter_str.lower()]
        label = f"Sektor {filter_str.upper()} ({len(target_codes)} saham)"

    m = await ctx.send(f"⏳ Scanning fundamental **{label}**... (~{len(target_codes)*2}s)")
    results = []
    for code in target_codes:
        r = await asyncio.to_thread(get_fundamental, code)
        if r:
            fa = analyze_fundamental(r)
            results.append((r, fa))
    results.sort(key=lambda x: x[1]["score"], reverse=True)

    # Filter tampilan
    fl = filter_str.lower()
    if fl == "under":
        show = [(r, fa) for r, fa in results if fa["score"] >= 55]
        title_tag = "🟢 Undervalued"
    elif fl == "over":
        show = [(r, fa) for r, fa in results if fa["score"] < 40]
        title_tag = "🔴 Overvalued"
    else:
        show = results
        title_tag = "📊 Semua"

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🔬 FA Scan — {title_tag} | {label}",
        description=f"{now_str} | {len(results)} saham dianalisa",
        color=0x4f98a3, timestamp=datetime.now())

    # Undervalued
    under = [(r, fa) for r, fa in show if fa["score"] >= 55][:8]
    if under:
        lines = []
        for r, fa in under:
            gm = fa.get("graham_margin")
            gm_str = f" MoS:{gm:.0f}%" if gm and gm > 0 else ""
            lines.append(
                f"`{r['code']}` **{fa['score']}pt** | "
                f"P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))} "
                f"ROE:{_pct(r.get('roe'))}{gm_str}"
            )
        e.add_field(name=f"🟢 Undervalued / Cukup Murah ({len(under)})",
            value="\n".join(lines), inline=False)

    # Fair Value
    fair = [(r, fa) for r, fa in show if 40 <= fa["score"] < 55][:5]
    if fair:
        lines = [
            f"`{r['code']}` **{fa['score']}pt** | P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))}"
            for r, fa in fair
        ]
        e.add_field(name=f"🟡 Fair Value ({len(fair)})", value="\n".join(lines), inline=False)

    # Overvalued
    over = [(r, fa) for r, fa in show if fa["score"] < 40][:5]
    if over:
        lines = [
            f"`{r['code']}` **{fa['score']}pt** | P/E:{_x(r.get('pe'))} P/B:{_x(r.get('pb'))}"
            for r, fa in over
        ]
        e.add_field(name=f"🔴 Overvalued ({len(over)})", value="\n".join(lines), inline=False)

    e.add_field(name="",
        value="Gunakan `!fa [KODE]` untuk detail lengkap per saham", inline=False)
    e.set_footer(text=f"Orion v2.0.6 • ⚠️ Bukan rekomendasi investasi")
    await m.delete()
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="weeklybrief")
async def weeklybrief_cmd(ctx):
    m = await ctx.send("⏳ Menyiapkan Weekly Fundamental Brief...")
    async with ctx.typing():
        e = await build_weekly_brief()
    await m.delete()
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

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
    e.set_footer(text="Orion — Edukasi Saham | !kamus [istilah] | !edu [topik]")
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
    e.set_footer(text=f"Orion — Edukasi Saham | {datetime.now(WIB).strftime('%H:%M WIB')}")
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
    e.set_footer(text="Orion — Edukasi Saham | Lesson berputar tiap minggu")
    return e

# ── Edu Commands ──────────────────────────────────────────────────────────────
@bot.command(name="edu")
async def edu_cmd(ctx, *, topik: str = None):
    if topik is None:
        keys = list(EDU_TOPICS.keys())
        cats = {}
        for k in keys:
            cat = EDU_TOPICS[k]["kategori"]
            cats.setdefault(cat, []).append(k)
        e = discord.Embed(
            title="📚 Daftar Topik Edukasi",
            description="Gunakan `!edu [topik]` untuk belajar. Contoh: `!edu rsi`",
            color=0x4f98a3)
        for cat, ks in cats.items():
            e.add_field(name=cat,
                value=" ".join([f"`{k}`" for k in ks]), inline=False)
        e.add_field(name="🔍 Alias yang tersedia",
            value="`bb`, `sr`, `per`, `pbv`, `bi rate`, `kurs`, dll → ketik `!edu [alias]`", inline=False)
        e.set_footer(text="!kamus [istilah] | !edu [topik] | !weeklybrief")
        await ctx.send(embed=e)
        return

    key = topik.lower().strip()
    key = EDU_ALIASES.get(key, key)
    if key not in EDU_TOPICS:
        # Fuzzy: cari topik yang mengandung kata kunci
        matches = [k for k in EDU_TOPICS if key in k or key in EDU_TOPICS[k]["judul"].lower()]
        if matches:
            key = matches[0]
        else:
            await ctx.send(f"❌ Topik `{topik}` tidak ditemukan. Ketik `!edu` untuk daftar lengkap."); return

    await ctx.message.add_reaction("✅")
    await ctx.send(embed=edu_topic_embed(key))

@bot.command(name="kamus")
async def kamus_cmd(ctx, *, istilah: str = None):
    if istilah is None:
        half = len(KAMUS) // 2
        items = list(KAMUS.items())
        e = discord.Embed(title="📖 Kamus Istilah Saham & Ekonomi",
            description="Ketik `!kamus [istilah]` untuk definisi lengkap", color=0x4f98a3)
        e.add_field(name="Tersedia",
            value=" ".join([f"`{k}`" for k in KAMUS.keys()]), inline=False)
        await ctx.send(embed=e)
        return

    key = istilah.lower().strip().replace(" ", "_").replace("/", "_")
    key = EDU_ALIASES.get(istilah.lower().strip(), key)
    if key not in KAMUS:
        matches = [k for k in KAMUS if key in k]
        if matches:
            key = matches[0]
        else:
            await ctx.send(f"❌ Istilah `{istilah}` tidak ada di kamus. Ketik `!kamus` untuk daftar."); return

    e = discord.Embed(
        title=f"📖 {key.upper()}",
        description=KAMUS[key],
        color=0x4f98a3, timestamp=datetime.now())
    e.set_footer(text="Orion — Kamus Istilah | !edu [topik] untuk penjelasan lengkap")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="regime")
async def regime_cmd(ctx):
    """Deteksi kondisi pasar IHSG saat ini + chart 6 bulan."""
    async with ctx.typing():
        reg, chart_buf = await asyncio.gather(
            asyncio.to_thread(get_market_regime),
            asyncio.to_thread(generate_chart, "IHSG", "6mo"),
        )
    if reg is None:
        await ctx.send("❌ Gagal mengambil data IHSG untuk analisa regime"); return
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🌐 Market Regime — IHSG",
        description=f"**{reg['regime']}**\n\n{reg['desc']}",
        color=reg["color"], timestamp=datetime.now())
    above200_str = "✅ Di atas" if reg["above200"] else "❌ Di bawah"
    above50_str  = "✅ Di atas" if reg["above50"]  else "❌ Di bawah"
    e.add_field(name="📊 Data IHSG", value=(
        f"• Level: **{reg['ihsg']:,.2f}**\n"
        f"• EMA 200: **{reg['ema200']:,.2f}** — {above200_str}\n"
        f"• EMA 50:  **{reg['ema50']:,.2f}** — {above50_str}"), inline=True)
    e.add_field(name="📉 Trend Strength", value=(
        f"• ADX: **{reg['adx']}** {'🟢 Trending' if reg['trending'] else '🟡 Sideways'}\n"
        f"• +DI: **{reg['pdi']:.1f}** | -DI: **{reg['ndi']:.1f}**\n"
        f"• Dominan: {'📈 Bullish' if reg['pdi']>reg['ndi'] else '📉 Bearish'}"), inline=True)

    # EIDO — leading indicator sentimen asing (NYSE close ~04:00 WIB)
    eido = reg.get("eido")
    if eido:
        _p1 = eido.get("pct_1d")
        _p5 = eido.get("pct_5d")
        _p1_icon = "🟢" if (_p1 or 0) > 0 else "🔴" if (_p1 or 0) < 0 else "⚪"
        _p5_icon = "🟢" if (_p5 or 0) > 0 else "🔴" if (_p5 or 0) < 0 else "⚪"
        _p5_str = f"{_p5:+.2f}%" if _p5 is not None else "N/A"
        _ema200_flag = "✅ Di atas" if eido['above_ema200'] else "⚠️ Di bawah"
        _ema50_flag  = "✅ Di atas" if eido['above_ema50']  else "⚠️ Di bawah"
        e.add_field(name="🌎 Sentimen Asing — EIDO (MSCI Indonesia)", value=(
            f"• Harga: **${eido['price']:.2f}**\n"
            f"• Overnight (1D): {_p1_icon} **{_p1:+.2f}%**\n"
            f"• 5-hari: {_p5_icon} **{_p5_str}**\n"
            f"• Trend: {eido['trend_label']}\n"
            f"• EMA50: {_ema50_flag} | EMA200: {_ema200_flag}\n"
            f"_Close NYSE **{eido['last_date_nyt']}** ≈ **{eido['wib_close_date']} 04:00 WIB** "
            f"(EIDO di-tag dengan tanggal NYT, tapi close-nya jatuh di dini hari WIB hari berikutnya — jadi ini data terbaru, bukan kadaluarsa)._"),
            inline=False)
        # Flags (overnight significant / divergence)
        _flags = reg.get("eido_flags") or []
        if _flags:
            e.add_field(name="🚨 Flag EIDO ↔ IHSG",
                value="\n".join([f"• {f}" for f in _flags]), inline=False)
    else:
        e.add_field(name="🌎 Sentimen Asing — EIDO",
            value="_Data EIDO tidak tersedia (weekend/holiday/network)._", inline=False)

    strategy = {
        "🟢 BULL MARKET":               "BUY on dip ke EMA 20/50. Trailing stop ikuti EMA.",
        "🔴 BEAR MARKET":               "Hindari BUY. Tunggu konfirmasi reversal. Prioritaskan cash.",
        "🟠 KOREKSI DALAM UPTREND":     "Kurangi posisi. Beli kembali jika mantul dari EMA 200.",
        "🟡 SIDEWAYS / KONSOLIDASI":    "Range trading. Beli di support, jual di resistance. SL ketat.",
        "🟡 MIXED":                      "Kurangi ukuran posisi 50%. Tunggu breakout arah.",
    }
    e.add_field(name="💡 Strategi yang Disarankan",
        value=strategy.get(reg["regime"], "Tunggu konfirmasi lebih lanjut."), inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

    # Attach IHSG chart (candlestick 6bln + EMA20/50/100/200 + BB + Supertrend + RSI + MACD)
    await ctx.message.add_reaction("✅")
    if chart_buf is not None:
        file = discord.File(chart_buf, filename="ihsg_chart.png")
        e.set_image(url="attachment://ihsg_chart.png")
        await ctx.send(embed=e, file=file)
    else:
        await ctx.send(embed=e)

@bot.command(name="sizing")
async def sizing_cmd(ctx, code: str = "BBCA", account: str = "10000000", risk_pct: str = "2"):
    """
    !sizing [KODE] [modal] [risk%]
    Hitung ukuran posisi optimal berdasarkan % risiko akun.
    Contoh: !sizing BBCA 10000000 2
    """
    try:
        modal = float(account.replace(",","").replace(".",""))
        rpct  = float(risk_pct) / 100
    except:
        await ctx.send("⚠️ Format: `!sizing [KODE] [modal] [risk%]`\nContoh: `!sizing BBCA 10000000 2`"); return

    async with ctx.typing():
        r = await asyncio.to_thread(generate_signal, code)
    if r is None:
        await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia"); return

    price = r["price"]; atr = r["atr"]
    # Tiga skenario SL
    scenarios = [
        ("Konservatif", price - 2.0*atr),
        ("Normal",      price - 1.5*atr),
        ("Agresif",     price - 1.0*atr),
    ]
    risk_per_trade = modal * rpct
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"📐 Position Sizing — {code.upper()}",
        description=(
            f"**Modal:** Rp {modal:,.0f}\n"
            f"**Risiko per trade:** {risk_pct}% = **Rp {risk_per_trade:,.0f}**\n"
            f"**Harga:** Rp {price:,.0f} | ATR: Rp {atr:,.0f}"),
        color=0x4f98a3, timestamp=datetime.now())
    for label, sl in scenarios:
        sl = round(sl, 0)
        risk_per_lot = price - sl
        if risk_per_lot <= 0: continue
        lot     = int(risk_per_trade / risk_per_lot)
        nominal = lot * price
        pct_sl  = round((price - sl) / price * 100, 1)
        tp1     = round(price + 2 * atr, 0)
        profit_if_tp1 = lot * (tp1 - price)
        e.add_field(
            name=f"{'🟢' if label=='Konservatif' else '🟡' if label=='Normal' else '🔴'} {label} (SL={sl:,.0f})",
            value=(
                f"• Stop Loss: **Rp {sl:,.0f}** (-{pct_sl}%)\n"
                f"• Lot (lembar): **{lot:,}** | Nominal: **Rp {nominal:,.0f}**\n"
                f"• Maks rugi: **Rp {lot*risk_per_lot:,.0f}** = {risk_pct}% modal\n"
                f"• Potensi profit TP1: **Rp {profit_if_tp1:,.0f}** (R:R 1:2)"),
            inline=False)
    e.add_field(name="⚠️ Catatan",
        value="Jangan pernah risiko > 2% per trade. Konsisten = kunci survival jangka panjang.",
        inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="trail")
async def trail_cmd(ctx, code: str = "BBCA", entry: str = None):
    """
    !trail [KODE] [harga_entry]
    Hitung trailing stop berdasarkan ATR dari harga entry.
    Contoh: !trail BBCA 9500
    """
    async with ctx.typing():
        r = await asyncio.to_thread(generate_signal, code)
    if r is None:
        await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia"); return

    try:
        entry_price = float(entry.replace(",","")) if entry else r["price"]
    except:
        entry_price = r["price"]

    price = r["price"]; atr = r["atr"]
    profit_pct = round((price - entry_price) / entry_price * 100, 2) if entry_price else 0
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🛡 Trailing Stop — {code.upper()}",
        description=(
            f"**Entry:** Rp {entry_price:,.0f}\n"
            f"**Harga saat ini:** Rp {price:,.0f} "
            f"({'🟢 +' if profit_pct>=0 else '🔴 '}{profit_pct}%)\n"
            f"**ATR(14):** Rp {atr:,.0f}"),
        color=0x4f98a3, timestamp=datetime.now())
    levels = [
        ("🟢 Konservatif (2×ATR)",  price - 2.0*atr, "Untuk swing trader, ruang nafas lebih lebar"),
        ("🟡 Normal (1.5×ATR)",     price - 1.5*atr, "Standar untuk sebagian besar setup"),
        ("🔴 Agresif (1×ATR)",      price - 1.0*atr, "Untuk scalper atau lock profit lebih cepat"),
    ]
    for label, sl, tip in levels:
        sl = round(sl, 0)
        locked = round(price - entry_price - (price - sl), 0) if entry else None
        locked_str = f"\n• Profit terkunci: **Rp {locked:,.0f}**" if locked and locked > 0 else ""
        e.add_field(name=label, value=(
            f"• Trailing SL: **Rp {sl:,.0f}** (-{round((price-sl)/price*100,1)}% dari harga kini)\n"
            f"• Jarak dari entry: **{round((sl-entry_price)/entry_price*100,2)}%**"
            f"{locked_str}\n• _{tip}_"), inline=False)
    e.add_field(name="💡 Cara Pakai",
        value="Geser SL ke atas setiap harga naik 1×ATR. Jangan pernah turunkan SL.",
        inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

@bot.command(name="correlasi")
async def correlasi_cmd(ctx, sektor: str = None):
    """
    !correlasi           → korelasi antar sektor utama
    !correlasi [sektor]  → korelasi saham dalam sektor
    """
    target = SEKTOR_MAP.get(sektor.lower(), None) if sektor else None
    if target is None:
        # Korelasi antar wakil sektor
        target = ["BBCA","ADRO","ASII","TLKM","ICBP","ANTM","BREN","BSDE"]
        label  = "Wakil Sektor Utama"
    else:
        label = sektor.upper()

    m = await ctx.send(f"⏳ Menghitung korelasi **{label}**...")
    async with ctx.typing():
        def _calc():
            prices = {}
            for code in target:
                df = get_df(code, "6mo", "1d")
                if df is not None:
                    prices[code] = df["Close"].squeeze().pct_change().dropna()
            if len(prices) < 2: return None
            return pd.DataFrame(prices).corr()
        corr = await asyncio.to_thread(_calc)

    await m.delete()
    if corr is None:
        await ctx.send("❌ Data tidak cukup untuk menghitung korelasi"); return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🔗 Matriks Korelasi — {label}",
        description="Korelasi harga (6 bulan). **> 0.7** = sangat berkorelasi (risiko ganda jika dipegang bersamaan).",
        color=0x4f98a3, timestamp=datetime.now())
    codes = list(corr.columns)
    for c1 in codes:
        pairs = []
        for c2 in codes:
            if c1 == c2: continue
            v = corr.loc[c1, c2]
            icon = "🔴" if v > 0.7 else "🟡" if v > 0.4 else "🟢"
            pairs.append(f"`{c2}` {icon} **{v:.2f}**")
        e.add_field(name=f"📌 {c1}", value="  ".join(pairs), inline=False)
    e.add_field(name="📖 Legenda",
        value="🔴 > 0.7 Berkorelasi tinggi  🟡 0.4–0.7 Sedang  🟢 < 0.4 Rendah / Diversifikasi baik",
        inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now_str}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

# ── Backtest API wrapper (dipanggil dari dashboard) ──────────────────────────


@bot.command(name="backtest")
async def backtest_cmd(ctx, code: str = "BBCA", period: str = "2y"):
    """
    !backtest [KODE] [period]
    Historical simulation Setup Engine — replay detect_swing_setup() bar-by-bar.
    Logika entry/exit SAMA PERSIS dengan !signal. Trailing stop 3-fase.
    Period: 1y, 2y (default), 3y
    """
    if period not in ["1y","2y","3y"]:
        await ctx.send("Period valid: `1y` `2y` `3y`"); return
    m = await ctx.send(f"⏳ Backtest Setup Engine **{code.upper()}** ({period}) — ini mungkin 15–30 detik...")
    async with ctx.typing():
        def _run_backtest():
            df_full = get_df(code, period, "1d")
            if df_full is None or len(df_full) < 100:
                return None, None, {}

            close = df_full["Close"].squeeze()
            high  = df_full["High"].squeeze()
            low   = df_full["Low"].squeeze()
            vol   = df_full["Volume"].squeeze()

            # ── Pre-compute series (O(n)) untuk scalar lookups cepat ──
            rsi_s             = calc_rsi(close)
            macd_l, macd_sg, macd_h = calc_macd(close)
            ema20_s           = close.ewm(span=20,  adjust=False).mean()
            ema50_s           = close.ewm(span=50,  adjust=False).mean()
            ema100_s          = close.ewm(span=100, adjust=False).mean()
            ema200_s          = close.ewm(span=200, adjust=False).mean()
            atr_full          = calc_atr(df_full)
            adx_full, _, _, _ = calc_adx(df_full)
            st_full, st_sup_full, st_res_full = calc_supertrend(df_full)
            psar_full, _      = calc_psar(df_full)
            bb_u, bb_l, bb_m  = calc_bb(close)
            _bb_w_pct_s       = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
            bb_w_avg_s        = _bb_w_pct_s.rolling(50, min_periods=10).mean()
            mfi_full          = calc_mfi(df_full)
            cmf_full          = calc_cmf(df_full)
            vol_avg_s         = vol.rolling(20).mean()

            SETUP_COLORS = {
                "Donchian-Break":    "#ff9800",
                "Weakness-Recovery": "#e91e63",
                "Pullback-Uptrend":  "#4caf50",
                "Breakout-Volume":   "#2196f3",
                "Golden-Cross":      "#9c27b0",
                "Ichimoku-Break":    "#00bcd4",
                "Cup-Handle":        "#ff5722",
                "Flag-Continuation": "#8bc34a",
            }

            results      = []
            equity       = [100.0]
            exit_markers = []   # (equity_index, setup_name, outcome)
            setup_stats  = {}   # setup_name → {wins, losses, gain_sum, loss_sum}
            position     = None
            hold_days    = 0
            MAX_HOLD     = {"1y": 22, "2y": 30, "3y": 44}.get(period, 30)

            warmup = min(200, len(df_full) - 30)
            if warmup < 60:
                return None, None, {}

            for i in range(warmup, len(df_full)):
                px  = _safe_float(close.iloc[i])
                h_v = _safe_float(high.iloc[i])
                l_v = _safe_float(low.iloc[i])
                dt  = str(df_full.index[i])[:10]
                if px <= 0:
                    continue

                # ── Exit check ───────────────────────────────────────
                if position is not None:
                    hold_days += 1
                    s = position
                    outcome = None; exit_price = None; exit_reason = None

                    # ── 3-phase trailing stop ─────────────────────────
                    # Phase 1: entry → TP1  |  SL = original SL
                    # Phase 2: TP1 hit      |  SL geser ke entry (breakeven)
                    # Phase 3: TP2 hit      |  SL geser ke TP1 (lock profit)
                    ph = s["phase"]
                    if l_v <= s["sl"]:
                        if ph == 1:
                            exit_price = s["sl"]; exit_reason = "hit SL"; outcome = "loss"
                        elif ph == 2:
                            exit_price = s["entry"]; exit_reason = "breakeven exit"; outcome = "win"
                        else:  # phase 3 — SL is at TP1
                            exit_price = s["tp1"]; exit_reason = "lock TP1"; outcome = "win"
                    elif ph == 1 and h_v >= s["tp1"]:
                        s["phase"] = 2
                        s["sl"] = s["entry"]   # SL geser ke entry
                    elif ph == 2 and h_v >= s["tp2"]:
                        s["phase"] = 3
                        s["sl"] = s["tp1"]     # SL geser ke TP1
                    elif hold_days >= MAX_HOLD:
                        exit_price = px; exit_reason = "max hold"
                        # Phase 3: SL sudah di TP1, harga pasti ≥ TP1
                        outcome = "win" if px >= s["entry"] else "loss"

                    if outcome is not None:
                        gain = round((exit_price - s["entry"]) / s["entry"] * 100, 2)
                        results.append({
                            "outcome": outcome, "gain": gain,
                            "entry": s["entry"], "exit": exit_price,
                            "date_in": s["date"], "date_out": dt,
                            "hold": hold_days, "exit_reason": exit_reason,
                            "setup": s["setup"],
                        })
                        equity.append(equity[-1] * (1 + gain / 100))
                        exit_markers.append((len(equity) - 1, s["setup"], outcome))
                        st_key = s["setup"]
                        if st_key not in setup_stats:
                            setup_stats[st_key] = {"wins":0,"losses":0,"gain_sum":0.0,"loss_sum":0.0}
                        if outcome == "win":
                            setup_stats[st_key]["wins"] += 1
                            setup_stats[st_key]["gain_sum"] += gain
                        elif outcome == "loss":
                            setup_stats[st_key]["losses"] += 1
                            setup_stats[st_key]["loss_sum"] += gain
                        position = None; hold_days = 0
                    continue  # skip entry scan bar ini

                # ── Per-bar indicator values ──────────────────────────
                atr_v  = _safe_float(atr_full.iloc[i])
                adx_v  = _safe_float(adx_full.iloc[i])
                ema20  = _safe_float(ema20_s.iloc[i])
                ema50  = _safe_float(ema50_s.iloc[i])
                ema100 = _safe_float(ema100_s.iloc[i])
                ema200 = _safe_float(ema200_s.iloc[i])
                rsi_v  = _safe_float(rsi_s.iloc[i])
                mhi_v  = _safe_float(macd_h.iloc[i])
                st_b   = int(st_full.iloc[i]) == 1
                st_line_v = round(_safe_float(st_sup_full.iloc[i]) if st_b
                                  else _safe_float(st_res_full.iloc[i]), 0)
                psar_b = _safe_float(psar_full.iloc[i]) < px
                bbu_v  = _safe_float(bb_u.iloc[i])
                bbl_v  = _safe_float(bb_l.iloc[i])
                mfi_v  = _safe_float(mfi_full.iloc[i])
                cmf_v  = _safe_float(cmf_full.iloc[i])
                vol_now = _safe_float(vol.iloc[i])
                vol_avg = _safe_float(vol_avg_s.iloc[i]) \
                          if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                if atr_v <= 0 or any(v != v for v in [atr_v, adx_v, ema200, rsi_v]):
                    continue
                vol_ratio = vol_now / vol_avg if vol_avg > 0 else 1.0
                bbm_v    = _safe_float(bb_m.iloc[i])
                bb_w     = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
                bb_w_avg = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w

                # Hard quality filter: gorengan + likuiditas (sama dengan !signal)
                if px < 50:
                    continue
                if vol_avg < 500_000:
                    continue

                # ── Bangun _swing_ctx — df sliced (no lookahead) ──────
                df_slice = df_full.iloc[:i + 1]
                try:
                    resist_l, support_l = find_sr_levels(df_slice)
                except Exception:
                    resist_l, support_l = [], []
                try:
                    ichi = calc_ichimoku(df_slice)
                except Exception:
                    ichi = {}
                try:
                    _rsi_sl = calc_rsi(df_slice["Close"].squeeze())
                    divergence = detect_rsi_divergence(
                        df_slice["Close"].squeeze(), _rsi_sl)
                except Exception:
                    divergence = ""
                try:
                    candles_l = detect_candle_pattern(df_slice)
                except Exception:
                    candles_l = []
                candles_str = " ".join(candles_l) if candles_l else ""
                strong_bull_candle = any(pn in candles_str
                    for pn in ["Hammer", "Bullish Engulfing", "Morning Star"])
                strong_bear_candle = any(pn in candles_str
                    for pn in ["Shooting Star", "Bearish Engulfing", "Evening Star"])
                try:
                    _tp = _classify_trend_profile(
                        df_slice, atr_v, adx_v, ema20, ema50, ema100, ema200, px)
                except Exception:
                    _tp = {"state": "UNKNOWN"}
                try:
                    _trend = _calc_trendiness_score(
                        df_slice, lookback=min(126, len(df_slice) - 1))
                except Exception:
                    _trend = {"score": 50, "label": "MIXED", "avg_trend_len": None}

                _swing_ctx = {
                    "code": code, "df": df_slice, "price": px, "atr": atr_v,
                    "ema20": ema20, "ema50": ema50, "ema100": ema100, "ema200": ema200,
                    "rsi": rsi_v, "macd_hist": mhi_v, "adx": adx_v,
                    "vol_ratio": vol_ratio, "avg_vol_20": vol_avg,
                    "support": support_l, "resist": resist_l,
                    "bb_upper": bbu_v, "bb_lower": bbl_v,
                    "bb_width": bb_w, "bb_width_avg": bb_w_avg,
                    "st_bull": st_b, "st_line": st_line_v,
                    "psar_bull": psar_b,
                    "mfi": mfi_v, "cmf": cmf_v,
                    "divergence": divergence, "candles": candles_l,
                    "strong_bull_candle": strong_bull_candle,
                    "strong_bear_candle": strong_bear_candle,
                    "mtf_data": {}, "regime": "UNKNOWN",
                    "ichi": ichi, "mf_5d": 0, "mf_20d": 0,
                    "trend_profile": _tp, "trendiness": _trend,
                    "_st_series": st_full.iloc[:i + 1],  # pre-computed slice
                }

                try:
                    setup = detect_swing_setup(_swing_ctx)
                except Exception:
                    setup = None
                if not setup:
                    continue

                # ── Entry ─────────────────────────────────────────────
                entry      = setup.get("best_entry") or setup.get("entry_zone_lo") or px
                sl         = setup.get("sl") or round(px - 1.5 * atr_v, 0)
                tp1        = setup.get("tp1") or round(px + 1.5 * atr_v, 0)
                tp2        = setup.get("tp2") or round(px + 3.0 * atr_v, 0)
                setup_name = setup.get("setup_type", "Unknown")
                if sl >= entry or tp1 <= entry:
                    continue  # level tidak valid
                position = {
                    "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                    "date": dt, "setup": setup_name, "phase": 1,
                }
                hold_days = 0

            # ── Tutup posisi terakhir jika masih open ─────────────────
            if position is not None:
                px = _safe_float(close.iloc[-1])
                dt = str(df_full.index[-1])[:10]
                gain = round((px - position["entry"]) / position["entry"] * 100, 2)
                outcome = "win" if gain > 0 else "loss"
                results.append({
                    "outcome": outcome, "gain": gain,
                    "entry": position["entry"], "exit": px,
                    "date_in": position["date"], "date_out": dt + " (open)",
                    "hold": hold_days, "exit_reason": "still open",
                    "setup": position["setup"],
                })
                equity.append(equity[-1] * (1 + gain / 100))
                st_key = position["setup"]
                if st_key not in setup_stats:
                    setup_stats[st_key] = {"wins":0,"losses":0,"gain_sum":0.0,"loss_sum":0.0}
                if outcome == "win":
                    setup_stats[st_key]["wins"] += 1; setup_stats[st_key]["gain_sum"] += gain
                else:
                    setup_stats[st_key]["losses"] += 1; setup_stats[st_key]["loss_sum"] += gain

            if not results:
                return None, None, {}

            # ── Chart (dark theme) ────────────────────────────────────
            plt.style.use("dark_background")
            fig, axes = plt.subplots(2, 1, figsize=(14, 7),
                                     gridspec_kw={"height_ratios": [2, 1]})
            fig.patch.set_facecolor("#1a1a2e")
            fig.suptitle(f"Backtest Setup Engine — {code.upper()} ({period})",
                         fontsize=13, fontweight="bold", color="white")

            ax1 = axes[0]
            ax1.set_facecolor("#16213e")
            eq_x = list(range(len(equity)))
            ax1.fill_between(eq_x, 100, equity,
                             where=[e >= 100 for e in equity], alpha=0.2, color="#00c853")
            ax1.fill_between(eq_x, 100, equity,
                             where=[e < 100 for e in equity], alpha=0.2, color="#f44336")
            ax1.plot(eq_x, equity, color="#64b5f6", linewidth=1.8)
            ax1.axhline(100, color="#607d8b", linestyle="--", alpha=0.6, linewidth=0.8)
            ax1.set_ylabel("Equity (%)", color="white", fontsize=10)
            ax1.set_title(f"Modal 100% → {equity[-1]:.1f}% | {len(results)} trades",
                          color="white", fontsize=11)
            ax1.tick_params(colors="white"); ax1.grid(True, alpha=0.15)
            for eq_idx, sname, out in exit_markers:
                mk = "^" if out == "win" else "v"
                mc = "#00c853" if out == "win" else "#f44336"
                if eq_idx < len(equity):
                    ax1.plot(eq_idx, equity[eq_idx], marker=mk, color=mc,
                             markersize=7, alpha=0.8, zorder=5)

            ax2 = axes[1]
            ax2.set_facecolor("#16213e")
            gains = [r["gain"] for r in results]
            bar_colors = [SETUP_COLORS.get(r["setup"], "#888888") for r in results]
            ax2.bar(range(len(gains)), gains, color=bar_colors, width=0.8, alpha=0.85)
            ax2.axhline(0, color="#607d8b", linewidth=0.8)
            ax2.set_ylabel("Gain %", color="white", fontsize=9)
            ax2.set_xlabel("Trade #", color="white", fontsize=9)
            ax2.set_title("Per-Trade Return (warna = jenis setup)", color="white", fontsize=10)
            ax2.tick_params(colors="white"); ax2.grid(True, alpha=0.15)
            from matplotlib.patches import Patch
            legend_elements = [Patch(facecolor=v, label=k)
                               for k, v in SETUP_COLORS.items()
                               if any(r["setup"] == k for r in results)]
            if legend_elements:
                ax2.legend(handles=legend_elements, loc="upper right", fontsize=7,
                           facecolor="#1a1a2e", edgecolor="#607d8b", labelcolor="white")

            plt.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=130, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            plt.close(fig)
            plt.style.use("default")
            buf.seek(0)
            return results, buf, setup_stats

        results, chart_buf, setup_stats = await asyncio.to_thread(_run_backtest)
    await m.delete()
    if not results:
        await ctx.send(f"Tidak cukup sinyal ditemukan untuk **{code.upper()}** dalam {period}"); return

    # ── Statistik ────────────────────────────────────────────────────────
    MAX_HOLD_DISP = {"1y": 22, "2y": 30, "3y": 44}.get(period, 30)
    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    # WR: breakeven = win (tidak rugi)
    wr     = round(len(wins) / len(results) * 100, 1) if results else 0.0
    avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0.0
    avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0.0
    exp    = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) \
             if losses and avg_l != 0 else 999.0
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)

    peak_eq = 100.0; max_dd = 0.0; cur_eq = 100.0
    for r in results:
        cur_eq *= (1 + r["gain"] / 100)
        if cur_eq > peak_eq: peak_eq = cur_eq
        dd = (cur_eq - peak_eq) / peak_eq * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)

    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out:
            cur_streak += 1
        else:
            cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)

    color_embed = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    e = discord.Embed(
        title=f"Backtest Setup Engine — {code.upper()} ({period})",
        description=(
            f"Historical simulation | Logika SAMA PERSIS dengan `!signal` | "
            f"**{len(results)} trades** | Max hold **{MAX_HOLD_DISP}d**"
        ),
        color=color_embed, timestamp=datetime.now())

    e.add_field(name="Statistik Utama", value=(
        f"Total Trades: **{len(results)}** (Win: {len(wins)} | Loss: {len(losses)})\n"
        f"Win Rate: **{wr}%** {'✅' if wr>=55 else '⚠️' if wr>=45 else '❌'}\n"
        f"Profit Factor: **{pf}x**\n"
        f"Avg Hold: **{avg_hold}d**"), inline=True)

    e.add_field(name="Return & Risk", value=(
        f"Total Return: **{total_return:+.2f}%** {'✅' if total_return>0 else '❌'}\n"
        f"Avg Gain: **+{avg_g}%** | Avg Loss: **{avg_l}%**\n"
        f"Expected Value: **{exp:+.2f}%/trade**\n"
        f"Max Drawdown: **{max_dd}%**\n"
        f"R:R Aktual: **1:{round(abs(avg_g/avg_l),2) if avg_l else 'N/A'}**"), inline=True)

    e.add_field(name="Streak", value=(
        f"Win Streak Max: **{max_win_streak}**\n"
        f"Loss Streak Max: **{max_loss_streak}**"), inline=True)

    # Per-setup breakdown
    if setup_stats:
        lines = []
        for sname, ss in sorted(setup_stats.items(),
                                 key=lambda x: -(x[1]["wins"] + x[1]["losses"])):
            total_s = ss["wins"] + ss["losses"]
            wr_s    = round(ss["wins"] / total_s * 100) if total_s else 0
            ag_s    = round(ss["gain_sum"] / ss["wins"], 1) if ss["wins"] else 0.0
            al_s    = round(ss["loss_sum"] / ss["losses"], 1) if ss["losses"] else 0.0
            lines.append(f"**{sname}** ({total_s}×) — WR {wr_s}% | +{ag_s}% / {al_s}%")
        e.add_field(name="Per-Setup Breakdown",
                    value="\n".join(lines) or "—", inline=False)

    # 5 trade terakhir
    sample = results[-5:]
    e.add_field(name="5 Trade Terakhir",
        value="\n".join([
            f"`{r['date_in']}` **{r['setup']}** {r['entry']:,.0f}→{r['exit']:,.0f} "
            f"({r['hold']}h) {'✅ +' if r['outcome']=='win' else '❌ '}{r['gain']}% "
            f"[{r.get('exit_reason','')}]"
            for r in sample]), inline=False)

    if wr >= 60 and exp > 0.5 and pf >= 1.5:
        rating = "⭐⭐⭐ A+ (Sangat Bagus)"
    elif wr >= 55 and exp > 0 and pf >= 1.2:
        rating = "⭐⭐ A (Bagus)"
    elif wr >= 50 and exp > 0:
        rating = "⭐ B (Cukup)"
    elif wr >= 45:
        rating = "C (Kurang)"
    else:
        rating = "D (Buruk)"
    e.add_field(name="Rating Strategi", value=f"**{rating}**", inline=False)
    e.add_field(name="Disclaimer",
        value="Historical simulation menggunakan `detect_swing_setup()` yang sama persis dengan "
              "`!signal`. Trailing stop 3-fase. Past performance ≠ future results.",
        inline=False)
    e.set_footer(text=f"Orion | Setup Engine v2.0.6 | {now_str}")

    await ctx.message.add_reaction("\u2705")
    if chart_buf:
        await ctx.send(embed=e, file=discord.File(chart_buf, f"backtest_{code.upper()}.png"))
    else:
        await ctx.send(embed=e)

@bot.command(name="btswing")
async def btswing_cmd(ctx, code: str = "BBCA", period: str = "1y"):
    """
    !btswing [KODE] [period]
    Backtest strategi SWING — entry saat swing score >= 5, exit S/R aware.
    Period: 3mo, 6mo, 1y (default), 2y, 3y
    """
    if period not in ["3mo","6mo","1y","2y","3y"]:
        await ctx.send("Period valid: `3mo` `6mo` `1y` `2y` `3y`"); return
    m = await ctx.send(f"Backtesting swing **{code.upper()}** ({period})...")
    async with ctx.typing():
        def _run():
            df = get_df(code, period, "1d")
            if df is None or len(df) < 60: return None, None
            close  = df["Close"].squeeze()
            high   = df["High"].squeeze()
            low    = df["Low"].squeeze()
            vol    = df["Volume"].squeeze()

            # ── Pre-compute indikator ────────────────────────────────
            rsi_s      = calc_rsi(close)
            macd_l, macd_sg, macd_h = calc_macd(close)
            ema20_s    = close.ewm(span=20,  adjust=False).mean()
            ema50_s    = close.ewm(span=50,  adjust=False).mean()
            ema200_s   = close.ewm(span=200, adjust=False).mean()
            atr_s      = calc_atr(df)
            st_s,_,_   = calc_supertrend(df)
            adx_s,_,_,_= calc_adx(df)
            obv_s      = calc_obv(df)
            obv_ema_s  = obv_s.ewm(span=20, adjust=False).mean()
            cmf_s      = calc_cmf(df)
            vol_avg_s  = vol.rolling(20).mean()
            bb_u, bb_l, bb_m = calc_bb(close)

            resist_all, support_all = find_sr_levels(df)

            results   = []
            equity    = [100.0]
            dates     = []
            position  = None
            hold_days = 0
            MAX_HOLD  = {"3mo":15, "6mo":22, "1y":30, "2y":44, "3y":44}.get(period, 30)

            warmup = min(200, len(df) - 20)
            if warmup < 30: return None, None

            for i in range(warmup, len(df)):
                p  = _safe_float(close.iloc[i])
                dt = str(df.index[i])[:10]

                # ── Exit logic ───────────────────────────────────────
                if position is not None:
                    hold_days += 1
                    h_val = _safe_float(high.iloc[i])
                    l_val = _safe_float(low.iloc[i])

                    if l_val <= position["sl"]:
                        gain = round((position["sl"] - position["entry"]) / position["entry"] * 100, 2)
                        results.append({"outcome":"loss","gain":gain,"entry":position["entry"],
                                       "exit":position["sl"],"date_in":position["date"],"date_out":dt,
                                       "hold":hold_days,"exit_reason":"hit SL"})
                        equity.append(equity[-1] * (1 + gain/100))
                        dates.append(dt)
                        position = None; hold_days = 0; continue
                    elif h_val >= position["tp"]:
                        gain = round((position["tp"] - position["entry"]) / position["entry"] * 100, 2)
                        results.append({"outcome":"win","gain":gain,"entry":position["entry"],
                                       "exit":position["tp"],"date_in":position["date"],"date_out":dt,
                                       "hold":hold_days,"exit_reason":"hit TP"})
                        equity.append(equity[-1] * (1 + gain/100))
                        dates.append(dt)
                        position = None; hold_days = 0; continue
                    elif hold_days >= MAX_HOLD:
                        gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                        results.append({"outcome":"win" if gain>0 else "loss","gain":gain,
                                       "entry":position["entry"],"exit":p,
                                       "date_in":position["date"],"date_out":dt,
                                       "hold":hold_days,"exit_reason":"max hold"})
                        equity.append(equity[-1] * (1 + gain/100))
                        dates.append(dt)
                        position = None; hold_days = 0; continue
                    continue

                # ── Swing scoring per bar ────────────────────────────
                rsi_v  = _safe_float(rsi_s.iloc[i])
                mh_v   = _safe_float(macd_h.iloc[i])
                mh_prev= _safe_float(macd_h.iloc[i-1]) if i > 0 else 0
                macd_v = _safe_float(macd_l.iloc[i])
                msig_v = _safe_float(macd_sg.iloc[i])
                ema20  = _safe_float(ema20_s.iloc[i])
                ema50  = _safe_float(ema50_s.iloc[i])
                ema200 = _safe_float(ema200_s.iloc[i])
                atr_v  = _safe_float(atr_s.iloc[i])
                adx_v  = _safe_float(adx_s.iloc[i])
                st_b   = int(st_s.iloc[i]) == 1
                obv_ok = _safe_float(obv_s.iloc[i]) > _safe_float(obv_ema_s.iloc[i])
                cmf_v  = _safe_float(cmf_s.iloc[i])
                vol_now= _safe_float(vol.iloc[i])
                vol_a  = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                vol_ratio = vol_now / vol_a if vol_a > 0 else 1
                bbu_v  = _safe_float(bb_u.iloc[i])
                bbl_v  = _safe_float(bb_l.iloc[i])
                bbm_v  = _safe_float(bb_m.iloc[i])

                if any(v != v for v in [rsi_v, mh_v, ema200, atr_v]): continue
                if atr_v <= 0: continue

                golden_cross = mh_prev <= 0 and mh_v > 0

                # ── Swing score (0-10) — sama dengan analyze_swing ───
                score = 0
                # RSI zona swing (35-65)
                if not (35 <= rsi_v <= 65): continue
                score += 1
                # MACD
                if golden_cross: score += 2
                elif mh_v > 0 and macd_v > msig_v: score += 1.5
                elif mh_v > 0: score += 1
                else: continue  # MACD bearish, skip
                # Di atas EMA20
                if p > ema20: score += 1
                else: continue
                # EMA50 bonus
                if p > ema50: score += 0.5
                # EMA200 bonus
                if p > ema200: score += 0.5
                # Volume
                if vol_ratio >= 1.5: score += 1.5
                elif vol_ratio >= 1.0: score += 0.5
                else: score -= 0.5
                # Supertrend
                if st_b: score += 1
                else: continue
                # ADX
                if adx_v >= 25: score += 0.5
                # OBV
                if obv_ok: score += 0.5
                # CMF
                if cmf_v > 0.05: score += 0.5
                # Support proximity
                ns = max([s for s in support_all if s < p], default=None)
                if ns and (p - ns) / p < 0.03: score += 0.5
                # BB squeeze
                bb_width = (bbu_v - bbl_v) / bbm_v * 100 if bbm_v > 0 else 99
                if bb_width < 10: score += 0.5

                if score < 5: continue  # Min score swing

                # ── Entry ────────────────────────────────────────────
                sl = ns if ns and (p - ns) / p < 0.05 else round(p - 1.5 * atr_v, 0)
                sl = round(sl, 0)
                nr = min([r for r in resist_all if r > p], default=None)
                tp1 = round(p + 2.0 * atr_v, 0)
                tp = nr if nr and nr > tp1 else tp1
                position = {"entry":p,"sl":sl,"tp":round(tp,0),"date":dt,"score":round(score,1)}
                hold_days = 0

            # Close open position
            if position is not None:
                p = _safe_float(close.iloc[-1])
                dt = str(df.index[-1])[:10]
                gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome":"win" if gain>0 else "loss","gain":gain,
                               "entry":position["entry"],"exit":p,
                               "date_in":position["date"],"date_out":dt+" (open)",
                               "hold":hold_days,"exit_reason":"still open"})
                equity.append(equity[-1] * (1 + gain/100))
                dates.append(dt)

            if not results: return None, None

            # ── Chart ────────────────────────────────────────────────
            fig, axes = plt.subplots(3, 1, figsize=(14, 8), gridspec_kw={"height_ratios":[3,1,1]},
                                     sharex=False)
            fig.suptitle(f"Backtest Swing {code.upper()} ({period})", fontsize=14, fontweight="bold")
            ax1, ax2, ax3 = axes

            eq_x = list(range(len(equity)))
            ax1.fill_between(eq_x, 100, equity, where=[e>=100 for e in equity], alpha=0.15, color="#00c853")
            ax1.fill_between(eq_x, 100, equity, where=[e<100 for e in equity], alpha=0.15, color="#f44336")
            ax1.plot(eq_x, equity, color="#1976d2", linewidth=1.5, label="Equity")
            ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
            ax1.set_ylabel("Equity (%)", fontsize=10)
            ax1.set_title(f"Modal Awal 100% -> {equity[-1]:.1f}%", fontsize=11)
            ax1.legend(loc="upper left", fontsize=8)
            ax1.grid(True, alpha=0.3)
            for j, r in enumerate(results):
                c = "#00c853" if r["outcome"] == "win" else "#f44336"
                ax1.plot(j+1, equity[j+1], marker="^", color=c, markersize=6, alpha=0.7)

            gains = [r["gain"] for r in results]
            ax2.bar(range(len(gains)), gains, color=["#00c853" if g>0 else "#f44336" for g in gains], width=0.8)
            ax2.axhline(0, color="gray", linewidth=0.8)
            ax2.set_ylabel("Gain %", fontsize=9)
            ax2.set_title("Per-Trade Return", fontsize=10)
            ax2.grid(True, alpha=0.3)

            pk = equity[0]; dds = []
            for ev in equity:
                if ev > pk: pk = ev
                dds.append((ev - pk) / pk * 100)
            ax3.fill_between(range(len(dds)), 0, dds, color="#f44336", alpha=0.3)
            ax3.plot(range(len(dds)), dds, color="#f44336", linewidth=1)
            ax3.set_ylabel("Drawdown %", fontsize=9)
            ax3.set_xlabel("Trade #", fontsize=9)
            ax3.grid(True, alpha=0.3)

            plt.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
            plt.close(fig)
            buf.seek(0)
            return results, buf

        results, chart_buf = await asyncio.to_thread(_run)
    await m.delete()
    if not results:
        await ctx.send(f"Tidak cukup sinyal swing untuk **{code.upper()}** dalam {period}"); return

    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr     = round(len(wins)/len(results)*100, 1)
    avg_g  = round(sum(r["gain"] for r in wins)/len(wins), 2) if wins else 0
    avg_l  = round(sum(r["gain"] for r in losses)/len(losses), 2) if losses else 0
    exp    = round((wr/100*avg_g) + ((1-wr/100)*avg_l), 2)
    pf     = round(abs(avg_g*len(wins)) / abs(avg_l*len(losses)), 2) if losses and avg_l!=0 else 999
    avg_hold = round(sum(r["hold"] for r in results)/len(results), 1)

    eq_final = 100.0
    for r in results: eq_final *= (1 + r["gain"]/100)
    total_return = round(eq_final - 100, 2)

    pk = 100.0; max_dd = 0; cur = 100.0
    for r in results:
        cur *= (1 + r["gain"]/100)
        if cur > pk: pk = cur
        dd = (cur - pk) / pk * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)

    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out: cur_streak += 1
        else: cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)

    exit_reasons = {}
    for r in results:
        reason = r.get("exit_reason", "unknown")
        exit_reasons[reason] = exit_reasons.get(reason, 0) + 1

    color = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    mh = {"3mo":15,"6mo":22,"1y":30,"2y":44,"3y":44}.get(period, 30)

    e = discord.Embed(
        title=f"Backtest Swing — {code.upper()} ({period})",
        description=(f"Swing Scoring (RSI+MACD+EMA+Volume+ST+ADX+OBV+CMF+BB) | "
                     f"{len(results)} sinyal | Max hold {mh} hari"),
        color=color, timestamp=datetime.now())

    e.add_field(name="Statistik", value=(
        f"Total sinyal: **{len(results)}**\n"
        f"Win: **{len(wins)}** | Loss: **{len(losses)}**\n"
        f"Win Rate: **{wr}%**\n"
        f"Profit Factor: **{pf}x**\n"
        f"Avg Hold: **{avg_hold}d**"), inline=True)

    e.add_field(name="Return & Risk", value=(
        f"Total Return: **{total_return:+.2f}%**\n"
        f"Avg Gain: **+{avg_g}%** | Avg Loss: **{avg_l}%**\n"
        f"Expected Value: **{exp:+.2f}%/trade**\n"
        f"Max Drawdown: **{max_dd}%**\n"
        f"R:R: **1:{round(abs(avg_g/avg_l),2) if avg_l else 'N/A'}**"), inline=True)

    e.add_field(name="Streak", value=(
        f"Win Streak: **{max_win_streak}**\n"
        f"Loss Streak: **{max_loss_streak}**"), inline=True)

    reason_text = " | ".join([f"{k}: {v}" for k, v in exit_reasons.items()])
    e.add_field(name="Exit Breakdown", value=f"**{reason_text}**", inline=False)

    sample = results[-5:]
    e.add_field(name="5 Trade Terakhir",
        value="\n".join([
            f"`{r['date_in']}` Rp {r['entry']:,.0f} -> Rp {r['exit']:,.0f} "
            f"({r['hold']}d) {'v +' if r['outcome']=='win' else 'x '}{r['gain']}% [{r.get('exit_reason','')}]"
            for r in sample]), inline=False)

    if wr >= 60 and exp > 0.5 and pf >= 1.5: rating = "A+ (Sangat Bagus)"
    elif wr >= 55 and exp > 0 and pf >= 1.2: rating = "A (Bagus)"
    elif wr >= 50 and exp > 0: rating = "B (Cukup)"
    elif wr >= 45: rating = "C (Kurang)"
    else: rating = "D (Buruk)"
    e.add_field(name="Rating", value=f"**{rating}**", inline=False)

    e.add_field(name="Disclaimer",
        value="Backtest swing menggunakan scoring yang sama dengan !swing. "
              "SL berbasis support/ATR, TP berbasis resistance/ATR. Past performance ≠ future results.",
        inline=False)
    e.set_footer(text=f"Orion v2.0.6 | {now_str}")

    await ctx.message.add_reaction("\u2705")
    if chart_buf:
        await ctx.send(embed=e, file=discord.File(chart_buf, f"btswing_{code.upper()}.png"))
    else:
        await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# WALK-FORWARD BACKTEST
# ═══════════════════════════════════════════════════════════════════════════════

@bot.command(name="wfbt")
async def wfbt_cmd(ctx, code: str = "BBCA", period: str = "2y"):
    """
    !wfbt [KODE] [period]
    Walk-Forward Backtest — data dibagi ke beberapa window (train + test).
    Optimasi threshold pada In-Sample, lalu diuji di Out-of-Sample.
    Period: 1y, 2y (default), 3y
    """
    if period not in ["1y", "2y", "3y"]:
        await ctx.send("⚠️ Period valid: `1y` `2y` `3y`"); return
    m = await ctx.send(f"⏳ Walk-Forward Backtest **{code.upper()}** ({period})...\n"
                       "Optimasi + validasi beberapa window, harap tunggu...")
    async with ctx.typing():
        def _run_wfbt():
            df = get_df(code, period, "1d")
            if df is None or len(df) < 60:
                return None

            close  = df["Close"].squeeze()
            high   = df["High"].squeeze()
            low    = df["Low"].squeeze()
            vol    = df["Volume"].squeeze()

            # ── Pre-compute semua indikator ──────────────────────────
            rsi_s           = calc_rsi(close)
            macd_l, macd_sg, macd_h = calc_macd(close)
            bb_u, bb_l, bb_m = calc_bb(close)
            ema20_s         = close.ewm(span=20,  adjust=False).mean()
            ema50_s         = close.ewm(span=50,  adjust=False).mean()
            ema100_s        = close.ewm(span=100, adjust=False).mean()
            ema200_s        = close.ewm(span=200, adjust=False).mean()
            atr_s           = calc_atr(df)
            adx_s, _, pdi_s, ndi_s = calc_adx(df)
            st_s, st_sup, st_res = calc_supertrend(df)
            psar_s, _       = calc_psar(df)
            stoch_k, stoch_d = calc_stoch(df)
            obv_s           = calc_obv(df)
            obv_ema_s       = obv_s.ewm(span=20, adjust=False).mean()
            mfi_s           = calc_mfi(df)
            cmf_s           = calc_cmf(df)
            srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
            vol_avg_s       = vol.rolling(20).mean()

            # ── Pre-compute series untuk _swing_ctx (sama dengan !backtest) ──
            rsi_s              = calc_rsi(close)
            macd_l, macd_sg, macd_h = calc_macd(close)
            ema20_s            = close.ewm(span=20,  adjust=False).mean()
            ema50_s            = close.ewm(span=50,  adjust=False).mean()
            ema100_s           = close.ewm(span=100, adjust=False).mean()
            ema200_s           = close.ewm(span=200, adjust=False).mean()
            atr_s              = calc_atr(df)
            adx_s, _, pdi_s, ndi_s = calc_adx(df)
            st_s, st_sup_s, st_res_s = calc_supertrend(df)
            psar_s, _          = calc_psar(df)
            bb_u, bb_l, bb_m   = calc_bb(close)
            _bb_w_pct_s        = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
            bb_w_avg_s         = _bb_w_pct_s.rolling(50, min_periods=10).mean()
            mfi_s              = calc_mfi(df)
            cmf_s              = calc_cmf(df)
            vol_avg_s          = vol.rolling(20).mean()

            def _setup_at(i, min_quality):
                """Deteksi swing setup pada bar ke-i menggunakan detect_swing_setup()."""
                if i < 60:
                    return None
                px     = _safe_float(close.iloc[i])
                atr_v  = _safe_float(atr_s.iloc[i])
                if px <= 0 or atr_v <= 0:
                    return None

                bbu_v  = _safe_float(bb_u.iloc[i])
                bbl_v  = _safe_float(bb_l.iloc[i])
                bbm_v  = _safe_float(bb_m.iloc[i])
                bb_w   = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
                bb_w_a = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w
                vol_now = _safe_float(vol.iloc[i])
                vol_a   = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                vol_ratio = round(vol_now / vol_a, 2) if vol_a > 0 else 1.0
                st_line_v = (_safe_float(st_res_s.iloc[i])
                             if int(st_s.iloc[i]) == 1
                             else _safe_float(st_sup_s.iloc[i]))

                _swing_ctx = {
                    "df": df.iloc[:i + 1],
                    "price": px,
                    "rsi": _safe_float(rsi_s.iloc[i]),
                    "macd_hist": _safe_float(macd_h.iloc[i]),
                    "ema20": _safe_float(ema20_s.iloc[i]),
                    "ema50": _safe_float(ema50_s.iloc[i]),
                    "ema100": _safe_float(ema100_s.iloc[i]),
                    "ema200": _safe_float(ema200_s.iloc[i]),
                    "atr": atr_v,
                    "adx": _safe_float(adx_s.iloc[i]),
                    "st_bull": int(st_s.iloc[i]) == 1,
                    "st_line": st_line_v,
                    "bb_upper": bbu_v, "bb_lower": bbl_v,
                    "bb_width": bb_w, "bb_width_avg": bb_w_a,
                    "mfi": _safe_float(mfi_s.iloc[i]),
                    "cmf": _safe_float(cmf_s.iloc[i]),
                    "vol_ratio": vol_ratio,
                    "support": [], "resist": [],
                    "divergence": "", "strong_bull_candle": False,
                    "regime": "", "mtf_data": {},
                    "trend_profile": {}, "trendiness": {},
                    "_st_series": st_s.iloc[:i + 1],
                }
                try:
                    # Override SWING_MIN_QUALITY sementara untuk optimasi
                    import builtins
                    _orig = globals().get("SWING_MIN_QUALITY", 60)
                    # Inject min_quality ke ctx agar dispatcher bisa pakai
                    _swing_ctx["_wf_min_quality"] = min_quality
                    setup = detect_swing_setup(_swing_ctx)
                except Exception:
                    setup = None
                return setup

            def _backtest_window(start_i, end_i, min_quality, max_hold):
                """Jalankan backtest pada window menggunakan detect_swing_setup()."""
                results = []
                equity  = [100.0]
                pos     = None
                hd      = 0
                for i in range(start_i, end_i):
                    px  = _safe_float(close.iloc[i])
                    dt  = str(df.index[i])[:10]
                    h_v = _safe_float(high.iloc[i])
                    l_v = _safe_float(low.iloc[i])
                    if px <= 0:
                        continue

                    if pos is not None:
                        hd += 1
                        ph = pos["phase"]
                        outcome = None; exit_price = None; exit_reason = None

                        if l_v <= pos["sl"]:
                            if ph == 1:
                                exit_price = pos["sl"]; exit_reason = "hit SL"; outcome = "loss"
                            elif ph == 2:
                                exit_price = pos["entry"]; exit_reason = "breakeven"; outcome = "win"
                            else:
                                exit_price = pos["tp1"]; exit_reason = "lock TP1"; outcome = "win"
                        elif ph == 1 and h_v >= pos["tp1"]:
                            pos["phase"] = 2; pos["sl"] = pos["entry"]
                        elif ph == 2 and h_v >= pos["tp2"]:
                            pos["phase"] = 3; pos["sl"] = pos["tp1"]
                        elif hd >= max_hold:
                            exit_price = px; exit_reason = "max hold"
                            outcome = "win" if px >= pos["entry"] else "loss"

                        if outcome is not None:
                            gain = round((exit_price - pos["entry"]) / pos["entry"] * 100, 2)
                            results.append({
                                "outcome": outcome, "gain": gain,
                                "entry": pos["entry"], "exit": exit_price,
                                "date_in": pos["date"], "date_out": dt,
                                "hold": hd, "exit_reason": exit_reason,
                                "setup": pos.get("setup", ""),
                            })
                            equity.append(equity[-1] * (1 + gain / 100))
                            pos = None; hd = 0
                        continue

                    setup = _setup_at(i, min_quality)
                    if setup is None:
                        continue
                    # Filter quality
                    if setup.get("quality", 0) < min_quality:
                        continue

                    atr_v   = _safe_float(atr_s.iloc[i])
                    sltp    = _swing_sltp(
                        setup["setup_type"], "bullish",
                        setup.get("entry_zone_lo", px), atr_v,
                        [], [],
                        swing_lo=setup.get("swing_lo"),
                        swing_hi=setup.get("swing_hi"),
                        pattern_target=setup.get("pattern_target"),
                    )
                    entry   = setup.get("entry_zone_lo", px)
                    sl      = sltp["sl"]; tp1 = sltp["tp1"]; tp2 = sltp["tp2"]
                    if sl >= entry or tp1 <= entry:
                        continue
                    pos = {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                           "date": dt, "setup": setup["setup_type"], "phase": 1}
                    hd = 0

                # Close open position
                if pos is not None:
                    px  = _safe_float(close.iloc[min(end_i - 1, len(df) - 1)])
                    dt  = str(df.index[min(end_i - 1, len(df) - 1)])[:10]
                    gain = round((px - pos["entry"]) / pos["entry"] * 100, 2)
                    results.append({
                        "outcome": "win" if px >= pos["entry"] else "loss",
                        "gain": gain, "entry": pos["entry"], "exit": px,
                        "date_in": pos["date"], "date_out": dt + " (open)",
                        "hold": hd, "exit_reason": "still open",
                        "setup": pos.get("setup", ""),
                    })
                    equity.append(equity[-1] * (1 + gain / 100))

                return results, equity

            def _optimize_threshold(start_i, end_i, max_hold):
                """Cari min_quality optimal pada in-sample window."""
                best_q   = 60
                best_exp = -999
                for q in [45, 50, 55, 60, 65, 70]:
                    res, _ = _backtest_window(start_i, end_i, q, max_hold)
                    if not res:
                        continue
                    wins   = [r for r in res if r["outcome"] == "win"]
                    losses = [r for r in res if r["outcome"] == "loss"]
                    wr     = len(wins) / len(res)
                    ag     = sum(r["gain"] for r in wins) / len(wins) if wins else 0
                    al     = sum(r["gain"] for r in losses) / len(losses) if losses else 0
                    exp    = wr * ag + (1 - wr) * al
                    if exp > best_exp:
                        best_exp = exp
                        best_q   = q
                return best_q, best_exp

            # ── Rolling Walk-Forward Windows ─────────────────────────
            #
            #  Tipe ROLLING: train size fixed, geser maju sebesar test_bars.
            #  OOS window TIDAK overlap → hasil out-of-sample bersih.
            #
            #  W1: [===TRAIN===][==TEST==]
            #  W2:       [===TRAIN===][==TEST==]
            #  W3:             [===TRAIN===][==TEST==]
            #               ↑ step = test_bars
            #
            n = len(df)

            # Train window besar untuk optimasi, test lebih kecil → banyak window
            if period == "1y":
                train_bars = 90;  test_bars = 30
            elif period == "2y":
                train_bars = 120; test_bars = 44
            else:  # 3y
                train_bars = 150; test_bars = 60
            max_hold = 22
            step = test_bars  # geser sebesar test → OOS tidak overlap

            warmup = min(50, n - (train_bars + test_bars))
            if warmup < 0 or n < warmup + train_bars + test_bars:
                return None

            windows = []
            all_oos_results = []     # semua out-of-sample results
            all_oos_equity  = [100.0]
            window_stats    = []

            i = warmup
            while i + train_bars + test_bars <= n:
                train_start = i
                train_end   = i + train_bars
                test_start  = train_end
                test_end    = min(train_end + test_bars, n)

                # Phase 1: Optimize min_quality pada In-Sample (train)
                opt_q, is_exp = _optimize_threshold(train_start, train_end, max_hold)

                # Phase 2: Test pada Out-of-Sample dgn min_quality optimal
                oos_res, oos_eq = _backtest_window(test_start, test_end, opt_q, max_hold)

                # Stats per window
                w_stat = {
                    "window": len(windows) + 1,
                    "train_period": f"{str(df.index[train_start])[:10]} → {str(df.index[train_end-1])[:10]}",
                    "test_period":  f"{str(df.index[test_start])[:10]} → {str(df.index[min(test_end-1, n-1)])[:10]}",
                    "opt_threshold": opt_q,
                    "is_exp": round(is_exp, 2),
                    "trades": len(oos_res),
                    "wins": len([r for r in oos_res if r["outcome"] == "win"]),
                    "losses": len([r for r in oos_res if r["outcome"] == "loss"]),
                    "oos_return": round(oos_eq[-1] - 100, 2) if oos_eq else 0,
                }
                w_stat["wr"] = round(w_stat["wins"] / w_stat["trades"] * 100, 1) if w_stat["trades"] > 0 else 0
                window_stats.append(w_stat)
                windows.append((train_start, train_end, test_start, test_end))

                # Stitching equity dari window sebelumnya
                for r in oos_res:
                    all_oos_equity.append(all_oos_equity[-1] * (1 + r["gain"] / 100))
                all_oos_results.extend(oos_res)

                i += step  # geser train maju sebesar test_bars

            if not all_oos_results or len(windows) < 2:
                return None

            # ── Aggregate OOS stats ──────────────────────────────────
            wins   = [r for r in all_oos_results if r["outcome"] == "win"]
            losses = [r for r in all_oos_results if r["outcome"] == "loss"]
            total_trades = len(all_oos_results)
            wr     = round(len(wins) / total_trades * 100, 1)
            avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
            avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
            exp    = round((wr/100 * avg_g) + ((1 - wr/100) * avg_l), 2)
            pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
            avg_hold = round(sum(r["hold"] for r in all_oos_results) / total_trades, 1)
            total_return = round(all_oos_equity[-1] - 100, 2)

            pk = 100.0; max_dd = 0; cur = 100.0
            for r in all_oos_results:
                cur *= (1 + r["gain"] / 100)
                if cur > pk: pk = cur
                dd = (cur - pk) / pk * 100
                if dd < max_dd: max_dd = dd
            max_dd = round(max_dd, 2)

            # Streak
            mws = mls = cs = 0; lo = None
            for r in all_oos_results:
                if r["outcome"] == lo: cs += 1
                else: cs = 1; lo = r["outcome"]
                if lo == "win": mws = max(mws, cs)
                else: mls = max(mls, cs)

            # Rating
            if wr >= 60 and exp > 0.5 and pf >= 1.5: rating = "A+ (Sangat Bagus)"
            elif wr >= 55 and exp > 0 and pf >= 1.2: rating = "A (Bagus)"
            elif wr >= 50 and exp > 0: rating = "B (Cukup)"
            elif wr >= 45: rating = "C (Kurang)"
            else: rating = "D (Buruk)"

            # ── Generate Chart ───────────────────────────────────────
            fig, axes = plt.subplots(4, 1, figsize=(14, 10),
                                     gridspec_kw={"height_ratios": [3, 1, 1, 1.2]},
                                     sharex=False)
            fig.suptitle(f"Walk-Forward Backtest — {code.upper()} ({period}) — "
                         f"{len(windows)} Windows",
                         fontsize=13, fontweight="bold")

            # Panel 1: Stitched equity curve + window boundaries
            ax1 = axes[0]
            eq_x = list(range(len(all_oos_equity)))
            ax1.fill_between(eq_x, 100, all_oos_equity,
                             where=[e >= 100 for e in all_oos_equity], alpha=0.15, color="#00c853")
            ax1.fill_between(eq_x, 100, all_oos_equity,
                             where=[e < 100 for e in all_oos_equity], alpha=0.15, color="#f44336")
            ax1.plot(eq_x, all_oos_equity, color="#1976d2", linewidth=1.5, label="OOS Equity")
            ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)

            # Window boundaries vertical lines
            trade_idx = 0
            colors_w = ["#4fc3f7", "#ff9800", "#ce93d8", "#00bcd4", "#ffeb3b",
                        "#f44336", "#7c4dff", "#00c853"]
            for wi, ws in enumerate(window_stats):
                trade_idx += ws["trades"]
                if trade_idx < len(all_oos_equity):
                    ax1.axvline(trade_idx, color=colors_w[wi % len(colors_w)],
                                linestyle=":", alpha=0.5, linewidth=0.8)
                    ax1.text(trade_idx, ax1.get_ylim()[1] if ax1.get_ylim()[1] > 100 else 102,
                             f"W{wi+1}", fontsize=7, ha="center", alpha=0.7)

            ax1.set_ylabel("Equity (%)", fontsize=10)
            ax1.set_title(f"Out-of-Sample Equity: 100% → {all_oos_equity[-1]:.1f}%", fontsize=11)
            ax1.legend(loc="upper left", fontsize=8)
            ax1.grid(True, alpha=0.3)

            # Panel 2: Per-trade gain/loss
            ax2 = axes[1]
            gains = [r["gain"] for r in all_oos_results]
            ax2.bar(range(len(gains)), gains,
                    color=["#00c853" if g > 0 else "#f44336" for g in gains], width=0.8)
            ax2.axhline(0, color="gray", linewidth=0.8)
            ax2.set_ylabel("Gain %", fontsize=9)
            ax2.set_title("Per-Trade OOS Return", fontsize=10)
            ax2.grid(True, alpha=0.3)

            # Panel 3: Drawdown
            ax3 = axes[2]
            pk_c = all_oos_equity[0]; dds = []
            for ev in all_oos_equity:
                if ev > pk_c: pk_c = ev
                dds.append((ev - pk_c) / pk_c * 100)
            ax3.fill_between(range(len(dds)), 0, dds, color="#f44336", alpha=0.3)
            ax3.plot(range(len(dds)), dds, color="#f44336", linewidth=1)
            ax3.set_ylabel("Drawdown %", fontsize=9)
            ax3.grid(True, alpha=0.3)

            # Panel 4: Per-window OOS return bar chart
            ax4 = axes[3]
            w_returns = [ws["oos_return"] for ws in window_stats]
            w_labels  = [f"W{ws['window']}\n{ws['wr']}%" for ws in window_stats]
            bar_c = ["#00c853" if r > 0 else "#f44336" for r in w_returns]
            bars = ax4.bar(range(len(w_returns)), w_returns, color=bar_c, width=0.6)
            ax4.set_xticks(range(len(w_labels)))
            ax4.set_xticklabels(w_labels, fontsize=7)
            ax4.set_ylabel("OOS Return %", fontsize=9)
            ax4.set_title("Return per Window (Out-of-Sample)", fontsize=10)
            ax4.axhline(0, color="gray", linewidth=0.8)
            ax4.grid(True, alpha=0.3, axis="y")
            for bar, val in zip(bars, w_returns):
                ax4.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                         f"{val:+.1f}%", ha="center",
                         va="bottom" if val >= 0 else "top", fontsize=7, fontweight="bold")

            plt.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
            plt.close(fig)
            buf.seek(0)

            return {
                "code": code.upper(), "period": period,
                "windows": len(windows), "window_stats": window_stats,
                "total_trades": total_trades, "wins": len(wins), "losses": len(losses),
                "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
                "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
                "max_win_streak": mws, "max_loss_streak": mls,
                "rating": rating, "chart_buf": buf,
                "train_bars": train_bars, "test_bars": test_bars,
            }

        result = await asyncio.to_thread(_run_wfbt)
    await m.delete()

    if not result:
        _cfg = {"1y": (90,30), "2y": (120,44), "3y": (150,60)}.get(period, (120,44))
        await ctx.send(f"⚠️ Data tidak cukup untuk walk-forward backtest **{code.upper()}** ({period}).\n"
                       f"Butuh minimal {_cfg[0]+_cfg[1]+50} bar (train {_cfg[0]} + test {_cfg[1]} + warmup 50). "
                       f"Coba period lebih panjang.")
        return

    R = result
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    color = 0x00c853 if R["wr"] >= 55 else 0xffc107 if R["wr"] >= 45 else 0xf44336

    e = discord.Embed(
        title=f"🔄 Walk-Forward Backtest — {R['code']} ({R['period']})",
        description=(
            f"**Rolling Walk-Forward** — **{R['windows']} windows** | Setup Engine (sama dengan `!signal`)\n"
            f"Train: {R['train_bars']} bar | Test: {R['test_bars']} bar | Step: {R['test_bars']} bar (no OOS overlap)\n"
            f"Optimasi: `min_quality` (45/50/55/60/65/70) → diterapkan di OOS\n"
            f"Total **{R['total_trades']}** trade (hanya data Out-of-Sample)"),
        color=color, timestamp=datetime.now())

    e.add_field(name="📈 Statistik OOS", value=(
        f"Win: **{R['wins']}** | Loss: **{R['losses']}**\n"
        f"Win Rate: **{R['wr']}%**\n"
        f"Profit Factor: **{R['pf']}x**\n"
        f"Avg Hold: **{R['avg_hold']}d**"), inline=True)

    e.add_field(name="💰 Return & Risk", value=(
        f"Total Return: **{R['total_return']:+.2f}%**\n"
        f"Avg Gain: **+{R['avg_g']}%** | Avg Loss: **{R['avg_l']}%**\n"
        f"Expected: **{R['exp']:+.2f}%/trade**\n"
        f"Max Drawdown: **{R['max_dd']}%**\n"
        f"R:R: **1:{round(abs(R['avg_g']/R['avg_l']),2) if R['avg_l'] else 'N/A'}**"), inline=True)

    e.add_field(name="🔥 Streak", value=(
        f"Win Streak: **{R['max_win_streak']}**\n"
        f"Loss Streak: **{R['max_loss_streak']}**"), inline=True)

    # Per-window detail table
    w_lines = []
    for ws in R["window_stats"]:
        icon = "🟢" if ws["oos_return"] > 0 else "🔴"
        w_lines.append(
            f"{icon} **W{ws['window']}** | MinQ: {ws['opt_threshold']} | "
            f"WR: {ws['wr']}% | Return: **{ws['oos_return']:+.1f}%** | "
            f"{ws['trades']} trades")
    # Limit to 8 windows in embed
    if len(w_lines) > 8:
        shown = w_lines[:6] + [f"_...+{len(w_lines)-6} windows lainnya_"]
    else:
        shown = w_lines
    e.add_field(name="📋 Detail per Window (OOS)", value="\n".join(shown), inline=False)

    # Robustness check
    positive_windows = sum(1 for ws in R["window_stats"] if ws["oos_return"] > 0)
    total_windows = len(R["window_stats"])
    robustness = round(positive_windows / total_windows * 100, 0) if total_windows > 0 else 0
    rob_icon = "🟢" if robustness >= 70 else "🟡" if robustness >= 50 else "🔴"
    e.add_field(name="🛡 Robustness Check", value=(
        f"Window profit: **{positive_windows}/{total_windows}** ({robustness:.0f}%) {rob_icon}\n"
        f"Rating: **{R['rating']}**"), inline=False)

    e.add_field(name="💡 Interpretasi", value=(
        "Walk-forward menguji strategi pada data **yang belum pernah dilihat** "
        "(out-of-sample). Jika robustness > 70% dan return OOS positif, "
        "strategi cukup reliable.\n"
        "⚠️ Past performance ≠ future results."), inline=False)

    e.set_footer(text=f"Orion v2.0.6 • Walk-Forward • {now_str}")

    await ctx.message.add_reaction("✅")
    if R.get("chart_buf"):
        await ctx.send(embed=e, file=discord.File(R["chart_buf"], f"wfbt_{R['code']}.png"))
    else:
        await ctx.send(embed=e)


@bot.command(name="swing")
async def swing_cmd(ctx, arg: str = None):
    """
    !swing             → scan watchlist 60 saham
    !swing idx30       → scan IDX30
    !swing lq45        → scan LQ45
    !swing [sektor]    → scan per sektor (banking, energi, dll)
    !swing [KODE]      → analisis swing 1 saham detail
    """
    # ── Single stock ─────────────────────────────────────────────────────
    if arg and arg.upper() in WATCHLIST_FLAT + [c for c in IDX30 + LQ45 if c not in WATCHLIST_FLAT]:
        code = arg.upper()
        m = await ctx.send(f"⏳ Analisis swing **{code}**...")
        async with ctx.typing():
            r = await asyncio.to_thread(analyze_swing, code)
        await m.delete()
        if r is None:
            await ctx.send(f"⬜ **{code}** — tidak memenuhi kriteria swing saat ini.\n"
                           f"💡 Kriteria: RSI 35–65, MACD bullish, >EMA20, Supertrend bullish, volume OK")
        else:
            await ctx.message.add_reaction("✅")
            await ctx.send(embed=swing_embed(r), view=SignalView(code))
        return

    # ── Scan mode ────────────────────────────────────────────────────────
    if arg and arg.lower() == "idx30":
        target, label = IDX30, "IDX30"
    elif arg and arg.lower() == "lq45":
        target, label = LQ45, "LQ45"
    elif arg and arg.lower() in SEKTOR_MAP:
        target, label = SEKTOR_MAP[arg.lower()], arg.upper()
    elif arg:
        # Coba sebagai kode saham yang tidak ada di watchlist
        m = await ctx.send(f"⏳ Analisis swing **{arg.upper()}**...")
        async with ctx.typing():
            r = await asyncio.to_thread(analyze_swing, arg.upper())
        await m.delete()
        if r is None:
            await ctx.send(f"⬜ **{arg.upper()}** — tidak memenuhi kriteria swing atau data tidak tersedia.\n"
                           f"💡 Gunakan: `!swing idx30` `!swing lq45` `!swing [sektor]` `!swing [KODE]`")
        else:
            await ctx.message.add_reaction("✅")
            await ctx.send(embed=swing_embed(r), view=SignalView(arg.upper()))
        return
    else:
        target, label = WATCHLIST_FLAT, f"Watchlist ({len(WATCHLIST_FLAT)} saham)"

    m = await ctx.send(f"⏳ Swing screening **{label}**... (~{len(target)*2}s)")
    results = []
    async with ctx.typing():
        for code in target:
            r = await asyncio.to_thread(analyze_swing, code)
            if r:
                results.append(r)
    await m.delete()
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=swing_scan_embed(results, label))

@bot.command(name="breakout")
async def breakout_cmd(ctx, sektor: str = None):
    """
    !breakout           → scan seluruh watchlist
    !breakout [sektor]  → scan sektor tertentu
    !breakout [KODE]    → cek satu saham
    """
    # Cek apakah argumen adalah kode saham tunggal
    if sektor and sektor.upper() in WATCHLIST_FLAT:
        m = await ctx.send(f"⏳ Menganalisa breakout **{sektor.upper()}**...")
        async with ctx.typing():
            b = await asyncio.to_thread(detect_breakout, sektor.upper())
        await m.delete()
        if b is None:
            await ctx.send(f"⬜ **{sektor.upper()}** — tidak ada sinyal breakout saat ini")
        else:
            await ctx.message.add_reaction("✅")
            await ctx.send(embed=breakout_embed(b))
        return

    target = SEKTOR_MAP.get(sektor.lower(), WATCHLIST_FLAT) if sektor else WATCHLIST_FLAT
    label  = sektor.upper() if sektor and sektor.lower() in SEKTOR_MAP else f"Semua ({len(target)} saham)"
    m = await ctx.send(f"⏳ Scanning breakout **{label}**...")

    confirmed, near = [], []
    for code in target:
        b = await asyncio.to_thread(detect_breakout, code)
        if b is None: continue
        if b["status"] in ("breakout", "breakdown"):
            confirmed.append(b)
        else:
            near.append(b)

    await m.delete()
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    if not confirmed and not near:
        await ctx.send(f"⬜ Tidak ada sinyal breakout/near-breakout di **{label}** saat ini.")
        return

    # Kirim ringkasan
    e = discord.Embed(
        title=f"🔍 Breakout Scan — {label}",
        description=f"{now_str} | {len(confirmed)} breakout | {len(near)} mendekati level",
        color=0x4f98a3, timestamp=datetime.now())

    if confirmed:
        lines = []
        for b in confirmed:
            vol_icon = "✅" if b["vol_ok"] else "⚠️"
            lines.append(
                f"{b['type'].split()[0]} `{b['code']}` Rp {b['price']:,.0f} | "
                f"Level: {b['level']:,.0f} | Vol {vol_icon} {b['vol_ratio']}x")
        e.add_field(name=f"🔥 Breakout Terkonfirmasi ({len(confirmed)})",
            value="\n".join(lines), inline=False)

    if near:
        lines = []
        for b in near[:8]:
            pct = b.get("pct_to_level", 0)
            lines.append(
                f"{b['type'].split()[0]} `{b['code']}` Rp {b['price']:,.0f} → "
                f"Level {b['level']:,.0f} ({pct:.1f}% lagi)")
        e.add_field(name=f"👀 Mendekati Level ({len(near)})",
            value="\n".join(lines), inline=False)

    e.add_field(name="",
        value="Gunakan `!breakout [KODE]` untuk detail lengkap per saham", inline=False)
    e.set_footer(text="Orion v2.0.6 • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)

    # Kirim embed detail untuk setiap breakout terkonfirmasi
    for b in confirmed[:5]:
        await ctx.send(embed=breakout_embed(b))

@bot.command(name="fullchart")
async def fullchart_cmd(ctx, code: str = "BBCA", period: str = "6mo"):
    """
    !fullchart [KODE]          → Chart teknikal + pattern dalam 1 gambar
    !fullchart [KODE] [period] → Period: 3mo, 6mo (default), 1y, ytd, 3y, 5y
    """
    valid_periods = ["3mo", "6mo", "1y", "ytd", "3y", "5y"]
    if period not in valid_periods:
        await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid_periods)}`"); return

    await ctx.message.add_reaction("⏳")
    async with ctx.typing():
        try:
            buf, patterns, levels = await asyncio.to_thread(generate_full_chart, code.upper(), period)
        except Exception as _fe:
            import traceback; traceback.print_exc()
            buf = None
    await ctx.message.remove_reaction("⏳", bot.user)

    if buf is None:
        await ctx.send(
            f"❌ Data **{code.upper()}** tidak tersedia atau tidak cukup.\n"
            f"Kemungkinan: data yfinance kosong, saham baru IPO (<60 hari), "
            f"atau error internal (cek log bot).")
        await ctx.message.add_reaction("❌"); return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    period_label = {"3mo": "3 Bulan", "6mo": "6 Bulan", "1y": "1 Tahun"}.get(period, period)

    color = 0x4f98a3
    if patterns:
        bullish = [p for p in patterns if p["type"] == "bullish"]
        bearish = [p for p in patterns if p["type"] == "bearish"]
        if len(bullish) > len(bearish):
            color = 0x00e676
        elif len(bearish) > len(bullish):
            color = 0xff1744

    e = discord.Embed(
        title=f"📊 Full Chart — {code.upper()} ({period_label})",
        color=color, timestamp=datetime.now())

    # Trading levels
    st_icon = "🟢" if levels["st_bull"] else "🔴"
    bias = levels["bias"]
    bias_icon = "🟢 BUY" if bias == "BUY" else "🔴 SELL" if bias == "SELL" else "🟡 WAIT"
    e.add_field(name=f"🎯 {bias_icon}", value=(
        f"• Harga: **Rp {levels['price']:,.0f}**\n"
        f"• Entry: **Rp {levels['entry']:,.0f}** ({levels['entry_note']})\n"
        f"• TP1: **Rp {levels['tp1']:,.0f}**\n"
        f"• TP2: **Rp {levels['tp2']:,.0f}**\n"
        f"• SL: **Rp {levels['sl']:,.0f}**\n"
        f"• R:R = **1:{levels['rr']}**"
    ), inline=True)

    adx_v = levels["adx"]
    adx_icon = "💪" if adx_v > 25 else "😴"
    adx_trend = "Trending Kuat" if adx_v > 40 else "Trending" if adx_v > 25 else "Sideways"
    e.add_field(name="📊 Kondisi", value=(
        f"• RSI: **{levels['rsi']}**\n"
        f"• ATR: **{levels['atr']:,.0f}**\n"
        f"• Supertrend: {st_icon} **{'Bullish' if levels['st_bull'] else 'Bearish'}**\n"
        f"• ADX: {adx_icon} **{adx_v}** ({adx_trend})"
    ), inline=True)

    # Pattern info
    if patterns:
        pat_lines = []
        for p in patterns:
            status = ""
            if "confirmed" in p:
                status = " ✓" if p["confirmed"] else " (forming)"
            pat_lines.append(f"• **{p['pattern']}**{status}"
                           + (f" → Target Rp {p['target']:,.0f}" if p.get("target") else ""))
        e.add_field(name=f"📐 Pattern ({len(patterns)})", value="\n".join(pat_lines), inline=False)
    else:
        e.add_field(name="📐 Pattern", value="Tidak ada chart pattern terdeteksi", inline=False)

    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

    file = discord.File(buf, filename=f"{code.upper()}_fullchart.png")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e, file=file)

@bot.command(name="pattern")
async def pattern_cmd(ctx, code: str = "BBCA", period: str = "6mo"):
    """
    !pattern [KODE]          → Deteksi chart pattern lengkap
    !pattern [KODE] [period] → Pilih period: 3mo, 6mo (default), 1y
    """
    valid_periods = ["3mo", "6mo", "1y"]
    if period not in valid_periods:
        await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid_periods)}`"); return

    await ctx.message.add_reaction("⏳")
    async with ctx.typing():
        buf, patterns = await asyncio.to_thread(generate_pattern_chart, code.upper(), period)
    await ctx.message.remove_reaction("⏳", bot.user)

    if buf is None:
        await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia atau tidak cukup")
        await ctx.message.add_reaction("❌"); return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    period_label = {"3mo":"3 Bulan","6mo":"6 Bulan","1y":"1 Tahun"}.get(period, period)

    # Embed info pattern
    if patterns:
        desc_lines = []
        for p in patterns:
            pn = p["pattern"]
            if "Double" in pn:
                status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                desc_lines.append(
                    f"{p['emoji']} **{pn}** — {status}\n"
                    f"  Level: Rp {p['p1_val']:,.0f} & Rp {p['p2_val']:,.0f}\n"
                    f"  Neckline: Rp {p['neckline']:,.0f}"
                    + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Head" in pn:
                status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                desc_lines.append(
                    f"{p['emoji']} **{pn}** — {status}\n"
                    f"  Left: Rp {p['left_val']:,.0f} | Head: Rp {p['head_val']:,.0f} | Right: Rp {p['right_val']:,.0f}\n"
                    f"  Neckline: Rp {p['neckline']:,.0f}"
                    + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Cup" in pn:
                status = "**CONFIRMED** ✓" if p["confirmed"] else "Forming..."
                desc_lines.append(
                    f"{p['emoji']} **{pn}** — {status}\n"
                    f"  Rim: Rp {p['rim']:,.0f} | Bottom: Rp {p['bottom_val']:,.0f} (depth {p['depth_pct']}%)"
                    + (f"\n  Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Rectangle" in pn:
                status = "**BREAKOUT** ✓" if p["confirmed"] else f"Range {p['range_pct']}%"
                desc_lines.append(
                    f"{p['emoji']} **{pn}** — {status}\n"
                    f"  Resistance: Rp {p['resistance']:,.0f} | Support: Rp {p['support']:,.0f}"
                    + (f"\n  Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Flag" in pn or "Pennant" in pn:
                desc_lines.append(
                    f"{p['emoji']} **{pn}** ({p['type']})\n"
                    f"  Pole: {p['pole_pct']:+.1f}%"
                    + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )
            elif "Triangle" in pn or "Wedge" in pn or "Channel" in pn:
                desc_lines.append(
                    f"{p['emoji']} **{pn}** ({p['type']})"
                    + (f"\n  Breakout: Rp {p['breakout_level']:,.0f}" if p.get('breakout_level') else "")
                    + (f" | Target: Rp {p['target']:,.0f}" if p.get('target') else "")
                )

        bullish = [p for p in patterns if p["type"] == "bullish"]
        bearish = [p for p in patterns if p["type"] == "bearish"]
        color = 0x00e676 if len(bullish) > len(bearish) else \
                0xff1744 if len(bearish) > len(bullish) else 0xffc107

        e = discord.Embed(
            title=f"📐 Chart Pattern — {code.upper()} ({period_label})",
            description="\n\n".join(desc_lines),
            color=color, timestamp=datetime.now())

        # Ringkasan bias
        bias = f"🟢 {len(bullish)} Bullish" if bullish else ""
        if bearish:
            bias += f"{'  |  ' if bias else ''}🔴 {len(bearish)} Bearish"
        netral = [p for p in patterns if p["type"] == "netral"]
        if netral:
            bias += f"{'  |  ' if bias else ''}🟡 {len(netral)} Netral"
        e.add_field(name=f"📊 {len(patterns)} Pattern Terdeteksi", value=bias, inline=False)

        e.add_field(name="💡 Panduan", value=(
            "• **Double Top/H&S** → Reversal bearish, konfirmasi saat tembus neckline\n"
            "• **Double Bottom/Inv H&S/Cup** → Reversal bullish, konfirmasi tembus neckline/rim\n"
            "• **Triangle/Wedge** → Breakout bisa ke atas atau bawah\n"
            "• **Flag/Pennant** → Continuation, lanjut arah pole\n"
            "• **Channel** → Trading bounce antara garis atas-bawah\n"
            "• **Rectangle** → Tunggu breakout dari range"
        ), inline=False)
    else:
        e = discord.Embed(
            title=f"📐 Chart Pattern — {code.upper()} ({period_label})",
            description="Tidak ada chart pattern yang terdeteksi saat ini.",
            color=0x546e7a, timestamp=datetime.now())
        e.add_field(name="💡 Tips", value=(
            "• Coba period lebih panjang: `!pattern BBCA 1y`\n"
            "• Pattern tidak selalu ada — itu normal\n"
            "• Gunakan `!signal` dan `!sr` untuk analisis lain"
        ), inline=False)

    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")

    file = discord.File(buf, filename=f"{code.upper()}_pattern.png")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e, file=file)

# ═══════════════════════════════════════════════════════════════════════════════
# VOLUME SPIKE SCANNER
# ═══════════════════════════════════════════════════════════════════════════════
def scan_volume_spike(code, threshold=2.0):
    """Deteksi volume spike — volume hari ini vs rata-rata 20 hari."""
    df = get_df(code, "3mo", "1d")
    if df is None or len(df) < 25:
        return None
    close = df["Close"].squeeze()
    vol = df["Volume"].squeeze()
    price = _safe_float(close.iloc[-1])
    prev = _safe_float(close.iloc[-2])
    chg = round((price - prev) / prev * 100, 2)
    vol_now = _safe_float(vol.iloc[-1])
    vol_avg = _safe_float(vol.iloc[-20:].mean())
    vol_ratio = round(vol_now / vol_avg, 2) if vol_avg > 0 else 0
    if vol_ratio < threshold:
        return None

    # Cek apakah akumulasi atau distribusi
    obv = calc_obv(df)
    obv_up = _safe_float(obv.iloc[-1]) > _safe_float(obv.iloc[-5])
    cmf_v = round(_safe_float(calc_cmf(df).iloc[-1]), 4)

    if price > prev and cmf_v > 0:
        signal = "🟢 AKUMULASI"
        desc = "Volume tinggi + harga naik + uang masuk"
    elif price < prev and cmf_v < 0:
        signal = "🔴 DISTRIBUSI"
        desc = "Volume tinggi + harga turun + uang keluar"
    elif price > prev:
        signal = "🟡 VOLUME SPIKE (naik)"
        desc = "Harga naik tapi CMF belum konfirmasi"
    else:
        signal = "🟡 VOLUME SPIKE (turun)"
        desc = "Harga turun, perlu pantau lanjutan"

    return {
        "code": code.upper(), "price": price, "chg": chg,
        "vol_now": vol_now, "vol_avg": vol_avg, "vol_ratio": vol_ratio,
        "signal": signal, "desc": desc,
        "obv_up": obv_up, "cmf": cmf_v,
    }


@bot.command(name="volume")
async def volume_cmd(ctx, arg: str = None):
    """
    !volume              → Scan volume spike seluruh watchlist (>2x avg)
    !volume [sektor]     → Scan per sektor
    !volume [KODE]       → Cek volume satu saham
    !volume idx30/lq45   → Scan IDX30/LQ45
    """
    # ── Single stock ─────────────────────────────────────────────────────
    if arg and arg.upper() in WATCHLIST_FLAT + IDX30 + LQ45:
        code = arg.upper()
        m = await ctx.send(f"⏳ Cek volume **{code}**...")
        async with ctx.typing():
            r = await asyncio.to_thread(scan_volume_spike, code, 1.0)
        await m.delete()
        if r is None:
            # Tetap tampilkan info volume meskipun tidak spike
            df = await asyncio.to_thread(get_df, code, "3mo", "1d")
            if df is None or len(df) < 25:
                await ctx.send(f"❌ Data **{code}** tidak tersedia"); return
            vol = df["Volume"].squeeze()
            vol_now = _safe_float(vol.iloc[-1])
            vol_avg = _safe_float(vol.iloc[-20:].mean())
            vol_ratio = round(vol_now / vol_avg, 2) if vol_avg > 0 else 0
            await ctx.send(
                f"📊 **{code}** — Volume: **{vol_now:,.0f}** | "
                f"Avg 20d: **{vol_avg:,.0f}** | Rasio: **{vol_ratio}x**\n"
                f"{'✅ Di atas rata-rata' if vol_ratio >= 1 else '⚠️ Di bawah rata-rata'} — "
                f"tidak ada spike signifikan")
            return
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title=f"📊 Volume — {r['code']}",
            description=f"{r['signal']}\n{r['desc']}",
            color=0x00e676 if "AKUMULASI" in r["signal"] else
                  0xf44336 if "DISTRIBUSI" in r["signal"] else 0xffc107,
            timestamp=datetime.now())
        e.add_field(name="📦 Volume", value=(
            f"• Hari ini: **{r['vol_now']:,.0f}**\n"
            f"• Avg 20 hari: **{r['vol_avg']:,.0f}**\n"
            f"• Rasio: **{r['vol_ratio']}x** rata-rata 🔥"
        ), inline=True)
        e.add_field(name="💰 Money Flow", value=(
            f"• Harga: Rp {r['price']:,.0f} ({r['chg']:+.2f}%)\n"
            f"• OBV: **{'Naik ✅' if r['obv_up'] else 'Turun ❌'}**\n"
            f"• CMF: **{r['cmf']:+.4f}** {'✅' if r['cmf'] > 0 else '❌'}"
        ), inline=True)
        e.set_footer(text=f"Orion v2.0.6 • {now_str}")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)
        return

    # ── Scan mode ────────────────────────────────────────────────────────
    if arg and arg.lower() == "idx30":
        target, label = IDX30, "IDX30"
    elif arg and arg.lower() == "lq45":
        target, label = LQ45, "LQ45"
    elif arg and arg.lower() in SEKTOR_MAP:
        target, label = SEKTOR_MAP[arg.lower()], arg.upper()
    else:
        target, label = WATCHLIST_FLAT, f"Watchlist ({len(WATCHLIST_FLAT)} saham)"

    m = await ctx.send(f"⏳ Scanning volume spike **{label}**...")
    results = []
    async with ctx.typing():
        for code in target:
            r = await asyncio.to_thread(scan_volume_spike, code, 2.0)
            if r:
                results.append(r)
    await m.delete()

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    results.sort(key=lambda x: x["vol_ratio"], reverse=True)

    e = discord.Embed(
        title=f"📊 Volume Spike Scanner — {label}",
        description=f"{now_str} | **{len(results)}** saham volume >2x rata-rata",
        color=0x4f98a3, timestamp=datetime.now())

    if results:
        akum = [r for r in results if "AKUMULASI" in r["signal"]]
        dist = [r for r in results if "DISTRIBUSI" in r["signal"]]
        other = [r for r in results if "SPIKE" in r["signal"]]

        if akum:
            e.add_field(name=f"🟢 Akumulasi ({len(akum)})", value="\n".join([
                f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                f"Vol **{r['vol_ratio']}x** | CMF {r['cmf']:+.3f}"
                for r in akum[:8]
            ]), inline=False)
        if dist:
            e.add_field(name=f"🔴 Distribusi ({len(dist)})", value="\n".join([
                f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                f"Vol **{r['vol_ratio']}x** | CMF {r['cmf']:+.3f}"
                for r in dist[:8]
            ]), inline=False)
        if other:
            e.add_field(name=f"🟡 Volume Spike ({len(other)})", value="\n".join([
                f"`{r['code']}` Rp {r['price']:,.0f} ({r['chg']:+.2f}%) | "
                f"Vol **{r['vol_ratio']}x**"
                for r in other[:8]
            ]), inline=False)
    else:
        e.add_field(name="", value="Tidak ada saham dengan volume spike >2x saat ini.", inline=False)

    e.add_field(name="💡 Tips", value=(
        "• **Akumulasi** = volume tinggi + harga naik + uang masuk → potensi lanjut naik\n"
        "• **Distribusi** = volume tinggi + harga turun + uang keluar → waspada\n"
        "• Gunakan `!volume [KODE]` untuk detail per saham"
    ), inline=False)
    e.set_footer(text=f"⚠️ Bukan rekomendasi investasi • {random.choice(TIPS)}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# DIVIDEND INFO
# ═══════════════════════════════════════════════════════════════════════════════
def get_dividend_info(code):
    """Ambil info dividen dari yfinance."""
    sym = f"{code.upper()}.JK"
    try:
        ticker = yf.Ticker(sym)
        info = ticker.info
        if not info:
            return None

        def safe(key):
            v = info.get(key)
            return None if v in (None, "N/A", float("inf"), float("-inf"), 0.0) else v

        price = safe("currentPrice") or safe("regularMarketPrice") or safe("previousClose")
        if price is None:
            return None

        div_yield = safe("dividendYield")
        div_rate = safe("dividendRate")
        payout_ratio = safe("payoutRatio")
        ex_date = safe("exDividendDate")
        eps = safe("trailingEps")

        # Ambil history dividen
        divs = ticker.dividends
        recent_divs = []
        if divs is not None and len(divs) > 0:
            for date, amount in divs.tail(5).items():
                recent_divs.append({
                    "date": str(date)[:10],
                    "amount": float(amount),
                })

        # Hitung total dividen 1 tahun terakhir
        annual_div = 0
        if divs is not None and len(divs) > 0:
            one_year_ago = pd.Timestamp.now() - pd.DateOffset(years=1)
            recent = divs[divs.index >= one_year_ago]
            annual_div = float(recent.sum()) if len(recent) > 0 else 0

        # Hitung yield manual jika yfinance tidak kasih
        calc_yield = round(annual_div / price * 100, 2) if annual_div > 0 and price > 0 else None

        return {
            "code": code.upper(),
            "name": info.get("shortName", code.upper()),
            "price": price,
            "div_yield": div_yield,
            "div_rate": div_rate,
            "payout_ratio": payout_ratio,
            "ex_date": ex_date,
            "eps": eps,
            "annual_div": annual_div,
            "calc_yield": calc_yield,
            "recent_divs": recent_divs,
        }
    except Exception as e:
        print(f"[DIV] {code}: {e}")
        return None


@bot.command(name="dividend")
async def dividend_cmd(ctx, code: str = "BBCA"):
    """
    !dividend [KODE]  → Info dividen: yield, payout ratio, history
    """
    m = await ctx.send(f"⏳ Mengambil data dividen **{code.upper()}**...")
    async with ctx.typing():
        r = await asyncio.to_thread(get_dividend_info, code.upper())
    await m.delete()

    if r is None:
        await ctx.send(f"❌ Data dividen **{code.upper()}** tidak tersedia"); return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    has_div = r["annual_div"] > 0 or r["div_yield"]

    if has_div:
        # Yield
        yld = r["div_yield"]
        yld_str = f"{yld*100:.2f}%" if yld else (f"{r['calc_yield']}%" if r["calc_yield"] else "N/A")
        # Rating yield
        yld_val = (yld * 100 if yld else r["calc_yield"]) or 0
        if yld_val >= 5:
            rating = "⭐⭐⭐ Sangat Menarik"
            color = 0x00e676
        elif yld_val >= 3:
            rating = "⭐⭐ Menarik"
            color = 0x66bb6a
        elif yld_val >= 1:
            rating = "⭐ Cukup"
            color = 0xffc107
        else:
            rating = "Rendah"
            color = 0x546e7a

        e = discord.Embed(
            title=f"💰 Dividen — {r['code']} ({r['name']})",
            description=f"Harga: **Rp {r['price']:,.0f}** | {rating}",
            color=color, timestamp=datetime.now())

        e.add_field(name="📊 Ringkasan", value=(
            f"• Dividend Yield: **{yld_str}**\n"
            f"• Dividen per Tahun: **Rp {r['annual_div']:,.0f}** /saham\n"
            f"• Payout Ratio: **{r['payout_ratio']*100:.1f}%**\n" if r["payout_ratio"] else
            f"• Dividend Yield: **{yld_str}**\n"
            f"• Dividen per Tahun: **Rp {r['annual_div']:,.0f}** /saham\n"
            f"• Payout Ratio: **N/A**\n"
        ) + (f"• EPS: **Rp {r['eps']:,.0f}**" if r["eps"] else ""), inline=False)

        # History dividen
        if r["recent_divs"]:
            div_lines = [f"`{d['date']}` — Rp {d['amount']:,.0f}" for d in r["recent_divs"]]
            e.add_field(name="📅 History Dividen (5 Terakhir)",
                        value="\n".join(div_lines), inline=False)

        # Simulasi income
        lots = [10, 50, 100]
        if r["annual_div"] > 0:
            sim_lines = [f"• {lot} lot ({lot*100:,} lembar) → **Rp {lot*100*r['annual_div']:,.0f}** /tahun"
                         for lot in lots]
            e.add_field(name="💵 Simulasi Passive Income",
                        value="\n".join(sim_lines), inline=False)

        e.add_field(name="💡 Panduan", value=(
            "• Yield >5% = sangat menarik untuk income investor\n"
            "• Payout Ratio >80% = dividen mungkin tidak sustainable\n"
            "• Cek konsistensi: dividen stabil/naik tiap tahun = lebih baik"
        ), inline=False)
    else:
        color = 0x546e7a
        e = discord.Embed(
            title=f"💰 Dividen — {r['code']} ({r['name']})",
            description=f"Harga: **Rp {r['price']:,.0f}**\n⚠️ Saham ini **belum/tidak membagikan dividen** dalam 1 tahun terakhir.",
            color=color, timestamp=datetime.now())
        e.add_field(name="💡 Info", value=(
            "• Tidak semua saham membagikan dividen\n"
            "• Saham growth biasanya reinvest profit → tidak bagi dividen\n"
            "• Cek fundamental: `!fa " + r['code'] + "`"
        ), inline=False)

    e.set_footer(text=f"Orion v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL REPLAY — Validasi Akurasi Signal Historis
# ═══════════════════════════════════════════════════════════════════════════════
@bot.command(name="replay")
async def replay_cmd(ctx, code: str = "BBCA", period: str = "3mo"):
    """
    !replay [KODE]          → Replay signal 3 bulan (default)
    !replay [KODE] [period] → Period: 1mo, 3mo, 6mo
    Cek signal BUY/SELL yang dihasilkan, lalu bandingkan dengan harga N hari kemudian.
    """
    valid = ["1mo", "3mo", "6mo"]
    if period not in valid:
        await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid)}`"); return

    m = await ctx.send(f"⏳ Replaying signal **{code.upper()}** ({period})...")
    async with ctx.typing():
        def _run_replay():
            df = get_df(code, period, "1d")
            if df is None or len(df) < 60:
                return None
            close = df["Close"].squeeze()

            # Hitung indikator pada seluruh data
            rsi_s = calc_rsi(close)
            _, _, mh_s = calc_macd(close)
            ema20_s = close.ewm(span=20, adjust=False).mean()
            ema50_s = close.ewm(span=50, adjust=False).mean()
            ema200_s = close.ewm(span=200, adjust=False).mean()
            atr_s = calc_atr(df)
            st_s, _, _ = calc_supertrend(df)
            obv_s = calc_obv(df)
            obv_ema_s = obv_s.ewm(span=20, adjust=False).mean()

            signals = []
            for i in range(50, len(df) - 5):
                rsi_v = _safe_float(rsi_s.iloc[i])
                mh_v = _safe_float(mh_s.iloc[i])
                ema20 = _safe_float(ema20_s.iloc[i])
                ema200 = _safe_float(ema200_s.iloc[i])
                atr_v = _safe_float(atr_s.iloc[i])
                st_b = int(st_s.iloc[i]) == 1
                obv_up = _safe_float(obv_s.iloc[i]) > _safe_float(obv_ema_s.iloc[i])
                p = _safe_float(close.iloc[i])

                if any(v != v for v in [rsi_v, mh_v, ema20, ema200, atr_v]):
                    continue
                if atr_v <= 0:
                    continue

                # Deteksi BUY signal
                buy_cond = (rsi_v < 50 and mh_v > 0 and p > ema20 and
                            p > ema200 and st_b)
                # Deteksi SELL signal
                sell_cond = (rsi_v > 55 and mh_v < 0 and p < ema20 and
                             p < ema200 and not st_b)

                if not buy_cond and not sell_cond:
                    continue

                sig_type = "BUY" if buy_cond else "SELL"
                sl = p - 1.5 * atr_v if sig_type == "BUY" else p + 1.5 * atr_v
                tp = p + 2.0 * atr_v if sig_type == "BUY" else p - 2.0 * atr_v

                # Cek hasil 5 hari ke depan
                future = close.iloc[i+1:i+6]
                if len(future) == 0:
                    continue

                if sig_type == "BUY":
                    hit_tp = any(_safe_float(v) >= tp for v in future)
                    hit_sl = any(_safe_float(v) <= sl for v in future)
                else:
                    hit_tp = any(float(v) <= tp for v in future)
                    hit_sl = any(float(v) >= sl for v in future)

                last = _safe_float(future.iloc[-1])

                if hit_tp and not hit_sl:
                    outcome = "✅ WIN"
                    pnl = abs(tp - p) / p * 100
                elif hit_sl:
                    outcome = "❌ LOSS"
                    pnl = -abs(sl - p) / p * 100
                else:
                    chg = (last - p) / p * 100 if sig_type == "BUY" else (p - last) / p * 100
                    outcome = "✅ WIN" if chg > 0 else "❌ LOSS"
                    pnl = chg

                signals.append({
                    "date": str(df.index[i])[:10],
                    "type": sig_type,
                    "price": round(p, 0),
                    "sl": round(sl, 0), "tp": round(tp, 0),
                    "last_5d": round(last, 0),
                    "outcome": outcome,
                    "pnl": round(pnl, 2),
                    "obv_up": obv_up,
                })

            return signals

        signals = await asyncio.to_thread(_run_replay)
    await m.delete()

    if not signals:
        await ctx.send(f"⬜ Tidak ada signal BUY/SELL yang terdeteksi untuk **{code.upper()}** dalam {period}")
        return

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    buys = [s for s in signals if s["type"] == "BUY"]
    sells = [s for s in signals if s["type"] == "SELL"]
    wins = [s for s in signals if "WIN" in s["outcome"]]
    losses = [s for s in signals if "LOSS" in s["outcome"]]
    total = len(signals)
    wr = round(len(wins) / total * 100, 1) if total > 0 else 0
    avg_win = round(sum(s["pnl"] for s in wins) / len(wins), 2) if wins else 0
    avg_loss = round(sum(s["pnl"] for s in losses) / len(losses), 2) if losses else 0
    expectancy = round((wr/100 * avg_win) + ((1-wr/100) * avg_loss), 2)
    pf = round(abs(avg_win * len(wins)) / abs(avg_loss * len(losses)), 2) \
         if losses and avg_loss != 0 else 999

    color = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
    period_label = {"1mo":"1 Bulan","3mo":"3 Bulan","6mo":"6 Bulan"}.get(period, period)

    e = discord.Embed(
        title=f"🔁 Signal Replay — {code.upper()} ({period_label})",
        description=f"Validasi **{total}** signal historis (5 hari ke depan setiap signal)",
        color=color, timestamp=datetime.now())

    e.add_field(name="📊 Akurasi", value=(
        f"• Total Signal: **{total}** (BUY: {len(buys)} | SELL: {len(sells)})\n"
        f"• Win: **{len(wins)}** | Loss: **{len(losses)}**\n"
        f"• Win Rate: **{wr}%** {'✅' if wr >= 55 else '⚠️' if wr >= 45 else '❌'}\n"
        f"• Profit Factor: **{pf}x** {'✅' if pf >= 1.5 else '⚠️'}"
    ), inline=True)

    e.add_field(name="💰 Return", value=(
        f"• Avg Win: **+{avg_win:.2f}%**\n"
        f"• Avg Loss: **{avg_loss:.2f}%**\n"
        f"• Expectancy: **{expectancy:+.2f}%** {'✅' if expectancy > 0 else '❌'}\n"
        f"• R:R Aktual: **1:{abs(avg_win/avg_loss):.2f}**" if avg_loss != 0 else
        f"• Avg Win: **+{avg_win:.2f}%**\n"
        f"• Avg Loss: **{avg_loss:.2f}%**\n"
        f"• Expectancy: **{expectancy:+.2f}%** ✅\n"
        f"• Semua WIN!"
    ), inline=True)

    # Terakhir 8 signal
    recent = signals[-8:]
    lines = []
    for s in recent:
        emoji = "🟢" if s["type"] == "BUY" else "🔴"
        lines.append(
            f"`{s['date']}` {emoji} {s['type']} Rp {s['price']:,.0f} → "
            f"5d: Rp {s['last_5d']:,.0f} | {s['outcome']} ({s['pnl']:+.2f}%)"
        )
    e.add_field(name=f"🕐 {len(recent)} Signal Terakhir",
                value="\n".join(lines), inline=False)

    # Verdict
    if wr >= 60 and expectancy > 0:
        verdict = "🟢 **Signal cukup akurat** untuk saham ini. Bisa dijadikan referensi."
    elif wr >= 45 and expectancy > 0:
        verdict = "🟡 **Signal cukup baik** tapi perlu konfirmasi indikator lain."
    elif wr >= 45:
        verdict = "🟡 **Win rate OK** tapi expectancy negatif — perlu perbaiki R:R."
    else:
        verdict = "🔴 **Signal kurang akurat** untuk saham ini. Gunakan analisis tambahan."
    e.add_field(name="📋 Kesimpulan", value=verdict, inline=False)

    e.add_field(name="⚠️ Disclaimer", value=(
        "Replay menggunakan kondisi sinyal yang disederhanakan. "
        "Past performance ≠ future results."
    ), inline=False)
    e.set_footer(text=f"Orion v2.0.6 • {now_str}")
    await ctx.message.add_reaction("✅")
    await ctx.send(embed=e)


# ═══════════════════════════════════════════════════════════════════════════════
# STRATEGY LAB COMMAND
# ═══════════════════════════════════════════════════════════════════════════════

@bot.command(name="lab")
async def lab_cmd(ctx, code: str = "BBCA", period: str = "1y"):
    """
    !lab [KODE] [period]
    Strategy Lab — backtest & bandingkan 11 strategi TA berbeda.
    Pilih strategi via dropdown, atau test semua sekaligus.
    Period: 3mo, 6mo, 1y (default), 2y, 3y
    """
    if period not in ["3mo", "6mo", "1y", "2y", "3y"]:
        await ctx.send("⚠️ Period valid: `3mo` `6mo` `1y` `2y` `3y`"); return

    code = code.upper()
    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    e = discord.Embed(
        title=f"🔬 Strategy Lab — {code} ({period})",
        description=(
            "Pilih strategi dari dropdown untuk backtest, "
            "atau klik **Test Semua** untuk membandingkan 11 strategi sekaligus.\n\n"
            "Setelah test ≥2 strategi, klik **Bandingkan Semua** untuk ranking & overlay chart."),
        color=0x7c4dff, timestamp=datetime.now())

    strat_list = "\n".join([
        f"{s['emoji']} **{s['name']}** — {s['desc']}"
        for s in LAB_STRATEGIES.values()])
    e.add_field(name="📋 Strategi Tersedia", value=_trunc(strat_list), inline=False)
    e.add_field(name="⚙️ Parameter", value=(
        f"SL: **1.5x ATR** | TP: **2.0–2.5x ATR**\n"
        f"Max Hold: **{dict(zip(['3mo','6mo','1y','2y','3y'],[10,15,22,30,44])).get(period,22)} hari**\n"
        f"Warmup: **200 bar**"), inline=True)
    e.add_field(name="📊 Metrik", value=(
        "Win Rate, Profit Factor, Expected Value\n"
        "Max Drawdown, R:R Ratio, Streak\n"
        "Equity Curve + Per-Trade Chart"), inline=True)
    e.set_footer(text=f"Orion v2.0.6 • Strategy Lab • {now_str}")

    await ctx.message.add_reaction("🔬")
    await ctx.send(embed=e, view=LabView(code, period))


@bot.command(name="labmatrix")
async def labmatrix_cmd(ctx, strategy: str = "live_signal", period: str = "1y"):
    """
    !labmatrix [strategy] [period]
    Test 1 strategi di banyak saham sekaligus untuk lihat konsistensi.
    """
    if strategy not in LAB_STRATEGIES:
        await ctx.send(f"❌ Strategy `{strategy}` tidak ditemukan. "
                       f"Pilihan: {', '.join(LAB_STRATEGIES.keys())}")
        return
    if period not in ["3mo", "6mo", "1y", "2y", "3y"]:
        await ctx.send("⚠️ Period valid: `3mo` `6mo` `1y` `2y` `3y`")
        return

    stocks = DEFAULT_LABMATRIX_STOCKS
    msg = await ctx.send(f"⏳ Running **{LAB_STRATEGIES[strategy]['name']}** di "
                         f"{len(stocks)} saham ({period})...")

    matrix_results = []
    for code in stocks:
        try:
            _, _, st = await asyncio.to_thread(_run_lab_backtest, code, period, strategy)
            if st is None:
                matrix_results.append({"code": code, "status": "no_data",
                    "wr": None, "return": None, "dd": None,
                    "trades": 0, "calmar": None, "rating": "N/A",
                    "sample_quality": "-", "survivability": "-"})
            else:
                matrix_results.append({"code": code, "status": "ok",
                    "wr": st["wr"], "return": st["total_return"], "dd": st["max_dd"],
                    "trades": st["total"], "calmar": st.get("calmar", 0),
                    "rating": st["rating"],
                    "sample_quality": st.get("sample_quality", "?"),
                    "survivability": st.get("survivability", "?")})
        except Exception:
            matrix_results.append({"code": code, "status": "error",
                "wr": None, "return": None, "dd": None,
                "trades": 0, "calmar": None, "rating": "ERR",
                "sample_quality": "-", "survivability": "-"})
        await asyncio.sleep(0.5)

    valid = [r for r in matrix_results if r["status"] == "ok" and r["return"] is not None]

    if not valid:
        await msg.edit(content=f"❌ Tidak ada hasil valid untuk **{strategy}** ({period})")
        return

    avg_return = round(sum(r["return"] for r in valid) / len(valid), 2)
    avg_wr     = round(sum(r["wr"] for r in valid) / len(valid), 1)
    avg_dd     = round(sum(r["dd"] for r in valid) / len(valid), 2)
    avg_calmar = round(sum(r["calmar"] for r in valid) / len(valid), 2)

    profitable = sum(1 for r in valid if r["return"] > 0)
    consistency_pct = round(profitable / len(valid) * 100, 0)

    if len(valid) >= 2:
        return_stdev = round(statistics.stdev([r["return"] for r in valid]), 2)
    else:
        return_stdev = 0

    strat_name = LAB_STRATEGIES[strategy]["name"]

    e = discord.Embed(
        title=f"📊 LabMatrix — {strat_name}",
        description=(f"Period: **{period}** | Saham: **{len(stocks)}** | "
                     f"Valid: **{len(valid)}**\n"
                     f"Incl. biaya IDX ~0.55%/trade | Next-bar entry"),
        color=0x00c853 if avg_return > 0 and consistency_pct >= 60 else
              0xffc107 if avg_return > 0 else 0xf44336,
        timestamp=datetime.now())

    # Monospace table
    tbl = ["```"]
    tbl.append(f"{'Kode':<6} {'Ret%':>7} {'WR%':>6} {'DD%':>7} {'Cal':>5} {'N':>4} {'Rate':>4}")
    tbl.append("─" * 44)
    for r in sorted(matrix_results, key=lambda x: (x["return"] or -999), reverse=True):
        if r["status"] == "ok":
            tbl.append(f"{r['code']:<6} {r['return']:>+7.1f} {r['wr']:>5.1f} "
                       f"{r['dd']:>+7.1f} {r['calmar']:>5.2f} {r['trades']:>4} "
                       f"{r['rating']:>4}")
        else:
            tbl.append(f"{r['code']:<6} {'--':>7} {'--':>6} {'--':>7} {'--':>5} {'--':>4} {'--':>4}")
    tbl.append("```")
    e.add_field(name="📋 Per-Stock Results", value="\n".join(tbl), inline=False)

    e.add_field(name="📈 Avg Return", value=f"**{avg_return:+.2f}%**", inline=True)
    e.add_field(name="🎯 Avg WR", value=f"**{avg_wr:.1f}%**", inline=True)
    e.add_field(name="📉 Avg DD", value=f"**{avg_dd:+.2f}%**", inline=True)
    e.add_field(name="⚖️ Avg Calmar", value=f"**{avg_calmar:.2f}**", inline=True)
    e.add_field(name="✅ Profitable", value=f"**{profitable}/{len(valid)}** ({consistency_pct:.0f}%)", inline=True)
    e.add_field(name="📊 Return σ", value=f"**{return_stdev:.1f}%**", inline=True)

    # Verdict
    vlines = []
    if consistency_pct >= 70:
        vlines.append("✅ **Consistent**: profitable di mayoritas saham")
    elif consistency_pct >= 50:
        vlines.append("⚠️ **Mixed**: profit di sebagian saham, perhatikan risk")
    else:
        vlines.append("❌ **Inconsistent**: hanya profit di minoritas saham — strategi tidak generalize")

    if return_stdev > abs(avg_return) * 2 and avg_return != 0:
        vlines.append("⚠️ Volatilitas hasil tinggi — strategi tidak stabil antar saham")
    if avg_calmar < 1:
        vlines.append("❌ Avg Calmar < 1: return tidak sebanding dengan drawdown")
    elif avg_calmar < 1.5:
        vlines.append("⚠️ Avg Calmar < 1.5: marginal risk-adjusted return")

    avg_trades = round(sum(r["trades"] for r in valid) / len(valid), 0)
    if avg_trades < 20:
        vlines.append(f"⚠️ Avg trades {avg_trades:.0f}: sample borderline untuk validasi")

    e.add_field(name="🎓 Verdict", value="\n".join(vlines) if vlines else "—", inline=False)
    e.set_footer(text=f"Orion v2.0.6 • !labmatrix {strategy} {period}")

    await msg.edit(content=None, embed=e)


@bot.command(name="ping")
async def ping_cmd(ctx):
    await ctx.send(f"🏓 Pong! Latensi: **{round(bot.latency*1000)}ms**")

# ─── Auto Signal Loop ─────────────────────────────────────────────────────────
@tasks.loop(minutes=5)
async def auto_signal_loop():
    if SIGNAL_CHANNEL==0: return
    now=datetime.now(WIB)
    if now.weekday()>=5: return
    h,m=now.hour,now.minute
    if not ((h==9 and 15<=m<20) or (h==15 and 45<=m<50)): return
    channel=bot.get_channel(SIGNAL_CHANNEL)
    if not channel: return
    label="🌅 **SIGNAL PAGI**" if h==9 else "🌆 **SIGNAL SORE**"
    await channel.send(f"{label} — Scanning {len(WATCHLIST_FLAT)} saham (v2.0.6 Full TA)...")
    top=[]
    for code in WATCHLIST_FLAT:
        r=await asyncio.to_thread(generate_signal, code)
        if r and "BUY" in r["signal"]: top.append(r)
    top.sort(key=lambda x:x["score"],reverse=True)
    for r in top[:5]:
        await channel.send(embed=signal_embed(r), view=SignalView(r["code"]))
        await log_signal_to_journal(r, bot)
        if r.get("swing_setup"):
            try: setup_memory_save(r)
            except Exception: pass
        await asyncio.sleep(1)
    if not top: await channel.send("🟡 Tidak ada sinyal BUY kuat saat ini.")

# ─── Market Brief Loop ────────────────────────────────────────────────────────
@tasks.loop(minutes=1)
async def market_brief_loop():
    if BRIEF_CHANNEL==0: return
    now=datetime.now(WIB)
    if now.weekday()>=5: return
    h,m=now.hour,now.minute
    channel=bot.get_channel(BRIEF_CHANNEL)
    if not channel: return
    if h==8 and m==30 and now.weekday()==0:   # Senin 08:30 — Weekly Fundamental Brief
        e=await build_weekly_brief()
        await channel.send(embed=e)
    elif h==8 and m==45:
        e=await build_morning_brief()
        await channel.send(embed=e)
    elif h==12 and m==15:
        e=await build_midday_brief()
        await channel.send(embed=e)
    elif h==16 and m==15:
        e=await build_closing_brief()
        await channel.send(embed=e)

# ─── Edu Loop ─────────────────────────────────────────────────────────────────
@tasks.loop(minutes=1)
async def edu_loop():
    if EDU_CHANNEL == 0: return
    now = datetime.now(WIB)
    if now.weekday() >= 5: return          # skip Sabtu-Minggu
    h, m = now.hour, now.minute
    channel = bot.get_channel(EDU_CHANNEL)
    if not channel: return

    if h == 7 and m == 30:                 # 07:30 — Tip Pagi harian
        e = daily_tip_embed(now.weekday())
        await channel.send(embed=e)

    elif h == 8 and m == 0 and now.weekday() == 0:  # Senin 08:00 — Weekly Lesson
        e = await build_weekly_lesson()
        await channel.send(embed=e)


# ─── Swing Alert Loop ─────────────────────────────────────────────────────────
@tasks.loop(minutes=15)
async def breakout_alert_loop():
    """
    Scan swing setup setiap 15 menit jam bursa.
    Menggunakan generate_signal() — logika identik dengan !signal.
    Alert hanya dikirim jika:
      - signal BUY / STRONG BUY
      - swing_setup quality >= 60
      - Belum pernah alert hari ini untuk saham yang sama
        (kecuali quality naik >= 15 poin dari alert sebelumnya)
    """
    ch_id = ALERT_CHANNEL if ALERT_CHANNEL else SIGNAL_CHANNEL
    if ch_id == 0: return
    now = datetime.now(WIB)
    if now.weekday() >= 5: return                          # skip Sabtu-Minggu
    if not (9 <= now.hour < 16): return                    # hanya jam bursa
    channel = bot.get_channel(ch_id)
    if not channel: return

    today = now.strftime("%Y-%m-%d")
    found = []

    for code in WATCHLIST_FLAT:
        r = await asyncio.to_thread(generate_signal, code)
        if r is None: continue

        # Filter 1: harus BUY atau STRONG BUY
        if "BUY" not in r.get("signal", ""): continue

        # Filter 2: swing setup harus ada dan quality >= 60
        sw = r.get("swing_setup")
        quality = sw.get("quality", 0) if sw else 0
        if quality < 60: continue

        # Deduplication — skip jika sudah alert hari ini dengan quality serupa
        prev = _SWING_ALERTED.get(code)
        if prev and prev["date"] == today:
            if quality < prev["quality"] + 15:   # re-alert hanya jika naik >= 15 poin
                continue

        _SWING_ALERTED[code] = {"date": today, "quality": quality, "signal": r["signal"]}
        _cache_save()  # persist agar tidak hilang saat restart
        # Simpan ke setup memory untuk re-entry alert nanti
        try:
            setup_memory_save(r)
        except Exception as e:
            print(f"[SETUP_MEMORY] save error {code}: {e}")
        found.append(r)

    if not found: return

    # Kirim header ringkas
    lines = []
    for r in found:
        sw   = r.get("swing_setup") or {}
        q    = sw.get("quality", 0)
        name = sw.get("setup_name", "—")
        q_bar = "🟢" if q >= 80 else "🟡"
        lines.append(
            f"{q_bar} **{r['code']}** — {name} (Q={q}) | "
            f"Rp {r['price']:,.0f} | {r['signal']}")

    summary = discord.Embed(
        title=f"🔔 Swing Alert — {len(found)} setup aktif",
        description="\n".join(lines),
        color=0x00e676,
        timestamp=datetime.now())
    summary.set_footer(text=f"Orion v2.0.6 • {now.strftime('%H:%M WIB')} • ⚠️ Bukan rekomendasi investasi")
    await channel.send(embed=summary)

    # Kirim detail per saham (maks 5) — embed identik dengan !signal
    for r in found[:5]:
        await channel.send(embed=signal_embed(r), view=SignalView(r["code"]))
        await asyncio.sleep(1)

# ─── Setup Re-Entry Alert Loop ─────────────────────────────────────────────
@tasks.loop(minutes=30)
async def reentry_alert_loop():
    """
    Cek setiap 30 menit jam bursa: apakah ada saham yang harganya sudah
    kembali ke entry zone dari swing setup sebelumnya.
    Alert ke ALERT_CHANNEL sebagai "kesempatan kedua".
    """
    ch_id = ALERT_CHANNEL if ALERT_CHANNEL else SIGNAL_CHANNEL
    if ch_id == 0: return
    now = datetime.now(WIB)
    if now.weekday() >= 5: return
    if not (9 <= now.hour < 16): return
    channel = bot.get_channel(ch_id)
    if not channel: return

    # Expire setup lama
    try:
        setup_memory_expire_old()
    except Exception:
        pass

    # Cek re-entry
    try:
        hits = await asyncio.to_thread(setup_memory_check_reentry)
    except Exception as e:
        print(f"[RE-ENTRY] check error: {e}")
        return

    if not hits:
        return

    # Validasi: pastikan kondisi teknikal masih layak (RSI tidak oversold extreme, EMA200 masih OK)
    valid_hits = []
    for h in hits:
        try:
            r = await asyncio.to_thread(generate_signal, h["code"])
            if r is None:
                continue
            # Tolak jika signal sekarang STRONG SELL atau SKIP
            sig_now = r.get("signal", "")
            if "STRONG SELL" in sig_now or "SKIP" in sig_now:
                continue
            h["current_signal"] = sig_now
            h["current_rsi"] = r.get("rsi", 0)
            h["current_score"] = r.get("score", 50)
            valid_hits.append(h)
        except Exception:
            continue

    if not valid_hits:
        return

    # Kirim alert
    lines = []
    for h in valid_hits[:8]:
        days = h["days_ago"]
        lines.append(
            f"🔄 **{h['code']}** — Re-entry zona {h['setup_name']} (Q={h['quality']})\n"
            f"   Setup {days} hari lalu di Rp {h['price_at_detect']:,.0f} → "
            f"sekarang Rp {h['price']:,.0f}\n"
            f"   Entry zone: Rp {h['entry_zone_lo']:,.0f} – {h['entry_zone_hi']:,.0f} | "
            f"SL: Rp {h['sl']:,.0f} | TP1: Rp {h['tp1']:,.0f}\n"
            f"   Signal saat ini: {h['current_signal']} | RSI: {h['current_rsi']}"
        )

    e = discord.Embed(
        title=f"🔄 Re-Entry Alert — {len(valid_hits)} saham kembali ke entry zone",
        description="\n\n".join(lines),
        color=0x00b0ff,
        timestamp=datetime.now())
    e.set_footer(text="Orion • Setup Memory • Bukan rekomendasi investasi")
    await channel.send(embed=e)

    # Tandai sudah di-alert
    for h in valid_hits:
        try:
            setup_memory_mark_alerted(h["id"])
        except Exception:
            pass

@reentry_alert_loop.before_loop
async def _reentry_before():
    await bot.wait_until_ready()

# ─── Journal Eval Loop ──────────────────────────────────────────────────────
@tasks.loop(minutes=1)
async def journal_eval_loop():
    now = datetime.now(WIB)
    if now.weekday() >= 5: return
    if not (now.hour == 16 and now.minute == 30): return
    print("[JOURNAL] Running daily evaluation...")
    await evaluate_pending_signals(bot)

@journal_eval_loop.before_loop
async def _journal_eval_before():
    await bot.wait_until_ready()

# ─── Commands: Signal Journal ────────────────────────────────────────────────
@bot.command(name="stats")
async def stats_cmd(ctx, period: str = "all"):
    """!stats [all|7d|30d|90d|regime] — Win rate & performance dari journal."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    where_clause = "WHERE outcome IS NOT NULL"
    if period == "7d":
        where_clause += " AND timestamp >= datetime('now', '-7 days')"
    elif period == "30d":
        where_clause += " AND timestamp >= datetime('now', '-30 days')"
    elif period == "90d":
        where_clause += " AND timestamp >= datetime('now', '-90 days')"

    c.execute(f"SELECT * FROM signals {where_clause}")
    rows = c.fetchall()

    if not rows:
        await ctx.send("📊 Belum ada data signal dengan outcome untuk periode ini.")
        conn.close()
        return

    total = len(rows)
    wins = sum(1 for r in rows if r["outcome"] and "tp" in r["outcome"])
    losses = sum(1 for r in rows if r["outcome"] == "sl_hit")
    expired = sum(1 for r in rows if r["outcome"] == "expired")

    win_rate = wins / total * 100 if total else 0
    avg_pnl = sum(r["pnl_pct"] or 0 for r in rows) / total if total else 0
    avg_win = (sum(r["pnl_pct"] or 0 for r in rows if r["outcome"] and "tp" in r["outcome"])
               / wins) if wins else 0
    avg_loss = (sum(r["pnl_pct"] or 0 for r in rows if r["outcome"] == "sl_hit")
                / losses) if losses else 0

    e = discord.Embed(
        title=f"📊 Signal Journal Stats \u00b7 {period}",
        color=0x00c853 if win_rate >= 50 else 0xf44336,
        timestamp=datetime.now(),
    )
    e.add_field(name="Total Signals", value=str(total), inline=True)
    e.add_field(name="Win Rate", value=f"{win_rate:.1f}%", inline=True)
    e.add_field(name="Avg PnL", value=f"{avg_pnl:+.2f}%", inline=True)
    e.add_field(name="Wins (TP)", value=str(wins), inline=True)
    e.add_field(name="Losses (SL)", value=str(losses), inline=True)
    e.add_field(name="Expired", value=str(expired), inline=True)
    e.add_field(name="Avg Win", value=f"{avg_win:+.2f}%", inline=True)
    e.add_field(name="Avg Loss", value=f"{avg_loss:+.2f}%", inline=True)

    if wins and losses:
        expectancy = (win_rate / 100 * avg_win) + ((1 - win_rate / 100) * avg_loss)
        e.add_field(name="Expectancy", value=f"{expectancy:+.2f}%/trade", inline=True)

    if period == "regime":
        c.execute("""
            SELECT regime, COUNT(*) as total,
                   SUM(CASE WHEN outcome LIKE 'tp%' THEN 1 ELSE 0 END) as wins
            FROM signals
            WHERE outcome IS NOT NULL
            GROUP BY regime
        """)
        regime_rows = c.fetchall()
        regime_text = "\n".join(
            f"{r['regime']}: {r['wins']}/{r['total']} "
            f"({r['wins']/r['total']*100:.0f}%)"
            for r in regime_rows if r['total'] > 0
        )
        e.add_field(name="Per Regime", value=regime_text or "N/A", inline=False)

    # Pending count
    c.execute("SELECT COUNT(*) as cnt FROM signals WHERE outcome IS NULL")
    pending_cnt = c.fetchone()["cnt"]
    e.set_footer(text=f"Orion \u00b7 {pending_cnt} sinyal masih pending")

    conn.close()
    await ctx.send(embed=e)

@bot.command(name="journal")
async def journal_cmd(ctx, code: str = None):
    """!journal [KODE] — History sinyal per saham (max 10 terakhir)."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    if code:
        code = code.upper()
        if not code.endswith(".JK"):
            code += ".JK"
        c.execute("SELECT * FROM signals WHERE code = ? ORDER BY id DESC LIMIT 10", (code,))
    else:
        c.execute("SELECT * FROM signals ORDER BY id DESC LIMIT 10")

    rows = c.fetchall()
    conn.close()

    if not rows:
        label = f"**{code}**" if code else "watchlist"
        await ctx.send(f"📝 Belum ada sinyal tercatat untuk {label}.")
        return

    title = f"📝 Journal — {code}" if code else "📝 Journal — 10 Terakhir"
    e = discord.Embed(title=title, color=0x4f98a3, timestamp=datetime.now())

    for row in rows:
        outcome = row["outcome"] or "pending"
        emoji = {"tp1_hit": "✅", "tp2_hit": "✅✅", "tp3_hit": "🎯",
                 "sl_hit": "❌", "expired": "⌛", "pending": "⏳"}.get(outcome, "❓")
        pnl_str = f" ({row['pnl_pct']:+.2f}%)" if row["pnl_pct"] is not None else ""
        sig_date = row["timestamp"][:10] if row["timestamp"] else "?"
        e.add_field(
            name=f"{emoji} #{row['id']} {row['code']} \u00b7 {row['signal']}",
            value=(
                f"Entry: Rp {row['entry_price']:,.0f} \u00b7 {sig_date}\n"
                f"Outcome: **{outcome}**{pnl_str}"
            ),
            inline=True,
        )

    e.set_footer(text="Orion \u00b7 Signal Journal")
    await ctx.send(embed=e)


@bot.command(name="winrate")
async def winrate_cmd(ctx, code: str = None, period: str = "all"):
    """
    !winrate            → Win rate semua sinyal
    !winrate BBCA       → Win rate untuk saham tertentu
    !winrate BBCA 30d   → Win rate 30 hari terakhir (7d/30d/90d/all)
    """
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Build query
    conditions = ["outcome IS NOT NULL", "outcome != 'pending'", "outcome != 'no_entry'"]
    params = []

    if code:
        code = code.upper()
        tk = code if code.endswith(".JK") else f"{code}.JK"
        conditions.append("code = ?")
        params.append(tk)

    # Period filter
    period_days = {"7d": 7, "30d": 30, "90d": 90}.get(period.lower())
    if period_days:
        cutoff = (datetime.now() - timedelta(days=period_days)).strftime("%Y-%m-%d")
        conditions.append("timestamp >= ?")
        params.append(cutoff)

    where = " AND ".join(conditions)
    c.execute(f"SELECT * FROM signals WHERE {where} ORDER BY timestamp DESC", params)
    rows = c.fetchall()
    conn.close()

    if not rows:
        label = f"**{code}**" if code else "semua saham"
        await ctx.send(f"📊 Belum ada sinyal selesai untuk {label}.")
        return

    # Hitung statistik
    total   = len(rows)
    wins    = [r for r in rows if r["outcome"] in ("tp1_hit", "tp2_hit", "tp3_hit")]
    losses  = [r for r in rows if r["outcome"] == "sl_hit"]
    expired = [r for r in rows if r["outcome"] in ("expired", "no_entry")]
    win_n   = len(wins)
    loss_n  = len(losses)
    exp_n   = len(expired)

    win_rate = win_n / total * 100 if total else 0
    avg_win  = sum(r["pnl_pct"] for r in wins   if r["pnl_pct"]) / win_n  if win_n  else 0
    avg_loss = sum(r["pnl_pct"] for r in losses if r["pnl_pct"]) / loss_n if loss_n else 0
    avg_pnl  = sum(r["pnl_pct"] for r in rows   if r["pnl_pct"]) / total  if total  else 0

    # Profit factor
    gross_profit = sum(r["pnl_pct"] for r in wins   if r["pnl_pct"] and r["pnl_pct"] > 0)
    gross_loss   = abs(sum(r["pnl_pct"] for r in losses if r["pnl_pct"] and r["pnl_pct"] < 0))
    pf = round(gross_profit / gross_loss, 2) if gross_loss > 0 else "∞"

    # Best & worst trade
    pnl_rows  = [r for r in rows if r["pnl_pct"] is not None]
    best_row  = max(pnl_rows, key=lambda r: r["pnl_pct"]) if pnl_rows else None
    worst_row = min(pnl_rows, key=lambda r: r["pnl_pct"]) if pnl_rows else None

    # Top performing stocks
    from collections import defaultdict
    stock_stats: dict = defaultdict(lambda: {"w": 0, "l": 0, "pnl": 0.0})
    for r in rows:
        cd = r["code"].replace(".JK","")
        if r["outcome"] in ("tp1_hit","tp2_hit","tp3_hit"):
            stock_stats[cd]["w"] += 1
        elif r["outcome"] == "sl_hit":
            stock_stats[cd]["l"] += 1
        if r["pnl_pct"]:
            stock_stats[cd]["pnl"] += r["pnl_pct"]

    top_stocks = sorted(stock_stats.items(), key=lambda x: x[1]["pnl"], reverse=True)[:5]

    # Color based on winrate
    color = 0x2ecc71 if win_rate >= 55 else 0xe67e22 if win_rate >= 45 else 0xe74c3c
    wr_emoji = "🟢" if win_rate >= 55 else "🟡" if win_rate >= 45 else "🔴"

    title_parts = ["📊 Win Rate"]
    if code: title_parts.append(f"— {code}")
    if period != "all": title_parts.append(f"({period})")
    title = " ".join(title_parts)

    period_label = f"periode {period}" if period != "all" else "semua waktu"
    e = discord.Embed(title=title, color=color, timestamp=datetime.now(),
                      description=f"Statistik akurasi sinyal · {period_label} · **{total} sinyal**")

    e.add_field(name=f"{wr_emoji} Win Rate",
                value=f"**{win_rate:.1f}%** ({win_n}W / {loss_n}L / {exp_n} expired)",
                inline=False)
    e.add_field(name="📈 Avg Profit (TP)",  value=f"**+{avg_win:.2f}%**",  inline=True)
    e.add_field(name="📉 Avg Loss (SL)",    value=f"**{avg_loss:.2f}%**",  inline=True)
    e.add_field(name="💡 Avg PnL/trade",    value=f"**{avg_pnl:+.2f}%**", inline=True)
    e.add_field(name="⚖️ Profit Factor",    value=f"**{pf}**",             inline=True)

    if best_row:
        e.add_field(name="🏆 Best Trade",
                    value=f"`{best_row['code'].replace('.JK','')}` {best_row['pnl_pct']:+.2f}% ({best_row['outcome']})",
                    inline=True)
    if worst_row:
        e.add_field(name="💀 Worst Trade",
                    value=f"`{worst_row['code'].replace('.JK','')}` {worst_row['pnl_pct']:+.2f}% ({worst_row['outcome']})",
                    inline=True)

    if top_stocks:
        lines = []
        for cd, st in top_stocks:
            wr_s = st["w"] / (st["w"] + st["l"]) * 100 if (st["w"] + st["l"]) > 0 else 0
            lines.append(f"`{cd}` {st['pnl']:+.1f}% · WR {wr_s:.0f}% ({st['w']}W/{st['l']}L)")
        e.add_field(name="🏅 Top 5 Saham (by PnL)", value="\n".join(lines), inline=False)

    e.set_footer(text="Orion · Signal Journal · Hanya trade yg entry tersentuh · Bukan rekomendasi investasi")
    await ctx.send(embed=e)

# ─── Commands: Setup Memory / Re-Entry ────────────────────────────────────────
@bot.command(name="reentry")
async def reentry_cmd(ctx, arg: str = None, arg2: str = None):
    """
    !reentry              → Cek saham yg harganya sudah masuk entry zone
    !reentry list         → Semua setup aktif tersimpan
    !reentry [KODE]       → Setup memory untuk saham tertentu
    !reentry close [KODE] → Tutup manual setup (sudah cut loss / TP)
    !reentry history      → Riwayat semua setup (aktif, closed, expired)
    !reentry eval         → Evaluasi: mana yg TP hit, SL hit, masih open
    """
    sub = (arg or "").lower()

    # ── !reentry close [KODE] ─────────────────────────────────────────────
    if sub == "close":
        if not arg2:
            await ctx.send("⚠️ Format: `!reentry close [KODE]`\nContoh: `!reentry close BBCA`")
            return
        code = arg2.upper()
        count = await asyncio.to_thread(setup_memory_close, code)
        if count:
            await ctx.send(f"✅ {count} setup **{code}** ditutup manual.")
        else:
            await ctx.send(f"📭 Tidak ada setup aktif untuk **{code}**.")
        return

    # ── !reentry list ─────────────────────────────────────────────────────
    if sub == "list":
        rows = await asyncio.to_thread(setup_memory_get_active)
        if not rows:
            await ctx.send("📭 Tidak ada setup tersimpan yang masih aktif.")
            return
        lines = []
        for r in rows[:20]:
            days = (datetime.now(WIB) - datetime.strptime(r["detected_date"], "%Y-%m-%d").replace(tzinfo=WIB)).days
            exp = r["expires_date"]
            alert_icon = "✅" if r["alerted_reentry"] else "⏳"
            lines.append(
                f"{alert_icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                f"   {days}d lalu | Entry: Rp {r['entry_zone_lo']:,.0f}–{r['entry_zone_hi']:,.0f} | "
                f"Exp: {exp}")
        e = discord.Embed(
            title=f"📋 Setup Memory — {len(rows)} aktif",
            description="\n".join(lines),
            color=0x00b0ff, timestamp=datetime.now())
        e.set_footer(text="✅ = sudah re-entry alert | ⏳ = menunggu harga masuk zona | !reentry close [KODE] untuk tutup manual")
        await ctx.send(embed=e)
        return

    # ── !reentry history ──────────────────────────────────────────────────
    if sub == "history":
        rows = await asyncio.to_thread(setup_memory_get_history, 20)
        if not rows:
            await ctx.send("📭 Belum ada history setup memory.")
            return
        lines = []
        status_icon = {"active": "🟢", "closed": "⬜", "expired": "⏰", "invalidated": "❌"}
        for r in rows:
            icon = status_icon.get(r["status"], "❓")
            lines.append(
                f"{icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                f"   {r['detected_date']} | Entry: Rp {r['entry_zone_lo']:,.0f}–{r['entry_zone_hi']:,.0f} | "
                f"Status: {r['status']}")
        e = discord.Embed(
            title=f"📜 Setup Memory History — {len(rows)} terbaru",
            description="\n".join(lines),
            color=0x78909c, timestamp=datetime.now())
        e.set_footer(text="🟢 aktif | ⬜ closed manual | ⏰ expired | ❌ invalidated (kondisi berubah)")
        await ctx.send(embed=e)
        return

    # ── !reentry eval ─────────────────────────────────────────────────────
    if sub == "eval":
        await ctx.message.add_reaction("⏳")
        async with ctx.typing():
            results = await asyncio.to_thread(setup_memory_evaluate)
        await ctx.message.remove_reaction("⏳", bot.user)

        if not results:
            await ctx.send("📭 Belum ada setup untuk dievaluasi.")
            return

        tp_count = sum(1 for r in results if r["tp_hit"])
        sl_count = sum(1 for r in results if r["sl_hit"] and not r["tp_hit"])
        open_count = sum(1 for r in results if not r["tp_hit"] and not r["sl_hit"])
        total = len(results)
        wr = round(tp_count / total * 100, 1) if total > 0 else 0

        lines = []
        for r in results[:15]:
            icon = "✅" if r["tp_hit"] else "❌" if r["sl_hit"] else "🔵"
            lines.append(
                f"{icon} **{r['code']}** — {r['setup_name']} (Q={r['quality']})\n"
                f"   Entry: Rp {r['entry_lo']:,.0f} | Hi: {r['high_since']:,.0f} | "
                f"Lo: {r['low_since']:,.0f} | Now: {r['current']:,.0f}\n"
                f"   → {r['outcome']}")

        desc = (
            f"**Win Rate: {wr}%** ({tp_count} TP / {total} total)\n"
            f"✅ TP hit: {tp_count} | ❌ SL hit: {sl_count} | 🔵 Open: {open_count}\n\n"
            + "\n".join(lines)
        )
        e = discord.Embed(
            title=f"📊 Setup Memory Evaluation — {total} setup",
            description=desc,
            color=0x00e676 if wr >= 50 else 0xff9800 if wr >= 30 else 0xf44336,
            timestamp=datetime.now())
        e.set_footer(text="Orion • Evaluasi otomatis berdasarkan harga setelah setup terdeteksi")
        await ctx.send(embed=e)
        return

    # ── !reentry [KODE] ──────────────────────────────────────────────────
    if arg and sub not in ("list", "close", "history", "eval"):
        code = arg.upper()
        rows = await asyncio.to_thread(setup_memory_get_active, code)
        p = await asyncio.to_thread(get_price, code)
        price = p["price"] if p else 0
        if not rows:
            await ctx.send(f"📭 Tidak ada setup tersimpan untuk **{code}**.\n"
                           f"Gunakan `!reentry history` untuk lihat yang sudah expired.")
            return
        lines = []
        for r in rows:
            days = (datetime.now(WIB) - datetime.strptime(r["detected_date"], "%Y-%m-%d").replace(tzinfo=WIB)).days
            lo, hi = r["entry_zone_lo"], r["entry_zone_hi"]
            in_zone = lo * 0.99 <= price <= hi if price else False
            zone_icon = "🟢 DI ZONA ENTRY!" if in_zone else "⏳ Di luar zona"
            lines.append(
                f"**{r['setup_name']}** (Q={r['quality']}) — {days} hari lalu\n"
                f"   Harga saat detect: Rp {r['price_at_detect']:,.0f}\n"
                f"   Entry zone: Rp {lo:,.0f} – {hi:,.0f}\n"
                f"   SL: Rp {r['sl']:,.0f} | TP1: Rp {r['tp1']:,.0f} | R:R 1:{r['rr']}\n"
                f"   Harga sekarang: Rp {price:,.0f} → {zone_icon}")
        e = discord.Embed(
            title=f"🔄 Setup Memory — {code}",
            description="\n\n".join(lines),
            color=0x00e676 if any(r["entry_zone_lo"] * 0.99 <= price <= r["entry_zone_hi"] for r in rows if price) else 0x00b0ff,
            timestamp=datetime.now())
        e.set_footer(text="Orion • Setup Memory • !reentry close " + code + " untuk tutup manual")
        await ctx.send(embed=e)
        return

    # ── Default: cek re-entry sekarang ────────────────────────────────────
    await ctx.message.add_reaction("⏳")
    async with ctx.typing():
        hits = await asyncio.to_thread(setup_memory_check_reentry)
    await ctx.message.remove_reaction("⏳", bot.user)

    if not hits:
        await ctx.send(
            "📭 Tidak ada saham yang saat ini berada di zona entry dari setup sebelumnya.\n"
            "**Sub-command:**\n"
            "`!reentry list` — Semua setup aktif\n"
            "`!reentry history` — Riwayat setup\n"
            "`!reentry eval` — Evaluasi win rate\n"
            "`!reentry close [KODE]` — Tutup manual\n"
            "`!reentry [KODE]` — Cek per saham")
        return

    lines = []
    for h in hits[:10]:
        lines.append(
            f"🔄 **{h['code']}** — {h['setup_name']} (Q={h['quality']})\n"
            f"   Setup {h['days_ago']} hari lalu di Rp {h['price_at_detect']:,.0f} → "
            f"sekarang Rp {h['price']:,.0f}\n"
            f"   Entry zone: Rp {h['entry_zone_lo']:,.0f} – {h['entry_zone_hi']:,.0f}\n"
            f"   SL: Rp {h['sl']:,.0f} | TP1: Rp {h['tp1']:,.0f} | R:R 1:{h['rr']}")
    e = discord.Embed(
        title=f"🔄 Re-Entry — {len(hits)} saham di zona entry",
        description="\n\n".join(lines),
        color=0x00e676, timestamp=datetime.now())
    e.set_footer(text="Orion • Setup masih valid secara teknikal • Bukan rekomendasi investasi")
    await ctx.send(embed=e)

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("⚠️ Ketik `!help` untuk format perintah.")
    elif isinstance(error, commands.CommandNotFound):
        await ctx.send("❓ Perintah tidak dikenal. Ketik `!help`")
    else:
        print(f"[ERR] {error}")

if __name__=="__main__":
    if not DISCORD_TOKEN:
        print("❌ DISCORD_TOKEN tidak ada di .env!"); exit(1)
    print(f"🚀 Orion v2.0.6 Full Edition | {len(WATCHLIST_FLAT)} saham")
    bot.run(DISCORD_TOKEN)
"}"