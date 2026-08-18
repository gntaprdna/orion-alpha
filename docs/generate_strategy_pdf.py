#!/usr/bin/env python3
"""
Generate Orion Alpha Trading Strategy Methodology PDF
Usage: python docs/generate_strategy_pdf.py
Output: docs/strategy.pdf

Source-of-truth: docs/strategy.md (engine v9, post tahap-5 cleanup).
Always sync this script when strategy.md changes; otherwise the rendered
PDF and the markdown drift apart.
"""
from fpdf import FPDF
from datetime import datetime


class StrategyPDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)

    def header(self):
        if self.page_no() > 1:
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(120, 120, 120)
            self.cell(0, 8, "Orion Alpha v2.6 - Trading Strategy Methodology", align="L")
            self.cell(0, 8, f"Page {self.page_no()}", align="R",
                      new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(200, 200, 200)
            self.line(10, 14, 200, 14)
            self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10,
                  "Educational purpose only. Not investment advice. DYOR.",
                  align="C")

    def section_title(self, num, title):
        self.ln(4)
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(25, 80, 140)
        self.cell(0, 10, f"{num}. {title}", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(25, 80, 140)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def sub_title(self, title):
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(50, 50, 50)
        self.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def sub_sub_title(self, title):
        self.set_font("Helvetica", "BI", 10)
        self.set_text_color(70, 70, 70)
        self.cell(0, 6, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def body(self, text):
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(60, 60, 60)
        self.multi_cell(0, 5, text)
        self.ln(2)

    def bullet(self, text, indent=0):
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(60, 60, 60)
        x = 14 + indent
        self.set_x(x)
        self.cell(4, 5, "-")
        self.multi_cell(186 - indent, 5, text)
        self.ln(0.5)

    def table_row(self, cols, widths, bold=False, fill=False, size=8.5):
        style = "B" if bold else ""
        if fill:
            self.set_fill_color(230, 238, 248)
        self.set_font("Helvetica", style, size)
        self.set_text_color(40, 40, 40)
        h = 6
        for col, w in zip(cols, widths):
            self.cell(w, h, str(col), border=1, fill=fill)
        self.ln()

    def info_box(self, title, text):
        self.set_fill_color(255, 248, 225)
        self.set_draw_color(220, 180, 50)
        # Measure text height first
        self.set_font("Helvetica", "", 8.5)
        text_lines = self.multi_cell(184, 5, text, dry_run=True, output="LINES")
        block_h = 7 + 5 * len(text_lines) + 4  # title + text lines + padding
        y = self.get_y()
        if y + block_h > 270:
            self.add_page()
            y = self.get_y()
        self.rect(10, y, 190, block_h, style="DF")
        self.set_xy(13, y + 2)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(130, 90, 0)
        self.cell(0, 5, title, new_x="LMARGIN", new_y="NEXT")
        self.set_x(13)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(100, 70, 0)
        self.multi_cell(184, 5, text)
        self.set_y(y + block_h + 3)

    def warn_box(self, text):
        self.set_fill_color(255, 235, 235)
        self.set_draw_color(200, 80, 80)
        y = self.get_y()
        block_h = 10
        if y + block_h > 270:
            self.add_page()
            y = self.get_y()
        self.rect(10, y, 190, block_h, style="DF")
        self.set_xy(13, y + 2.5)
        self.set_font("Helvetica", "I", 8.5)
        self.set_text_color(150, 40, 40)
        self.cell(0, 5, text, new_x="LMARGIN", new_y="NEXT")
        self.set_y(y + block_h + 3)


def _safe_page(pdf, needed=30):
    """Add page if less than `needed` mm remaining."""
    if pdf.get_y() > 280 - needed:
        pdf.add_page()


def _setup_block(pdf, name, desc, hard_reqs, soft_reqs, quality_items,
                 holding, min_quality, extra_notes=None):
    """Render a single setup documentation block."""
    _safe_page(pdf, 60)
    pdf.sub_sub_title(name)
    pdf.body(desc)

    w = [95, 15, 80]
    pdf.table_row(["Requirement", "Type", "Detail"], w, bold=True, fill=True)
    for req, detail in hard_reqs:
        pdf.table_row([req, "Hard", detail], w)
    for req, detail in soft_reqs:
        pdf.table_row([req, "Soft", detail], w)

    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 5,
             f"Quality: passed / {quality_items} x 100.  "
             f"Min quality: {min_quality}.  "
             f"Holding: {holding} days.",
             new_x="LMARGIN", new_y="NEXT")
    if extra_notes:
        pdf.cell(0, 5, extra_notes, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)


def build_pdf():
    pdf = StrategyPDF()

    # ── COVER ────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.ln(40)
    pdf.set_font("Helvetica", "B", 30)
    pdf.set_text_color(25, 80, 140)
    pdf.cell(0, 14, "Orion Alpha", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 16)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 10, "Trading Strategy Methodology", align="C",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, "v2.6  -  Engine v9 (post tahap-5 cleanup)",
             align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_draw_color(25, 80, 140)
    pdf.line(70, pdf.get_y(), 140, pdf.get_y())
    pdf.ln(10)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 90, 90)
    lines = [
        "15 Active Swing Setup Detectors  |  12-Point Confluence",
        "4 Market Regimes  |  3-Phase Chandelier Trail (3 ATR / 2 ATR)",
        "Per-Setup MAX_HOLD  |  Weekly MTF + IHSG Regime in Backtest",
        "",
        "WATCHLIST_FLAT (62)  +  WATCHLIST_BROADCAST (64)",
        "0 NEGATIVE setups across 4-fold rolling OOS",
        "",
        "Indonesian Stock Market (BEI / IDX)",
        "Trend-Following  |  Long-Only  |  Swing Timeframe",
    ]
    for line in lines:
        pdf.cell(0, 7, line, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(20)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 6,
             f"Generated {datetime.now().strftime('%d %B %Y')}  |  "
             "Educational purpose only  |  Not investment advice",
             align="C", new_x="LMARGIN", new_y="NEXT")

    # ── TABLE OF CONTENTS ────────────────────────────────────────────────────
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(25, 80, 140)
    pdf.cell(0, 12, "Table of Contents", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    toc = [
        ("1", "Philosophy & Approach"),
        ("2", "The 15 Active Swing Setups"),
        ("3", "Signal Scoring & Confluence"),
        ("4", "Market Regime Detection"),
        ("5", "Risk Management"),
        ("6", "Per-Stock Trendiness & Adaptive Adjustments"),
        ("7", "Backtest Evidence"),
        ("8", "Known Limitations & Caveats"),
    ]
    for num, title in toc:
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(60, 60, 60)
        pdf.cell(10, 7, f"{num}.")
        pdf.set_text_color(25, 80, 140)
        pdf.cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(120, 120, 120)
    pdf.multi_cell(0, 5,
                   "Companion auto-generated backtest report: docs/backtest.md "
                   "(plus per-setup / per-stock charts in docs/backtest_charts/)."
                   )

    # ══════════════════════════════════════════════════════════════════════════
    # 1. PHILOSOPHY
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("1", "Philosophy & Approach")

    pdf.body(
        "Orion Alpha is a trend-following swing trading system for the "
        "Indonesian stock market (Bursa Efek Indonesia / IDX). Two universes "
        "are used: WATCHLIST_FLAT (62 stocks across 10 sectors) for the "
        "discovery commands (/scan, /regime, /today, /fascreen), and "
        "WATCHLIST_BROADCAST (64 bandar / momentum stocks) for the "
        "auto-broadcast every 15 minutes. Each scan identifies actionable "
        "setups with defined entry, stop-loss, and take-profit levels."
    )

    pdf.sub_title("Core Principles")
    principles = [
        "Trend-following bias: buy stocks in established uptrends or at the "
        "start of new ones. Counter-trend / reversal setups exist (Wyckoff-"
        "Spring, HL-Reversal, EMA200-Bounce) but are gated by hard "
        "requirements that prove trend re-engagement, not simply by oversold "
        "conditions.",
        "Swing timeframe: 5-60 day holding. Each detector publishes its own "
        "holding_days tuple; the backtest engine honors the upper bound as "
        "MAX_HOLD per position. Stage2-Breakout 90 days, Pullback-Uptrend "
        "15 days, Inside-Bar 10 days.",
        "Long-only: IDX has no retail short selling. 3 bearish detectors "
        "remain in code (Rejection-Downtrend, Breakdown-Volume, Reversal-"
        "Resistance) but are not in the dispatcher.",
        "15 active setups, 10 dormant. 6 setups dropped post-walkforward "
        "(Breakout-Volume, BB-Squeeze-Break, CupHandle, Flag-Continuation, "
        "Flat-Base, Supertrend-Flip) for persistent NEGATIVE / INSUFFICIENT "
        "verdicts. They remain in code for restore-ability.",
        "Per-setup quality thresholds. Each setup has its own minimum "
        "quality gate (PER_SETUP_MIN_Q) calibrated against walkforward "
        "data. Workhorse setups fire at quality >= 60; rare-but-high-edge "
        "setups (HTF, Pocket-Pivot, HL-Reversal, Stage2-Breakout) require "
        ">= 70-75 to filter for conviction.",
        "Checklist-based quality scoring: each setup has 6-11 binary "
        "checklist items. Quality = (passed / total) x 100. A small set of "
        "hard requirements per detector gates entry; soft items modulate "
        "quality only.",
        "Regime-aware: market regime (Bull / Bear / Sideways / Correction) "
        "modulates indicator weights, setup selection, and quality "
        "thresholds. Counter-trend setups inherit a -10 quality threshold "
        "relaxation when the host stock is in *_DOWNTREND.",
    ]
    for p in principles:
        pdf.bullet(p)

    pdf.ln(2)
    pdf.sub_title("Why 15 Setups (and Not Just One)?")
    pdf.body(
        "A single setup ('buy when RSI < 30') works in some conditions and "
        "fails in others. Running 15 detectors that span trend continuation, "
        "breakout, momentum shift, smart-money accumulation, and reversal "
        "proof lets the engine find opportunities across: strong trends "
        "(Pullback-Uptrend, Donchian-Break, Stage2-Breakout); post-"
        "consolidation expansions (VCP, Inside-Bar, High-Tight-Flag); "
        "direction changes (Golden-Cross, Weakness-Recovery, HL-Reversal); "
        "institutional support / accumulation (EMA200-Bounce, Accumulation-"
        "Zone, Pocket-Pivot); bandar manipulation reversals (Wyckoff-"
        "Spring); and multi-timeframe trend confirmation (Ichimoku-Break, "
        "52W-High-Break)."
    )

    # ══════════════════════════════════════════════════════════════════════════
    # 2. THE 15 ACTIVE SWING SETUPS
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("2", "The 15 Active Swing Setups")

    # ── Group A: Trend Continuation ──────────────────────────────────────────
    pdf.sub_title("Group A: Trend Continuation")

    _setup_block(pdf,
        "Pullback-Uptrend",
        "Weekly uptrend confirmed + daily EMA stack bullish + price has "
        "pulled back to EMA20 or nearest swing support. Classic 'buy the "
        "dip in an uptrend' entry. Runs in degraded mode when weekly MTF "
        "data is missing (pre-fix this setup silently never fired in "
        "backtest).",
        [("Weekly uptrend (price>EMA20 & MACD>=0) (degraded if MTF absent)",
          "MTF confirmation"),
         ("EMA stack bullish (20>50>100, price>EMA20)", "Trend structure"),
         ("Price above EMA200", "Long-term uptrend"),
         ("In pullback zone (<=1.2 ATR EMA20 or <=1.5 ATR support)",
          "Entry timing")],
        [("RSI 38-62", "Cooled, not overbought"),
         ("Volume healthy (<=2.5x, no panic dump)", ""),
         ("ADX >= 18", ""),
         ("IHSG regime not BEAR", "")],
        8, "5-15", 65)

    _setup_block(pdf,
        "Donchian-Break (Turtle System)",
        "Close above the 20-day (S1) or 55-day (S2) Donchian channel high. "
        "Classic Turtle trading breakout - the core trend-following setup.",
        [("Close > 20-day Donchian high", "Channel breakout"),
         ("Channel width >= 3%", "Filter false breakouts"),
         ("Volume >= 1.2x", "Confirmation"),
         ("Trend profile not STRONG_DOWNTREND/RANGE", "")],
        [("Close > 55-day Donchian high", "+5 quality bonus"),
         ("ADX >= 20", ""),
         ("Above EMA50", ""),
         ("IHSG not bear", ""),
         ("Weekly not bearish", "")],
        9, "15-45", 60,
        "SL: 10-day Donchian low (Turtle rule).")

    _setup_block(pdf,
        "Golden-Cross",
        "EMA20 crosses above EMA50 within last 5 bars. Trend initiation "
        "signal.",
        [("EMA20 crossed above EMA50 in last 5 bars", "Detected bar-by-bar"),
         ("Price > EMA20 > EMA50", "Cross confirmed")],
        [("MACD histogram > 0", ""),
         ("ADX >= 18", ""),
         ("Volume >= 1.0x", ""),
         ("IHSG not bear", ""),
         ("Weekly not bearish", ""),
         ("Above EMA200", "")],
        8, "10-25", 65)

    # ── Group B: Breakout ────────────────────────────────────────────────────
    pdf.add_page()
    pdf.sub_title("Group B: Breakout")

    _setup_block(pdf,
        "52W-High-Break",
        "Price breaks above the 252-bar (or available lookback) high. Pure "
        "momentum - price discovery zone with no overhead resistance.",
        [("Price >= N-bar high (up to 252)", ""),
         ("Volume >= 1.5x", "")],
        [("ADX >= 20", ""),
         ("Above EMA50", ""),
         ("Above EMA200", ""),
         ("RSI 45-82", "Momentum, not exhausted"),
         ("CMF > 0", ""),
         ("IHSG not bear", "")],
        8, "10-30", 65)

    _setup_block(pdf,
        "Inside-Bar-Break",
        "Yesterday's bar fully contained within the prior bar (mother). "
        "Today price breaks above the mother bar high. Precision entry "
        "with tight stop.",
        [("Inside bar pattern valid (bar[-2] inside bar[-3])", ""),
         ("Price >= mother bar high", ""),
         ("Above EMA50", "Trend filter")],
        [("Volume >= 1.3x", ""),
         ("ADX >= 18", ""),
         ("RSI <= 72", ""),
         ("IHSG not bear", "")],
        7, "3-10", 60,
        "SL: inside bar low. Target: mother bar range projected.")

    _setup_block(pdf,
        "VCP (Volatility Contraction Pattern)",
        "Minervini-style 3 contracting price ranges (depth shrinking), "
        "volume drying up, then breakout from the pivot high. High-"
        "conviction growth-stock setup.",
        [("3 contracting depth phases (last < 65% of first)", ""),
         ("Breakout from 10-bar pivot high", ""),
         ("Volume surge >= 1.5x at breakout", ""),
         ("Price > EMA50", "")],
        [("Volume drying during contraction (late <85% of early)", ""),
         ("Price > EMA200", "+5 quality bonus"),
         ("Last base <= 10% depth", "+5 bonus if tight"),
         ("ADX >= 18", ""),
         ("IHSG not bear", "")],
        9, "10-30", 65)

    pdf.add_page()

    _setup_block(pdf,
        "High-Tight-Flag (HTF) - tahap 3, post-walkforward v7",
        "Mark Minervini multi-bagger continuation pattern. Stock pumps >=70% "
        "in 4-8 weeks (rocket move), then consolidates tight (<=35% retrace) "
        "for 3-6 weeks with volume drying, then today's close breaks above "
        "the consolidation high. v9 relaxed Minervini's original 90% pump "
        "and 25% retrace thresholds for IDX context: bandar pumps run "
        "60-90% and consolidate wider because daily sigma is 5-8% vs US "
        "blue chip ~1-2%. Original strict thresholds produced zero trades "
        "across 4 walkforward folds.",
        [("Rocket move >= 70% in 4-8 weeks", ""),
         ("Consolidation <= 35% retrace, 3-6 weeks", ""),
         ("Today close > consolidation high", "Breakout trigger"),
         ("Above EMA200", "Long-term uptrend confirmed")],
        [("Volume drying during consolidation", ""),
         ("Volume surge >= 1.5x today", "(was hard-req pre-v9)"),
         ("ADX >= 20", ""),
         ("IHSG not bear", "")],
        8, "15-60", 70,
        "Min quality 70 (strict gate, rare but high edge). "
        "Target: measured move (0.5x pump height projected from breakout).")

    _setup_block(pdf,
        "Stage2-Breakout (Weinstein 30W SMA) - tahap 4, post-walkforward v9",
        "Stan Weinstein's classic Stage 1 -> Stage 2 transition. Price "
        "closes above 30-week SMA (~150 trading days) after a base period "
        "where the median weekly close was <= SMA. Validates the multi-"
        "month trend kickoff before momentum is widely recognized.",
        [("Today close > 30W SMA", "Stage 2 trigger"),
         ("Stage 1 base intact (60d median <= SMA x 1.02)",
          "Saham keluar dari base panjang"),
         ("Volume > 50d avg today", "Institutional confirmation"),
         ("Fresh break (<= 8% above SMA)", "Avoid late entry")],
        [("30W SMA flat or rising (slope >= 0)", ""),
         ("Above EMA50 (medium-term momentum)", ""),
         ("ADX >= 20", ""),
         ("IHSG not bear", "")],
        8, "20-90", 70,
        "SL: below 30W SMA (break ulang = invalidation).")

    # ── Group C: Momentum / Direction Change ─────────────────────────────────
    pdf.add_page()
    pdf.sub_title("Group C: Momentum / Direction Change")

    _setup_block(pdf,
        "EMA200-Bounce",
        "Price corrects to the EMA200 area and bounces. Institutional "
        "support level - the 200-day moving average acts as a floor.",
        [("Was above EMA200+5% within last 60 bars",
          "Not perma-below-200 stock"),
         ("Price within 2 ATR of EMA200", "Near the level"),
         ("Price >= EMA200 x 0.99", "Support holding")],
        [("EMA50 > EMA200", "Golden cross area"),
         ("RSI <= 52", "Correction happened"),
         ("Volume >= 1.0x", ""),
         ("Bullish reversal candle (hammer/engulfing)", ""),
         ("IHSG not bear", "")],
        8, "7-20", 60)

    _setup_block(pdf,
        "Ichimoku-Break",
        "Price breaks above the Kumo (Ichimoku cloud) with Tenkan > Kijun "
        "(TK cross bullish). Multi-layered trend confirmation.",
        [("Price above Kumo cloud", ""),
         ("Tenkan > Kijun (TK cross)", "")],
        [("MACD histogram > 0", ""),
         ("ADX >= 20", ""),
         ("Volume >= 1.0x", ""),
         ("Price > EMA50", ""),
         ("Weekly aligned (price >= EMA20)", ""),
         ("IHSG not bear", "")],
        8, "15-30", 60,
        "SL: below Kijun line.")

    _setup_block(pdf,
        "Weakness-Recovery",
        "Stock corrected >= 5% from 20-bar high, then EMA20 crosses above "
        "EMA50 within 7 bars (fresh golden cross). Double confirmation: "
        "support held + momentum turning. High-conviction.",
        [("Correction >= 5% from 20-bar high", "Meaningful pullback"),
         ("Fresh Golden Cross within 7 bars", "Momentum turning")],
        [("Price > EMA20 > EMA50 (confirmed cross)", ""),
         ("Above EMA100", "Not collapsed"),
         ("Volume exhaustion during decline (red vol < avg x 0.9)", ""),
         ("RSI 35-58", "Room to rise"),
         ("CMF > -0.1", ""),
         ("Above EMA200", ""),
         ("Weekly not strong bearish", ""),
         ("Volume uptick at cross >= 1.0x", ""),
         ("IHSG not bear", "")],
        11, "7-25", 65,
        "+5 if depth>=10%, +5 if cross<=2 bars. "
        "TP1=pre-weakness high. TP2=1.5x measured move.")

    # ── Group D: Reversal & Smart-Money Accumulation ─────────────────────────
    pdf.add_page()
    pdf.sub_title("Group D: Reversal & Smart-Money Accumulation")

    _setup_block(pdf,
        "Wyckoff-Spring - tahap 3, post-walkforward v7",
        "Bandar manipulation reversal common di IDX. A bar pierces support "
        "(testing retail stops), then closes back above on volume - proof "
        "that bandar absorbed the supply rather than just an oversold "
        "bounce. Distinct from the dormant Reversal-Support: Spring "
        "requires proof of fake-out (low broke support but reclaim happened "
        "on the same or next bar).",
        [("Spring detected: low pierced nearest support in last 3 bars", ""),
         ("Today close > support (reclaimed)", ""),
         ("Volume spike >= 1.5x at recovery", "Demand absorbing supply")],
        [("RSI <= 55", "Fresh from oversold"),
         ("MFI >= 30", "Money flow recovering"),
         ("Above EMA200 (uptrend major intact)",
          "Springs below E200 work but lower edge"),
         ("IHSG not bear", "")],
        7, "10-30", 65,
        "SL: lowest low in last 5 bars.")

    _setup_block(pdf,
        "HL-Reversal (Higher-Low Reversal) - tahap 3, post-walkforward v7",
        "First higher low after a series of lower lows in a downtrend, plus "
        "a mini-breakout above the most recent intervening peak. Catches "
        "the LATE_DOWNTREND -> EARLY_UPTREND transition before an EMA50 "
        "golden cross would even fire.",
        [("Higher-Low formed (trough3 > trough2)", ""),
         ("Mini breakout (close > most recent peak)", ""),
         ("Volume >= 1.2x on breakout", "")],
        [("Lower-Low history (trough2 < trough1)", "Confirms prior downtrend"),
         ("Prior downtrend confirmed (close < EMA50 within 30 bars)", ""),
         ("RSI 35-60", "Fresh bounce, not overbought"),
         ("MACD histogram improving (> -0.5)", ""),
         ("IHSG not bear", "")],
        8, "10-30", 70,
        "Min quality 70 (counter-trend - strict default until edge proves). "
        "SL: below the higher-low itself (defines invalidation).")

    pdf.add_page()

    _setup_block(pdf,
        "Pocket-Pivot - tahap 4, post-walkforward v9",
        "Gil Morales / Chris Kacher institutional accumulation signal. "
        "While the stock is consolidating above EMA50, today's volume "
        "exceeds the maximum volume of the previous 10 down-bars and "
        "exceeds the 50-day average - signature that institutions are "
        "stepping in before any obvious resistance break. Earlier signal "
        "than Donchian-Break or 52W-High.",
        [("Above EMA50", "Uptrend confirmed"),
         ("Up bar today (close > prev close)", ""),
         ("Today vol > MAX of last 10 prior down-bar vols",
          "Pocket-pivot signature"),
         ("Today vol > 50d avg", "Institutional participation")],
        [("Tight consolidation (range <= 6 ATR over 10 bars)", ""),
         ("Strong close (in upper 40% of bar)", ""),
         ("Above EMA20", ""),
         ("ADX >= 18", ""),
         ("IHSG not bear", "")],
        9, "10-25", 75,
        "Min quality 75 (bumped 65->75 in v11 - lower gate stole "
        "~50% of VCP trades with marginal edge). SL: 10-bar low.")

    _setup_block(pdf,
        "Accumulation-Zone",
        "Sideways price action above EMA50 with rising OBV and positive "
        "CMF. Smart money accumulating before a breakout. Pre-breakout "
        "entry.",
        [("Above EMA50", "Trend filter"),
         ("ADX <= 25", "Sideways"),
         ("CMF > 0.05", "Institutional inflow")],
        [("MFI 30-65", ""),
         ("Price near EMA20 (within 1 ATR)", ""),
         ("RSI <= 60", ""),
         ("OBV rising over 10 bars", ""),
         ("IHSG not bear", "")],
        8, "7-20", 65,
        "Target: nearest resistance or 2.5 ATR.")

    # ── Group E: Dormant Detectors ───────────────────────────────────────────
    pdf.add_page()
    pdf.sub_title("Group E: Dormant Detectors (in code, NOT in dispatcher)")

    pdf.body(
        "These detectors live in core/swing_setups.py but are not wired "
        "into the active dispatcher list. They are kept for future restore-"
        "ability and as reference implementations."
    )

    w_dorm = [50, 140]
    pdf.table_row(["Detector", "Reason for dormancy"], w_dorm,
                  bold=True, fill=True)
    pdf.table_row(["Reversal-Support",
                   "Replaced by Wyckoff-Spring (requires proof of fake-out + "
                   "reclaim, not just oversold-at-support)"],
                  w_dorm)
    pdf.table_row(["Rejection-Downtrend (bear)",
                   "IDX has no retail short-selling"], w_dorm)
    pdf.table_row(["Breakdown-Volume (bear)",
                   "IDX has no retail short-selling"], w_dorm)
    pdf.table_row(["Reversal-Resistance (bear)",
                   "IDX has no retail short-selling"], w_dorm)
    pdf.table_row(["Flat-Base",
                   "Dropped tahap 2: only 1 trade fired across 1,000+ "
                   "walkforward sample (too rare on IDX)"],
                  w_dorm)
    pdf.table_row(["Flag-Continuation",
                   "Dropped tahap 2: pattern too short for swing IDX, "
                   "NEGATIVE expectancy across 4 iterations"],
                  w_dorm)
    pdf.table_row(["Supertrend-Flip",
                   "Dropped tahap 2: whipsaw on bandar volatile, "
                   "NEGATIVE 5 walkforward iterations"],
                  w_dorm)
    pdf.table_row(["Breakout-Volume",
                   "Dropped tahap 4-bonus: confirmed dead across 5 "
                   "walkforward iterations"],
                  w_dorm)
    pdf.table_row(["BB-Squeeze-Break",
                   "Dropped tahap 5: 4 trades NEGATIVE -2.88 expectancy "
                   "in v12, persistent across runs"],
                  w_dorm)
    pdf.table_row(["CupHandle",
                   "Dropped tahap 5: 2 trades NEGATIVE -3.44 in v12, "
                   "previously +5.26 on only 3 trades (not significant)"],
                  w_dorm)

    pdf.ln(2)
    pdf.body(
        "All thresholds remain in PER_SETUP_MIN_Q so future restore "
        "requires only one line change in the dispatcher list."
    )

    # ══════════════════════════════════════════════════════════════════════════
    # 3. CONFLUENCE
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("3", "Signal Scoring & Confluence")

    pdf.sub_title("12-Point Confluence Checklist")
    pdf.body(
        "The confluence score counts how many of 12 independent indicators "
        "agree on a bullish stance (0-12):"
    )

    w_conf = [8, 65, 117]
    checks = [
        ("1", "RSI < 50", "Oversold zone (room to rise)"),
        ("2", "MACD Hist > 0", "Momentum bullish"),
        ("3", "Price > EMA200", "Major uptrend"),
        ("4", "Price > EMA50", "Medium-term uptrend"),
        ("5", "Supertrend BULL", "Trend direction = bullish"),
        ("6", "PSAR bullish", "Parabolic SAR below price"),
        ("7", "CMF > 0", "Money inflow (Chaikin Money Flow)"),
        ("8", "OBV confirms", "OBV > OBV EMA20"),
        ("9", "ADX > 20", "Trending market"),
        ("10", "StochRSI K > D", "Stochastic RSI cross bullish"),
        ("11", "Above Ichimoku cloud", "Price above Senkou Span A & B"),
        ("12", "Tenkan > Kijun", "Ichimoku TK cross bullish"),
    ]
    pdf.table_row(["#", "Check", "Meaning"], w_conf, bold=True, fill=True)
    for c in checks:
        pdf.table_row(c, w_conf)

    pdf.ln(3)
    pdf.sub_title("Signal Labels")
    pdf.body(
        "Labels are derived from swing setup quality score, not from the "
        "confluence count directly. The confluence count is reported "
        "alongside the label as supporting context."
    )
    w_lbl = [50, 75, 65]
    pdf.table_row(["Label", "Condition", "Note"], w_lbl, bold=True, fill=True)
    pdf.table_row(["STRONG BUY", "Quality >= 80", "High-conviction setup"],
                  w_lbl)
    pdf.table_row(["BUY",
                   "Quality >= PER_SETUP_MIN_Q (60-75)",
                   "Per-setup gate (-10 if counter-trend)"],
                  w_lbl)
    pdf.table_row(["NETRAL", "No setup or below threshold", "No edge"], w_lbl)
    pdf.table_row(["SELL", "Bearish quality >= 60",
                   "Disabled in live (long-only)"], w_lbl)
    pdf.table_row(["STRONG SELL", "Bearish quality >= 80",
                   "Disabled in live (long-only)"], w_lbl)

    # ══════════════════════════════════════════════════════════════════════════
    # 4. MARKET REGIME
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("4", "Market Regime Detection")

    pdf.body(
        "The system detects the IHSG (Jakarta Composite Index) regime and "
        "adjusts indicator weights accordingly."
    )

    w_reg = [40, 95, 55]
    pdf.table_row(["Regime", "Conditions", "Weight Shift"], w_reg,
                  bold=True, fill=True)
    pdf.table_row(["BULL", ">EMA200, >EMA50, ADX>20, +DI>-DI",
                   "Trend wt up, osc down"], w_reg)
    pdf.table_row(["BEAR", "<EMA200, <EMA50, ADX>20, -DI>+DI",
                   "Trend wt max, osc down"], w_reg)
    pdf.table_row(["KOREKSI", ">EMA200, <EMA50",
                   "Default weights"], w_reg)
    pdf.table_row(["SIDEWAYS", "ADX < 20",
                   "Osc wt up, trend down"], w_reg)

    pdf.ln(3)
    pdf.sub_title("Adaptive Weight Examples")

    w_aw = [30, 25, 25, 25, 25]
    pdf.table_row(["Indicator", "Default", "Bull", "Sideways", "Bear"],
                  w_aw, bold=True, fill=True, size=8)
    rows = [
        ("EMA", "0.16", "0.20", "0.08", "0.20"),
        ("MACD", "0.12", "0.14", "0.10", "0.14"),
        ("RSI", "0.12", "0.08", "0.16", "0.08"),
        ("Supertrend", "0.09", "0.11", "0.05", "0.12"),
        ("BB", "0.08", "0.06", "0.12", "0.05"),
        ("Stochastic", "0.04", "0.03", "0.08", "0.03"),
    ]
    for r in rows:
        pdf.table_row(r, w_aw, size=8)

    pdf.ln(3)
    pdf.sub_title("EIDO Leading Indicator")
    pdf.body(
        "EIDO (iShares MSCI Indonesia ETF, NYSE) closes at ~04:00 WIB. "
        "Overnight movement can signal next-day IHSG direction. Flags "
        "generated for: overnight move >= +/-1.5%, and divergence between "
        "IHSG regime and EIDO trend. Informational only."
    )

    pdf.sub_title("IHSG Regime in Backtest (post v6 fidelity fix)")
    pdf.body(
        "The backtest engine loads data/backtest_snapshots/IHSG.pkl once "
        "and returns a per-bar regime label that mirrors production "
        "core.market.get_market_regime() logic. Pre-fix the backtest "
        "passed regime='UNKNOWN' and any 'BEAR not in regime' checklist "
        "passed trivially - inflating measured win rates by 1-2 percentage "
        "points across the universe."
    )

    # ══════════════════════════════════════════════════════════════════════════
    # 5. RISK MANAGEMENT
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("5", "Risk Management")

    pdf.sub_title("Stop-Loss Placement (Per-Setup)")
    w_sl = [45, 145]
    pdf.table_row(["Setup", "SL Method"], w_sl, bold=True, fill=True)
    sl_rows = [
        ("Pullback-Uptrend",   "Swing low - 0.5 ATR or Entry - 1.5 ATR (tighter)"),
        ("Donchian-Break",     "10-day Donchian low - 0.3 ATR (Turtle rule)"),
        ("Golden-Cross",       "Below EMA50 - 0.5 ATR"),
        ("52W-High-Break",     "Below pre-breakout swing low - 0.3 ATR"),
        ("Inside-Bar-Break",   "Below inside bar low - 0.2 ATR"),
        ("VCP",                "Below last contraction low - 0.2 ATR"),
        ("High-Tight-Flag",    "Below consolidation low"),
        ("Stage2-Breakout",    "Below 30W SMA (break ulang = invalidation)"),
        ("EMA200-Bounce",      "Below swing low in EMA200 area - 0.3 ATR"),
        ("Ichimoku-Break",     "Below Kijun line - 0.5 ATR"),
        ("Weakness-Recovery",  "Below 20-bar weakness low - 0.3 ATR"),
        ("Wyckoff-Spring",     "Lowest low in last 5 bars"),
        ("HL-Reversal",        "Below the higher-low itself (defines invalidation)"),
        ("Pocket-Pivot",       "10-bar low"),
        ("Accumulation-Zone",  "Below accumulation zone low - 0.3 ATR"),
    ]
    for r in sl_rows:
        pdf.table_row(r, w_sl)

    pdf.ln(3)
    pdf.sub_title("SL Safety Cap & Defensive Guards")
    pdf.bullet(
        "SL distance is capped at the tighter of 2.5 x ATR from entry, or "
        "6% of entry price. Configurable via owner preferences "
        "(sl_max_atr_mult, sl_max_pct)."
    )
    pdf.bullet(
        "SL must be < entry for bullish. If a detector returns invalid "
        "swing_lo (>= entry due to bar arithmetic edge case), SL falls "
        "back to entry - 1.5 x ATR."
    )
    pdf.bullet(
        "TP2 must be > TP1. If swing_hi produces TP2 just barely above "
        "TP1 (or below), TP2 falls back to 2.5 R."
    )
    pdf.bullet(
        "Display layer computes SL/TP percentages relative to entry zone "
        "midpoint (not current price). Pre-v2.6 the display measured from "
        "current price and overstated risk."
    )

    pdf.ln(2)
    pdf.sub_title("3-Phase Chandelier Trailing Stop (Backtest)")
    pdf.body(
        "Pre-v12 the trail used a hard breakeven at TP1 and a hard TP1-lock "
        "at TP2; setups that pumped 30%+ then pulled back exited at entry "
        "/ TP1, missing the tail of the trend. The chandelier upgrade gives "
        "the trade room while still ratcheting the SL up."
    )

    w_ts = [25, 60, 105]
    pdf.table_row(["Phase", "Trigger", "SL moves to"], w_ts,
                  bold=True, fill=True)
    pdf.table_row(["1", "Entry -> TP1 hit",
                   "Original SL (no change)"], w_ts)
    pdf.table_row(["2", "TP1 hit (high >= TP1)",
                   "max(entry, running_high - 3 x ATR) - never below entry"],
                  w_ts)
    pdf.table_row(["3", "TP2 hit (high >= TP2)",
                   "max(TP1, running_high - 2 x ATR) - tighter chandelier"],
                  w_ts)

    pdf.ln(2)
    pdf.body(
        "running_high is tracked from the entry bar and ratchets up only. "
        "SL is recalculated every bar using the current bar's ATR (not "
        "the entry-bar ATR), so the chandelier responds to volatility "
        "changes during the trade. Phase 2/3 exit outcome is win if "
        "exit_price >= entry, otherwise loss (fixes the pre-v12 assumption "
        "that any phase 2+ exit was a 'win')."
    )

    pdf.sub_title("Per-Setup MAX_HOLD")
    pdf.body(
        "The backtest engine respects each setup's holding_days[1] upper "
        "bound as its per-position MAX_HOLD. Stage2-Breakout (90 days) and "
        "Pullback-Uptrend (15 days) get very different time budgets, which "
        "the old single-MAX_HOLD model could not represent. Global "
        "fallback if the detector does not supply holding_days: 22 / 30 / "
        "44 bars for 1y / 2y / 3y backtest periods."
    )

    pdf.sub_title("Position Sizing")
    pdf.body(
        "Default: Rp 50M capital, 1% risk per trade = Rp 500K risk amount. "
        "Shares = risk_amount / (entry - SL), rounded to 100-share lots "
        "(IDX standard). Max position: 20% of capital."
    )

    # ══════════════════════════════════════════════════════════════════════════
    # 6. TRENDINESS
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("6", "Per-Stock Trendiness & Adaptive Adjustments")

    pdf.body(
        "Not all stocks trend equally. The system computes a trendiness "
        "score (0-100) for each stock using 6-month historical data."
    )

    pdf.sub_title("Trendiness Score (0-100)")
    pdf.body(
        "Composed of two signals:\n"
        "1) Kaufman Efficiency Ratio (60% weight): net_move / total_path "
        "over 126 bars. Score = efficiency x 250 (capped 100).\n"
        "2) Avg Trend Episode Length (40% weight): count EMA20/EMA50 "
        "crossover transitions, divide lookback by episodes. "
        "Score = avg_length x 3 (capped 100)."
    )

    w_ti = [30, 30, 130]
    pdf.table_row(["Score", "Label", "Effect"], w_ti, bold=True, fill=True)
    pdf.table_row([">= 70", "TRENDY", "+5 quality boost"], w_ti)
    pdf.table_row(["35-69", "MIXED", "No adjustment"], w_ti)
    pdf.table_row(["< 30", "CHOPPY",
                   "-10 penalty; skip most trend-following setups"], w_ti)

    pdf.ln(3)
    pdf.sub_title("Dispatcher Adjustments")
    pdf.bullet(
        "CHOPPY stocks: skip Donchian-Break, Golden-Cross, Ichimoku-Break, "
        "52W-High-Break, Inside-Bar-Break, VCP. Only Weakness-Recovery and "
        "Pullback-Uptrend survive (reversal can still happen in choppy "
        "stocks). Note: the legacy CHOPPY skip-list still references "
        "dropped detectors (Breakout-Volume, BB-Squeeze, Flat-Base, Flag, "
        "Supertrend-Flip) but they no longer fire from the dispatcher."
    )
    pdf.bullet(
        "Holding days override: if avg historical trend episode >= 5 bars, "
        "holding_days = (0.4x avg, 1.2x avg)."
    )
    pdf.bullet(
        "Counter-trend threshold: if stock trend state contains 'DOWNTREND', "
        "the per-setup minimum quality threshold is lowered by 10 (allowing "
        "setups with quality 50-65 to fire when otherwise gated at 60-75)."
    )

    pdf.ln(2)
    pdf.sub_title("Chandelier Trailing Stop (State-Adaptive, Live Engine)")
    pdf.body(
        "Separate from the backtest 3-phase trail in Section 5: this is "
        "the live signal engine's state-adaptive trail."
    )

    w_ch = [40, 32, 32, 32, 54]
    pdf.table_row(["Trend State", "Conserv.", "Normal", "Aggress.", "Note"],
                  w_ch, bold=True, fill=True, size=8)
    pdf.table_row(["STRONG_UPTREND", "HH-3.5ATR", "HH-3.0ATR", "HH-2.5ATR",
                   "Loose: ride the trend"], w_ch, size=8)
    pdf.table_row(["EARLY_UPTREND", "HH-3.0ATR", "HH-2.5ATR", "HH-2.0ATR",
                   "Medium"], w_ch, size=8)
    pdf.table_row(["LATE_UPTREND", "HH-2.0ATR", "HH-1.5ATR", "HH-1.2ATR",
                   "Tight: lock profits"], w_ch, size=8)
    pdf.table_row(["Default/RANGE", "HH-2.5ATR", "HH-2.0ATR", "HH-1.5ATR",
                   "Standard"], w_ch, size=8)

    # ══════════════════════════════════════════════════════════════════════════
    # 7. BACKTEST EVIDENCE
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("7", "Backtest Evidence")

    pdf.info_box(
        "Engine version & data refresh:",
        "v9 (post tahap-5 cleanup) - 15 active setup detectors, 3-phase "
        "chandelier trail (3-ATR / 2-ATR), per-setup MAX_HOLD, weekly MTF "
        "+ IHSG regime simulation, defensive SL/TP guards. Last refresh "
        "2026-05-11. See companion auto-generated report docs/backtest.md "
        "for full per-stock breakdowns + charts."
    )

    # ── 7.1 Two universes ───────────────────────────────────────────────────
    pdf.sub_title("7.1 Two Universes - WATCHLIST_FLAT vs WATCHLIST_BROADCAST")

    w_uni = [42, 18, 50, 80]
    pdf.table_row(["Universe", "Stocks", "Used for", "Profile"], w_uni,
                  bold=True, fill=True, size=8)
    pdf.table_row(["WATCHLIST_FLAT", "62",
                   "/scan, /regime, /today, EOD digest, news, regime detect",
                   "Mixed: blue chips (BBCA, BMRI, TLKM) + sector reps"],
                  w_uni, size=8)
    pdf.table_row(["WATCHLIST_BROADCAST", "64",
                   "Auto-broadcast 15-min only",
                   "Bandar / momentum, sigma 3-7%, turnover >=Rp 10B/d"],
                  w_uni, size=8)

    pdf.ln(2)
    pdf.body(
        "The setup engine performs consistently across both universes but "
        "extracts slightly more edge from the bandar profile (BROADCAST). "
        "Bandar-style patterns - Wyckoff-Spring, Pocket-Pivot, High-Tight-"
        "Flag - are tuned for volatile-but-trending stocks that exhibit "
        "institutional manipulation patterns. Free auto-broadcast switched "
        "to BROADCAST for ~2x higher signal density without lowering "
        "quality threshold; discovery commands keep FLAT because beginners "
        "look for BBCA there."
    )

    # ── 7.2 Aggregate plain backtest ────────────────────────────────────────
    pdf.ln(2)
    pdf.sub_title("7.2 Aggregate Plain Backtest (3y)")

    w_agg = [50, 60, 80]
    pdf.table_row(["Metric", "WATCHLIST_FLAT", "WATCHLIST_BROADCAST"],
                  w_agg, bold=True, fill=True)
    pdf.table_row(["Stocks active", "61", "64"], w_agg)
    pdf.table_row(["Total trades (3y)", "1,603", "1,637"], w_agg)
    pdf.table_row(["Overall win rate", "52.8%", "54.1%"], w_agg)
    pdf.table_row(["NEGATIVE setups", "0", "0"], w_agg)

    pdf.ln(2)
    pdf.body(
        "Both universes produce zero NEGATIVE-verdict setups under v9 - "
        "the walkforward cleanup of the deprecated 6 setups (Breakout-"
        "Volume, BB-Squeeze, CupHandle, Flag-Continuation, Flat-Base, "
        "Supertrend-Flip) successfully removed negative-expectancy noise "
        "without sacrificing positive-expectancy edge."
    )

    # ── 7.3 Per-setup plain backtest ────────────────────────────────────────
    pdf.add_page()
    pdf.sub_title("7.3 Per-Setup Plain Backtest (3y) - FLAT vs BROADCAST")

    w_bt = [32, 14, 16, 16, 14, 14, 16, 16, 14, 14]
    pdf.table_row(
        ["Setup",
         "F.N", "F.WR%", "F.Exp%", "F.PF",
         "B.N", "B.WR%", "B.Exp%", "B.PF", ""],
        w_bt, bold=True, fill=True, size=7)
    bt_data = [
        ("Pullback-Upt",     "421", "54.9", "+5.60",  "3.69",
                             "466", "51.3", "+5.96",  "3.27", ""),
        ("EMA200-Bounce",    "306", "51.3", "+6.27",  "3.99",
                             "301", "55.8", "+10.42", "5.51", ""),
        ("Pocket-Pivot",     "228", "49.6", "+1.40",  "1.49",
                             "249", "52.6", "+3.92",  "2.16", ""),
        ("Ichimoku-Break",   "120", "60.0", "+6.29",  "4.86",
                             "114", "61.4", "+8.18",  "5.05", ""),
        ("Wyckoff-Spring",   "116", "46.6", "+4.98",  "4.36",
                             "112", "43.8", "+6.09",  "4.08", ""),
        ("Accumul-Zone",     "102", "59.8", "+6.05",  "5.21",
                             "74",  "66.2", "+8.82",  "6.30", ""),
        ("Inside-Bar-Brk",   "81",  "54.3", "+3.64",  "2.67",
                             "87",  "56.3", "+6.99",  "3.64", ""),
        ("Stage2-Breakout",  "77",  "57.1", "+3.09",  "2.99",
                             "52",  "63.5", "+5.01",  "4.18", ""),
        ("VCP",              "64",  "43.8", "+2.20",  "1.98",
                             "79",  "57.0", "+4.68",  "3.23", ""),
        ("Donchian-Break",   "21",  "71.4", "+7.76",  "4.84",
                             "28",  "53.6", "+5.04",  "2.77", ""),
        ("Golden-Cross",     "21",  "42.9", "+1.72",  "1.72",
                             "24",  "45.8", "+12.59", "5.72", ""),
        ("52W-High-Brk",     "16",  "43.8", "+4.79",  "2.47",
                             "29",  "55.2", "+8.94",  "4.51", ""),
        ("HL-Reversal",      "15",  "33.3", "+6.48",  "8.34",
                             "9",   "66.7", "+19.62", "65.7", ""),
        ("Weakness-Recov",   "9",   "44.4", "+2.98",  "4.29",
                             "3",   "33.3", "+5.59",  "11.81",""),
        ("High-Tight-Flag",  "6",   "50.0", "+30.43", "8.54",
                             "10",  "40.0", "+15.49", "3.98", ""),
    ]
    for d in bt_data:
        pdf.table_row(d, w_bt, size=7)

    pdf.ln(1)
    pdf.set_font("Helvetica", "I", 7)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 4, "F = WATCHLIST_FLAT, B = WATCHLIST_BROADCAST",
             new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.sub_sub_title("Key Takeaways")
    pdf.bullet(
        "Workhorse trio: Pullback-Uptrend (~440 trades / universe), "
        "EMA200-Bounce (~300), and Pocket-Pivot (~240) account for the bulk "
        "of signal volume. All three positive across both universes."
    )
    pdf.bullet(
        "EMA200-Bounce remains the highest-edge workhorse: 55.8% WR / "
        "+10.42% expectancy on BROADCAST, PF 5.51. Stable enough to treat "
        "as the production baseline."
    )
    pdf.bullet(
        "Bandar-pattern setups extract more edge from BROADCAST: Wyckoff-"
        "Spring fires nearly identical trade count on both universes but "
        "with cleaner expectancy on BROADCAST (+6.09 vs +4.98); Pocket-Pivot "
        "nearly doubles its expectancy (+3.92 vs +1.40) on the bandar "
        "universe it was designed for."
    )
    pdf.bullet(
        "High-Tight-Flag and HL-Reversal are high-edge / low-frequency. "
        "N is small (<= 16) but expectancy is very strong when they fire. "
        "Treat as opportunistic 'when it fires, take it' rather than as "
        "primary signal sources."
    )
    pdf.bullet(
        "Donchian and Golden-Cross have universe-dependent profiles. "
        "Donchian on FLAT runs 71% WR / +7.76% (blue chips break out "
        "cleaner); Golden-Cross on BROADCAST runs +12.59% expectancy "
        "because the bandar names produce larger wins after cross."
    )

    # ── 7.4 Walkforward verdicts ────────────────────────────────────────────
    pdf.add_page()
    pdf.sub_title("7.4 Walkforward Verdicts (Rolling OOS, 4 folds x 6mo)")

    pdf.body(
        "Rolling out-of-sample test: slide a 6-month test window forward "
        "in 6-month increments after a 12-month warmup. Each fold's test "
        "window is disjoint; trade entries strictly filtered to inside the "
        "fold window (no warmup-buffer leak across folds). Note: this is "
        "rolling OOS, not classical walk-forward (no train -> select pass)."
    )

    pdf.sub_sub_title("Verdict Definitions")
    pdf.bullet(
        "CONSISTENT: positive expectancy AND std-dev(per-fold expectancy) "
        "< |mean expectancy|. Reproducible edge."
    )
    pdf.bullet(
        "VOLATILE: positive expectancy overall, but high fold-to-fold "
        "variance."
    )
    pdf.bullet("NEGATIVE: aggregate expectancy <= 0 across folds.")
    pdf.bullet("INSUFFICIENT: appeared in fewer than 2 folds.")

    pdf.ln(2)
    pdf.sub_sub_title("WATCHLIST_FLAT (4 folds, ~1,500 OOS trades)")

    w_wf = [38, 16, 16, 18, 16, 14, 36]
    pdf.table_row(
        ["Setup", "N", "WR%", "Exp%", "PF", "WR+/-", "Verdict"],
        w_wf, bold=True, fill=True, size=7.5)
    wf_flat = [
        ("Pullback-Uptrend",  "374", "55.9", "+5.67",  "3.75", "6.3",  "CONSISTENT"),
        ("EMA200-Bounce",     "285", "55.8", "+6.09",  "4.11", "11.9", "CONSISTENT"),
        ("Pocket-Pivot",      "208", "48.1", "+0.81",  "1.28", "13.0", "VOLATILE"),
        ("Wyckoff-Spring",    "130", "54.6", "+5.34",  "5.39", "11.8", "CONSISTENT"),
        ("Ichimoku-Break",    "104", "55.8", "+5.90",  "4.39", "15.6", "CONSISTENT"),
        ("Accumulation-Zone", "103", "60.2", "+4.89",  "4.46", "10.7", "CONSISTENT"),
        ("Inside-Bar-Break",  "78",  "57.7", "+3.81",  "2.83", "3.9",  "VOLATILE"),
        ("Stage2-Breakout",   "62",  "58.1", "+4.02",  "3.50", "5.4",  "CONSISTENT"),
        ("VCP",               "59",  "42.4", "+3.88",  "2.89", "10.1", "VOLATILE"),
        ("Golden-Cross",      "34",  "61.8", "+6.04",  "5.47", "4.2",  "CONSISTENT"),
        ("Donchian-Break",    "20",  "70.0", "+7.35",  "5.04", "23.6", "VOLATILE"),
        ("52W-High-Break",    "15",  "46.7", "+2.61",  "1.86", "43.5", "VOLATILE"),
        ("HL-Reversal",       "13",  "46.2", "+4.59",  "6.71", "14.5", "CONSISTENT"),
        ("Weakness-Recov",    "9",   "44.4", "+2.90",  "4.28", "28.9", "VOLATILE"),
        ("High-Tight-Flag",   "5",   "80.0", "+42.13", "22.97","28.9", "VOLATILE"),
    ]
    for d in wf_flat:
        pdf.table_row(d, w_wf, size=7.5)

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(0, 100, 0)
    pdf.cell(0, 6, "Result: 8 CONSISTENT, 7 VOLATILE, 0 NEGATIVE.",
             new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.sub_sub_title("WATCHLIST_BROADCAST (4 folds, ~1,400 OOS trades)")

    pdf.table_row(
        ["Setup", "N", "WR%", "Exp%", "PF", "WR+/-", "Verdict"],
        w_wf, bold=True, fill=True, size=7.5)
    wf_bcast = [
        ("Pullback-Uptrend",  "409", "51.8", "+5.70",  "3.25", "6.2",  "CONSISTENT"),
        ("EMA200-Bounce",     "247", "59.5", "+8.64",  "5.22", "10.2", "CONSISTENT"),
        ("Pocket-Pivot",      "196", "52.6", "+2.63",  "1.81", "4.8",  "CONSISTENT"),
        ("Ichimoku-Break",    "105", "56.2", "+7.19",  "4.41", "20.2", "CONSISTENT"),
        ("Wyckoff-Spring",    "86",  "48.8", "+6.52",  "4.93", "17.8", "CONSISTENT"),
        ("Inside-Bar-Break",  "76",  "51.3", "+4.42",  "2.51", "17.5", "VOLATILE"),
        ("Accumulation-Zone", "66",  "65.2", "+7.34",  "5.28", "14.1", "CONSISTENT"),
        ("VCP",               "66",  "53.0", "+4.96",  "3.28", "13.2", "CONSISTENT"),
        ("Stage2-Breakout",   "40",  "62.5", "+5.05",  "3.72", "20.2", "VOLATILE"),
        ("Golden-Cross",      "27",  "63.0", "+8.33",  "7.99", "4.6",  "CONSISTENT"),
        ("52W-High-Break",    "24",  "54.2", "+7.80",  "3.90", "37.6", "VOLATILE"),
        ("Donchian-Break",    "24",  "66.7", "+6.97",  "4.00", "14.9", "VOLATILE"),
        ("High-Tight-Flag",   "10",  "50.0", "+18.18", "5.72", "40.8", "VOLATILE"),
        ("HL-Reversal",       "5",   "100.0","+15.07", "999",  "0.0",  "CONSISTENT"),
        ("Weakness-Recov",    "3",   "33.3", "+5.59",  "11.81","57.7", "VOLATILE"),
    ]
    for d in wf_bcast:
        pdf.table_row(d, w_wf, size=7.5)

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(0, 100, 0)
    pdf.cell(0, 6, "Result: 9 CONSISTENT, 6 VOLATILE, 0 NEGATIVE.",
             new_x="LMARGIN", new_y="NEXT")

    # ── 7.5 Walk-forward conclusions ────────────────────────────────────────
    pdf.add_page()
    pdf.sub_title("7.5 Walkforward Conclusions")

    pdf.bullet(
        "Zero NEGATIVE verdicts in either universe. Engine v9's walkforward "
        "cleanup successfully removed every persistently-negative setup "
        "(Breakout-Volume, BB-Squeeze, CupHandle, Flag-Continuation, "
        "Flat-Base, Supertrend-Flip) without losing positive-expectancy "
        "edge from the survivors. This was the primary engineering goal of "
        "tahap 2-5."
    )
    pdf.bullet(
        "Pullback-Uptrend now actually fires. Pre-fix the backtest never "
        "simulated weekly multi-timeframe data, so the wk_up hard "
        "requirement was unsatisfiable and the setup silently never fired "
        "despite being in the dispatcher. Adding the degraded-mode "
        "fallback + proper weekly resample brings the flagship trend-"
        "continuation setup into validation as the highest-volume signal "
        "source on both universes."
    )
    pdf.bullet(
        "EMA200-Bounce is the single most stable signal source. ~265 "
        "trades, 55-60% WR, +6-8% expectancy, low fold variance on both "
        "universes. Production should treat as baseline expectation; "
        "everything else is supplementary."
    )
    pdf.bullet(
        "The new tahap 3+4 setups (Wyckoff-Spring, Pocket-Pivot, HL-"
        "Reversal, HTF, Stage2-Breakout) all cleared CONSISTENT or "
        "VOLATILE-positive on at least one universe. None landed in "
        "NEGATIVE. HTF and HL-Reversal are low-N but high expectancy when "
        "they fire - useful as opportunistic adders."
    )
    pdf.bullet(
        "Plain backtest WR (52.8% FLAT, 54.1% BROADCAST) and walkforward "
        "WR match closely. Earlier engine versions showed a 2-3 percentage-"
        "point gap which is a common in-sample-artifact sign. Current "
        "consistency supports the conclusion that the edge is real."
    )
    pdf.bullet(
        "Headline: system trades on asymmetric payoff (avg win 3-5x avg "
        "loss across most setups), not high win rate. Live experience "
        "feels like ~50% accuracy with the few winners producing the bulk "
        "of returns. Textbook trend-following profile."
    )

    pdf.ln(3)
    pdf.info_box(
        "Companion report:",
        "For the auto-generated full report (per-stock tables, return "
        "distribution charts, top/bottom lists across both universes), see "
        "docs/backtest.md - re-generate via "
        "`python scripts/generate_backtest_md.py` after any engine change."
    )

    # ══════════════════════════════════════════════════════════════════════════
    # 8. LIMITATIONS
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    pdf.section_title("8", "Known Limitations & Caveats")

    pdf.sub_title("Data Limitations")
    pdf.bullet("Delayed data (~15 min): yfinance free tier. Real fills differ.")
    pdf.bullet("No real-time order book: no bid-ask spread, no market depth.")
    pdf.bullet("No intraday data for daily setups: gaps and spikes not captured.")

    pdf.ln(2)
    pdf.sub_title("Backtest Limitations")
    pdf.bullet(
        "Survivorship bias: both universes contain stocks that exist today. "
        "Delisted stocks from 2023-2026 are not included."
    )
    pdf.bullet(
        "Per-stock, not portfolio-level: no correlation, max concurrent "
        "positions, or capital allocation modeling."
    )
    pdf.bullet(
        "No slippage modeling: fills assumed at computed entry / SL / TP."
    )
    pdf.bullet(
        "Flat fee assumption: 0.15% buy + 0.15% sell used in /portfolio "
        "P&L but NOT in backtest. Backtest numbers are gross."
    )
    pdf.bullet(
        "Recent IPOs partially excluded from walkforward: stocks without "
        "enough warmup data (CDIA, FORE, RATU) are skipped from per-fold "
        "verdicts but appear in plain backtest."
    )
    pdf.bullet(
        "3-year window = one IDX cycle: 2023-2026 conditions (post-COVID "
        "recovery, commodity boom, EBT narrative) may not repeat."
    )

    pdf.ln(2)
    pdf.sub_title("Statistical Limitations")
    pdf.bullet(
        "Walk-forward covers 3 years (4 folds). While more robust than a "
        "single train/test split, 4 OOS periods is still small."
    )
    pdf.bullet(
        "Low-N setups remain underpowered: HTF (5-10 trades), HL-Reversal "
        "(5-13), Weakness-Recovery (3-9), 52W-High-Break (15-24) fire too "
        "rarely for tight statistical confidence intervals."
    )
    pdf.bullet(
        "Quality score is ordinal, not predictive. Equal-weighted binary "
        "checklist items within each detector."
    )

    pdf.ln(2)
    pdf.sub_title("System Design Limitations")
    pdf.bullet(
        "No correlation between setups. If BBCA triggers Pullback-Uptrend "
        "and BMRI triggers EMA200-Bounce on the same day, no check whether "
        "they are correlated (both banking, same macro exposure)."
    )
    pdf.bullet(
        "Regime detection lag. The market regime uses EMA200/EMA50 of "
        "IHSG, which are lagging indicators. Regime changes are detected "
        "after they have already occurred."
    )
    pdf.bullet(
        "CHOPPY skip-list legacy entries. The dispatcher's CHOPPY skip-"
        "list still references dropped detectors (Breakout-Volume, BB-"
        "Squeeze, Flat-Base, Flag-Continuation, Supertrend-Flip) - "
        "harmless because they no longer fire, but cleanup pending."
    )

    pdf.ln(2)
    pdf.sub_title("What This System Is Good At")
    pdf.bullet("Systematic scanning of 60+ stocks for actionable setups")
    pdf.bullet("Defined entry/exit levels with position sizing")
    pdf.bullet("Diverse setup detection across market conditions")
    pdf.bullet("Honest quality scoring (not every signal is BUY)")
    pdf.bullet(
        "Per-setup MAX_HOLD that respects the natural time horizon of each "
        "pattern (Stage2 90d != Inside-Bar 10d)"
    )
    pdf.bullet(
        "Chandelier trailing that gives winners breathing room while "
        "ratcheting SL up"
    )

    pdf.ln(2)
    pdf.sub_title("What This System Is NOT")
    pdf.bullet("A high-frequency trading system")
    pdf.bullet("A guaranteed profit machine")
    pdf.bullet("A replacement for fundamental analysis and due diligence")
    pdf.bullet(
        "Tested on a sufficiently long sample to claim multi-cycle "
        "statistical robustness (3 years != a full IDX bull/bear cycle)"
    )

    pdf.ln(6)
    pdf.info_box(
        "Bottom Line:",
        "Engine v9 walkforward validation: 8/15 setups CONSISTENT on FLAT, "
        "9/15 CONSISTENT on BROADCAST, 0 NEGATIVE on either universe. Edge "
        "is real but driven by asymmetric payoff (avg win 3-5x avg loss), "
        "not high WR."
    )

    # ── OUTPUT ───────────────────────────────────────────────────────────────
    output = "docs/strategy.pdf"
    pdf.output(output)
    print(f"PDF generated: {output}")
    print(f"Total pages: {pdf.page_no()}")


if __name__ == "__main__":
    build_pdf()
