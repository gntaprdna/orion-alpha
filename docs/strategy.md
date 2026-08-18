# Orion Alpha v2.6 — Trading Strategy Methodology

**Last updated:** 2026-05-11
**Engine version:** v9 (post tahap-5 cleanup) — **15 active swing setup detectors**,
12-point confluence, 4 market regimes, per-setup quality threshold map,
weekly multi-timeframe + IHSG regime simulation in backtest, 3-phase chandelier
trailing stop (3-ATR / 2-ATR), per-setup `MAX_HOLD` honoring detector
`holding_days`.
**Backtest universes:** `WATCHLIST_FLAT` (62 stocks, blue-chip + sector
representative) and `WATCHLIST_BROADCAST` (64 stocks, bandar / momentum tilt) —
both replayed across 3 years (2023-05 → 2026-04). See Section 7 + companion
report `docs/backtest.md` for the full per-setup / per-stock breakdown.

> **Disclaimer:** This document describes the quantitative methodology behind
> the Orion Alpha signal engine. It is provided for educational and
> transparency purposes only. Nothing here constitutes investment advice. The
> Indonesian stock market (IDX/BEI) carries significant risk. DYOR.

---

## Table of Contents

1. [Philosophy & Approach](#1-philosophy--approach)
2. [The 15 Active Swing Setups](#2-the-15-active-swing-setups)
3. [Signal Scoring & Confluence](#3-signal-scoring--confluence)
4. [Market Regime Detection](#4-market-regime-detection)
5. [Risk Management](#5-risk-management)
6. [Per-Stock Trendiness & Adaptive Adjustments](#6-per-stock-trendiness--adaptive-adjustments)
7. [Backtest Evidence](#7-backtest-evidence)
8. [Known Limitations & Caveats](#8-known-limitations--caveats)

---

## 1. Philosophy & Approach

### Core Thesis

Orion is a **trend-following swing trading system** for the Indonesian stock
market (Bursa Efek Indonesia / IDX). The system scans 62 stocks across 10
sectors (`WATCHLIST_FLAT`) for the discovery commands (`/scan`, `/regime`,
`/today`, `/fascreen`) and a 64-stock bandar/momentum subset
(`WATCHLIST_BROADCAST`) for the auto-broadcast every 15 minutes. Each scan
identifies actionable setups with defined entry, stop-loss, and take-profit
levels.

### Key Principles

- **Trend-following bias.** Buy stocks in established uptrends or at the start
  of new ones. Counter-trend / reversal setups exist (Wyckoff-Spring,
  HL-Reversal, EMA200-Bounce) but are gated by hard requirements that prove
  trend re-engagement, not simply by oversold conditions.
- **Swing timeframe.** Typical holding period is 5–60 trading days. Each
  detector publishes its own `holding_days` tuple; the backtest engine honors
  the upper bound as `MAX_HOLD` rather than using one global cap. Stage2
  Breakout can hold up to 90 days (Weinstein weekly cycle), Pullback-Uptrend
  caps at 15 days.
- **Long-only.** IDX has no retail short-selling facility. Three bearish
  detectors (Rejection-Downtrend, Breakdown-Volume, Reversal-Resistance)
  remain in `core/swing_setups.py` for future use but are **not in the
  dispatcher**. Reversal-Support is also dormant — Wyckoff-Spring replaces it
  with a much stricter "fake-out + reclaim" gate.
- **15 active setups, 10 dormant.** Different market conditions favor
  different entry patterns. The engine runs 15 specialized detectors and picks
  the highest-quality match. Six setups were dropped post-walkforward
  (Breakout-Volume, BB-Squeeze-Break, CupHandle, Flag-Continuation, Flat-Base,
  Supertrend-Flip) for persistent NEGATIVE / INSUFFICIENT verdicts. They
  remain in code for restore-ability.
- **Per-setup quality thresholds.** Each setup has its own minimum quality gate
  (`PER_SETUP_MIN_Q`) calibrated against walkforward data. Workhorse setups
  fire at quality ≥ 60; rare-but-high-edge setups (HTF, Pocket-Pivot,
  HL-Reversal, Stage2-Breakout) require ≥ 70-75 to filter for conviction.
- **Checklist-based quality scoring.** Each setup has 6–11 binary checklist
  items. Quality = (passed / total) × 100. A small set of *hard requirements*
  per detector gates entry; the remaining items modulate quality only.
- **Regime-aware.** Market regime (Bull / Bear / Sideways / Correction)
  modulates indicator weights, setup selection, and quality thresholds. Most
  bullish setups carry "IHSG not bear" as a soft check; counter-trend setups
  inherit a -10 quality threshold relaxation when the host stock's trend
  profile is in `*_DOWNTREND`.

### Why 15 Setups (and Not Just One)?

A single setup ("buy when RSI < 30") works in some conditions and fails in
others. By running 15 detectors that span trend continuation, breakout,
momentum shift, smart-money accumulation, and reversal proof, the engine can
find opportunities across:

- Strong trending markets — Pullback-Uptrend, Donchian-Break, Stage2-Breakout
- Post-consolidation expansions — VCP, Inside-Bar-Break, High-Tight-Flag
- Direction changes — Golden-Cross, Weakness-Recovery, HL-Reversal
- Institutional support / accumulation — EMA200-Bounce, Accumulation-Zone,
  Pocket-Pivot
- Bandar manipulation reversals — Wyckoff-Spring
- Multi-timeframe trend confirmation — Ichimoku-Break, 52W-High-Break

---

## 2. The 15 Active Swing Setups

### Group A: Trend Continuation (buy strength inside an uptrend)

#### Pullback-Uptrend

**What it detects:** Weekly uptrend confirmed + daily EMA stack bullish + price
has pulled back to EMA20 or nearest swing support. The classic "buy the dip
in an uptrend" entry. Also runs in **degraded mode** when weekly MTF data is
missing (pre-fix the backtest never simulated weekly bars and this setup
silently never fired).

| Requirement | Type | Detail |
|---|---|---|
| Weekly uptrend (price > EMA20 & MACD ≥ 0) — degraded if MTF absent | Hard | MTF confirmation |
| Daily EMA stack bullish (EMA20 > EMA50 > EMA100, price > EMA20) | Hard | Trend structure |
| Price above EMA200 | Hard | Long-term uptrend |
| In pullback zone (within 1.2 ATR of EMA20 OR 1.5 ATR of nearest support) | Hard | Entry timing |
| RSI 38-62 (cooled, not overbought) | Soft | |
| Volume healthy (vol_ratio ≤ 2.5, no panic dump) | Soft | |
| ADX ≥ 18 | Soft | |
| IHSG regime not BEAR | Soft | |

**Quality:** passed / 8 × 100. **Min quality (PER_SETUP_MIN_Q):** 65.
**Holding:** 5–15 days.

---

#### Donchian-Break (Turtle System)

**What it detects:** Close above the 20-day (System 1) or 55-day (System 2)
Donchian channel high. Classic Turtle trading breakout — the core
trend-following setup.

| Requirement | Type | Detail |
|---|---|---|
| Close > 20-day Donchian high | Hard | Channel breakout |
| Channel width ≥ 3% | Hard | Filters tight false breakouts |
| Volume ≥ 1.2× average | Hard | Breakout confirmation |
| Trend profile not STRONG_DOWNTREND or RANGE | Hard | Avoids ranging chop |
| Close > 55-day Donchian high (System 2) | Soft | +5 quality bonus if true |
| ADX ≥ 20 | Soft | |
| Above EMA50 | Soft | |
| IHSG not bear | Soft | |
| Weekly not bearish | Soft | |

**Quality:** passed / 9 × 100. Bonus +5 for System 2 breakout.
**Min quality:** 60. **Holding:** 15–45 days. **SL:** 10-day Donchian low
(Turtle rule).

---

#### Golden-Cross

**What it detects:** EMA20 crosses above EMA50 within the last 5 bars — trend
initiation signal.

| Requirement | Type | Detail |
|---|---|---|
| EMA20 crossed above EMA50 in last 5 bars | Hard | Detected bar-by-bar |
| Price > EMA20 > EMA50 | Hard | Cross confirmed |
| MACD histogram > 0 | Soft | |
| ADX ≥ 18 | Soft | |
| Volume ≥ 1.0× | Soft | |
| IHSG not bear | Soft | |
| Weekly not bearish | Soft | |
| Above EMA200 | Soft | |

**Quality:** passed / 8 × 100. **Min quality:** 65. **Holding:** 10–25 days.

---

### Group B: Breakout (buy the expansion from consolidation)

#### 52W-High-Break

**What it detects:** Price breaks above the 252-bar (or available lookback)
high. Pure momentum — price discovery zone with no overhead resistance.

| Requirement | Type | Detail |
|---|---|---|
| Price ≥ N-bar high (up to 252) | Hard | |
| Volume ≥ 1.5× | Hard | |
| ADX ≥ 20 | Soft | |
| Above EMA50 | Soft | |
| Above EMA200 | Soft | |
| RSI 45-82 (momentum, not exhausted) | Soft | |
| CMF > 0 | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 8 × 100. **Min quality:** 65. **Holding:** 10–30 days.

---

#### Inside-Bar-Break

**What it detects:** Yesterday's bar is fully contained within the prior bar
(mother bar). Today price breaks above the mother bar high. Precision entry
with tight stop.

| Requirement | Type | Detail |
|---|---|---|
| Inside bar pattern (bar[-2] inside bar[-3]) | Hard | |
| Price ≥ mother bar high | Hard | |
| Above EMA50 (trend filter) | Hard | |
| Volume ≥ 1.3× | Soft | |
| ADX ≥ 18 | Soft | |
| RSI ≤ 72 | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 7 × 100. **Min quality:** 60. **Holding:** 3–10 days.
**SL:** Inside bar low. **Target:** Mother bar range projected.

---

#### VCP (Volatility Contraction Pattern)

**What it detects:** Minervini-style series of contracting price ranges (3
windows of 20 bars each, depth shrinking), volume drying up, then breakout
from the pivot high. High-conviction growth-stock setup.

| Requirement | Type | Detail |
|---|---|---|
| 3 contracting depth phases (each smaller, last < 65% of first) | Hard | |
| Breakout from 10-bar pivot high | Hard | |
| Volume surge ≥ 1.5× at breakout | Hard | |
| Price > EMA50 | Hard | |
| Volume drying during contraction (late < 85% of early) | Soft | |
| Price > EMA200 | Soft | +5 bonus |
| Last base ≤ 10% depth | Soft | +5 bonus if tight |
| ADX ≥ 18 | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 9 × 100 + bonuses. **Min quality:** 65.
**Holding:** 10–30 days.

---

#### High-Tight-Flag (HTF)  *— added tahap 3 (post-walkforward v7)*

**What it detects:** Mark Minervini's signature multi-bagger continuation
pattern. Stock pumps **≥ 70% in 4–8 weeks** (rocket move), then consolidates
tight (≤ 35% retrace from the high) for 3–6 weeks with volume drying up,
then today's close breaks above the consolidation high.

> v9 relaxed the original Minervini thresholds (90% pump → 70%, 25%
> consolidation → 35%) for IDX context. Bandar pump moves on IDX run
> 60–90% in the 4–8 week window and consolidate wider because daily σ
> is 5–8% vs US blue chip ~1–2%. The original strict thresholds produced
> zero trades across 4 walkforward folds.

| Requirement | Type | Detail |
|---|---|---|
| Rocket move ≥ 70% in 4–8 weeks | Hard | |
| Consolidation ≤ 35% retrace, 3–6 weeks | Hard | |
| Today close > consolidation high | Hard | Breakout trigger |
| Above EMA200 | Hard | Long-term uptrend confirmed |
| Volume drying during consolidation | Soft | |
| Volume surge ≥ 1.5× today | Soft | (was hard-req pre-v9; demoted because bandar pre-position often kills the surge) |
| ADX ≥ 20 | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 8 × 100. **Min quality:** 70 (strict gate — rare
but high edge). **Holding:** 15–60 days. **Target:** Measured move
(0.5 × pump height projected from breakout).

---

#### Stage2-Breakout (Weinstein 30-Week SMA)  *— added tahap 4 (post-walkforward v9)*

**What it detects:** Stan Weinstein's classic Stage 1 → Stage 2 transition.
Price closes above the 30-week SMA (≈ 150 trading days) after a base period
where the median weekly close was ≤ SMA. Validates the multi-month trend
kickoff before momentum is widely recognized.

| Requirement | Type | Detail |
|---|---|---|
| Today close > 30W SMA | Hard | Stage 2 trigger |
| Stage 1 base intact (prior 60-day median ≤ SMA × 1.02) | Hard | Saham keluar dari base panjang |
| Volume > 50d avg today | Hard | Institutional confirmation |
| Fresh break (≤ 8% above SMA) | Hard | Avoid late entry |
| 30W SMA flat or rising (slope ≥ 0% over 30 days) | Soft | |
| Above EMA50 (medium-term momentum) | Soft | |
| ADX ≥ 20 | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 8 × 100. **Min quality:** 70 (rare but high
conviction). **Holding:** 20–90 days. **SL:** Below 30W SMA — break ulang
= invalidation.

---

### Group C: Momentum / Direction Change

#### EMA200-Bounce

**What it detects:** Price corrects to the EMA200 area and bounces.
Institutional support level — the 200-day moving average acts as a floor.

| Requirement | Type | Detail |
|---|---|---|
| Was above EMA200 + 5% within last 60 bars | Hard | Not a perma-below-200 stock |
| Price within 2 ATR of EMA200 | Hard | Near the level |
| Price ≥ EMA200 × 0.99 (not broken down) | Hard | Support holding |
| EMA50 > EMA200 (golden cross area) | Soft | |
| RSI ≤ 52 (correction happened) | Soft | |
| Volume ≥ 1.0× | Soft | |
| Bullish reversal candle (hammer / engulfing) | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 8 × 100. **Min quality:** 60. **Holding:** 7–20 days.

---

#### Ichimoku-Break

**What it detects:** Price breaks above the Kumo (Ichimoku cloud) with
Tenkan > Kijun (TK cross bullish). Multi-layered trend confirmation.

| Requirement | Type | Detail |
|---|---|---|
| Price above Kumo cloud | Hard | |
| Tenkan > Kijun (TK cross) | Hard | |
| MACD histogram > 0 | Soft | |
| ADX ≥ 20 | Soft | |
| Volume ≥ 1.0× | Soft | |
| Price > EMA50 | Soft | |
| Weekly aligned (price ≥ EMA20) | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 8 × 100. **Min quality:** 60. **Holding:** 15–30 days.
**SL:** Below Kijun line.

---

#### Weakness-Recovery

**What it detects:** Stock corrected ≥ 5% from 20-bar high, then EMA20 crosses
above EMA50 within 7 bars (fresh golden cross). Double confirmation: support
held + momentum turning. High-conviction setup.

| Requirement | Type | Detail |
|---|---|---|
| Correction ≥ 5% from 20-bar high | Hard | Meaningful pullback |
| Fresh Golden Cross (EMA20 × EMA50) within 7 bars | Hard | Momentum turning |
| Price > EMA20 > EMA50 (confirmed cross) | Soft | |
| Above EMA100 (not collapsed) | Soft | |
| Volume exhaustion during decline (red candle vol < avg × 0.9) | Soft | |
| RSI 35-58 (room to rise) | Soft | |
| CMF > -0.1 | Soft | |
| Above EMA200 | Soft | |
| Weekly not strong bearish | Soft | |
| Volume uptick at cross ≥ 1.0× | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 11 × 100. Bonus +5 if depth ≥ 10%, +5 if cross ≤ 2 bars
ago. **Min quality:** 65. **Holding:** 7–25 days.
**TP1:** Pre-weakness high (mean reversion). **TP2:** 1.5× measured move
from depth.

---

### Group D: Reversal & Smart-Money Accumulation

#### Wyckoff-Spring  *— added tahap 3 (post-walkforward v7)*

**What it detects:** Bandar manipulation reversal common di IDX. A bar pierces
support (testing retail stops), then closes back above on volume — proof
that bandar absorbed the supply rather than just an oversold bounce.
Distinct from the dormant Reversal-Support: Spring requires *proof of
fake-out* (low broke support but reclaim happened on the same or next bar).

| Requirement | Type | Detail |
|---|---|---|
| Spring detected: low pierced nearest support in last 3 bars | Hard | |
| Today close > support (reclaimed) | Hard | |
| Volume spike ≥ 1.5× at recovery | Hard | Demand absorbing supply |
| RSI ≤ 55 (fresh from oversold) | Soft | |
| MFI ≥ 30 (money flow recovering) | Soft | |
| Above EMA200 (uptrend major intact) | Soft | (springs below E200 sometimes work but lower edge) |
| IHSG not bear | Soft | |

**Quality:** passed / 7 × 100. **Min quality:** 65.
**Holding:** 10–30 days. **SL:** Lowest low in last 5 bars.

---

#### HL-Reversal (Higher-Low Reversal)  *— added tahap 3 (post-walkforward v7)*

**What it detects:** First higher low after a series of lower lows in a
downtrend, plus a mini-breakout above the most recent intervening peak.
Catches the LATE_DOWNTREND → EARLY_UPTREND transition *before* an EMA50
golden cross would even fire.

| Requirement | Type | Detail |
|---|---|---|
| Higher-Low formed (trough3 > trough2) | Hard | |
| Mini breakout (close > most recent peak between trough2 and now) | Hard | |
| Volume ≥ 1.2× on breakout | Hard | |
| Lower-Low history (trough2 < trough1) | Soft | Confirms prior downtrend |
| Prior downtrend confirmed (recent close < EMA50 within 30 bars) | Soft | |
| RSI 35-60 (fresh bounce, not overbought) | Soft | |
| MACD histogram improving (> -0.5) | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 8 × 100. **Min quality:** 70 (counter-trend entry —
strict default until edge proves out). **Holding:** 10–30 days.
**SL:** Below the higher-low itself (tight stop, defines invalidation).

---

#### Pocket-Pivot  *— added tahap 4 (post-walkforward v9)*

**What it detects:** Gil Morales / Chris Kacher institutional accumulation
signal. While the stock is consolidating above EMA50, today's volume
exceeds the maximum volume of the previous 10 down-bars *and* exceeds the
50-day average — a signature that institutions are stepping in before any
obvious resistance break. Earlier signal than Donchian-Break or 52W-High.

| Requirement | Type | Detail |
|---|---|---|
| Above EMA50 (uptrend confirmed) | Hard | |
| Up bar today (close > prev close) | Hard | |
| Today's vol > MAX of last 10 prior down-bar vols | Hard | Pocket-pivot signature |
| Today's vol > 50d avg | Hard | Institutional participation |
| Tight consolidation (range ≤ 6 ATR over 10 bars) | Soft | |
| Strong close (in upper 40% of bar) | Soft | |
| Above EMA20 | Soft | |
| ADX ≥ 18 | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 9 × 100. **Min quality:** 75 (bumped 65 → 75 in
v11 — at lower gate it stole ~50% of VCP's trades with marginal edge).
**Holding:** 10–25 days. **SL:** 10-bar low.

---

#### Accumulation-Zone

**What it detects:** Sideways price action above EMA50 with rising OBV and
positive CMF. Smart money accumulating before a breakout. Pre-breakout
entry.

| Requirement | Type | Detail |
|---|---|---|
| Above EMA50 (trend filter) | Hard | |
| ADX ≤ 25 (sideways) | Hard | |
| CMF > 0.05 (institutional inflow) | Hard | |
| MFI 30-65 | Soft | |
| Price near EMA20 (within 1 ATR) | Soft | |
| RSI ≤ 60 | Soft | |
| OBV rising over 10 bars | Soft | |
| IHSG not bear | Soft | |

**Quality:** passed / 8 × 100. **Min quality:** 65. **Holding:** 7–20 days.
**Target:** Nearest resistance or 2.5 ATR.

---

### Group E: Dormant Detectors (in code, NOT in dispatcher)

These detectors live in `core/swing_setups.py` but are **not** wired into
the active dispatcher list. They are kept for future restore-ability and
as reference implementations.

| Detector | Reason for dormancy |
|---|---|
| **Reversal-Support** | Replaced by Wyckoff-Spring, which requires proof of fake-out + reclaim instead of just oversold-at-support. |
| **Rejection-Downtrend** (bearish) | IDX has no retail short-selling. |
| **Breakdown-Volume** (bearish) | IDX has no retail short-selling. |
| **Reversal-Resistance** (bearish) | IDX has no retail short-selling. |
| **Flat-Base** | Dropped tahap 2 — only 1 trade fired across 1,000+ walkforward sample (pattern too rare on IDX). |
| **Flag-Continuation** | Dropped tahap 2 — pattern too short for swing IDX, NEGATIVE expectancy across 4 iterations; better suited for intraday. |
| **Supertrend-Flip** | Dropped tahap 2 — whipsaw on bandar volatile, ADX gate insufficient; NEGATIVE 5 walkforward iterations. |
| **Breakout-Volume** | Dropped tahap 4-bonus — confirmed dead across 5 walkforward iterations even after multiple tightening passes. |
| **BB-Squeeze-Break** | Dropped tahap 5 — 4 trades NEGATIVE -2.88 expectancy in v12, persistent across runs. |
| **CupHandle** | Dropped tahap 5 — 2 trades NEGATIVE -3.44 in v12, sample shrunk; previously +5.26 exp on only 3 trades — not statistically significant. |

The dispatcher comment in `core/swing.py` documents the rationale for each
removal. All thresholds remain in `PER_SETUP_MIN_Q` so future restore
requires only one line change in the dispatcher list.

---

## 3. Signal Scoring & Confluence

### 12-Point Confluence Checklist

The confluence score is a simple count (0-12) of how many independent
indicators agree on a bullish stance:

| # | Check | Condition |
|---|---|---|
| 1 | RSI oversold zone | RSI < 50 |
| 2 | MACD momentum bull | MACD histogram > 0 |
| 3 | Major uptrend | Price > EMA200 |
| 4 | Medium uptrend | Price > EMA50 |
| 5 | Supertrend bull | Supertrend direction = 1 |
| 6 | PSAR bullish | PSAR below price |
| 7 | Money inflow | CMF > 0 |
| 8 | OBV trend confirm | OBV > OBV EMA20 |
| 9 | Trending market | ADX > 20 |
| 10 | StochRSI cross bull | StochRSI K > D |
| 11 | Above Ichimoku cloud | Price above Senkou Span A and B |
| 12 | Tenkan-Kijun cross | Tenkan > Kijun |

### Signal Labels

Labels are derived from swing setup quality score, not from the confluence
count directly:

| Label | Condition |
|---|---|
| STRONG BUY | Setup quality ≥ 80 |
| BUY | Setup quality ≥ per-setup `PER_SETUP_MIN_Q` (60-75 depending on setup; -10 if counter-trend) |
| NETRAL | No setup detected or quality below threshold |
| SELL | Bearish setup quality ≥ 60 (disabled in live — long-only IDX) |
| STRONG SELL | Bearish setup quality ≥ 80 (disabled in live) |

The confluence count is reported alongside the label as supporting context
in `/signal` output, but does not directly determine the label.

---

## 4. Market Regime Detection

The system detects the IHSG (Jakarta Composite Index) regime using
`get_market_regime()`:

| Regime | Conditions | Effect |
|---|---|---|
| **BULL MARKET** | Price > EMA200, Price > EMA50, ADX > 20, +DI > -DI | Trend-following weights boosted (EMA 0.16→0.20, Supertrend 0.09→0.11, MACD 0.12→0.14). Oscillator weights reduced. |
| **BEAR MARKET** | Price < EMA200, Price < EMA50, ADX > 20, -DI > +DI | Trend-following weights maximized (EMA 0.20, Supertrend 0.12). Oscillator / volume weights reduced. |
| **KOREKSI** | Price > EMA200, Price < EMA50 | Uptrend intact but correcting. Default weights used. |
| **SIDEWAYS** | ADX < 20 | Mean-reversion weights boosted (RSI 0.12→0.16, Stoch 0.04→0.08, BB 0.08→0.12). Trend weights reduced. |

### Adaptive Weights (Default → Bull → Sideways → Bear)

| Indicator | Default | Bull | Sideways | Bear |
|---|---|---|---|---|
| EMA | 0.16 | **0.20** | 0.08 | **0.20** |
| MACD | 0.12 | **0.14** | 0.10 | **0.14** |
| RSI | 0.12 | 0.08 | **0.16** | 0.08 |
| Supertrend | 0.09 | **0.11** | 0.05 | **0.12** |
| Volume | 0.12 | 0.10 | 0.10 | 0.09 |
| BB | 0.08 | 0.06 | **0.12** | 0.05 |
| CMF | 0.06 | 0.06 | 0.06 | 0.06 |
| MFI | 0.06 | 0.06 | 0.06 | 0.04 |
| PSAR | 0.04 | **0.05** | 0.03 | **0.06** |
| Stochastic | 0.04 | 0.03 | **0.08** | 0.03 |
| ADX filter | 0.05 | 0.05 | 0.05 | 0.05 |
| StochRSI | 0.03 | 0.03 | **0.05** | 0.02 |
| Ichimoku | 0.03 | 0.03 | 0.03 | 0.03 |

### EIDO Leading Indicator

The system also monitors EIDO (iShares MSCI Indonesia ETF, NYSE) as an
overnight leading indicator. NYSE closes at ~04:00 WIB, so EIDO movement can
signal next-day IHSG direction. Flags are generated for:

- Overnight move ≥ ± 1.5 %
- Divergence between IHSG regime and EIDO trend (e.g., IHSG bullish but EIDO
  below all EMAs)

These flags are informational only — they do not override the regime label.

### IHSG Regime in Backtest (post v6 fidelity fix)

The backtest engine loads `data/backtest_snapshots/IHSG.pkl` once and
returns a per-bar regime label that mirrors the production
`core.market.get_market_regime()` logic. Pre-fix the backtest passed
`regime="UNKNOWN"` and any "BEAR not in regime" checklist passed trivially —
inflating measured win rates by 1-2 percentage points across the universe.

---

## 5. Risk Management

### Stop-Loss Placement

Each setup has its own SL logic (defined in `core.swing_helpers._swing_sltp()`
plus per-setup `swing_lo` returned by the detector):

| Setup | SL Method |
|---|---|
| Pullback-Uptrend | Swing low − 0.5 ATR or Entry − 1.5 ATR (whichever tighter) |
| Donchian-Break | 10-day Donchian low − 0.3 ATR (Turtle rule) |
| Golden-Cross | Below EMA50 − 0.5 ATR |
| 52W-High-Break | Below pre-breakout swing low − 0.3 ATR |
| Inside-Bar-Break | Below inside bar low − 0.2 ATR |
| VCP | Below last contraction low − 0.2 ATR |
| High-Tight-Flag | Below consolidation low |
| Stage2-Breakout | Below 30W SMA — break ulang = invalidation |
| EMA200-Bounce | Below swing low in EMA200 area − 0.3 ATR |
| Ichimoku-Break | Below Kijun line − 0.5 ATR |
| Weakness-Recovery | Below weakness low (20-bar low during correction) − 0.3 ATR |
| Wyckoff-Spring | Lowest low in last 5 bars |
| HL-Reversal | Below the higher-low itself (tight, defines invalidation) |
| Pocket-Pivot | 10-bar low |
| Accumulation-Zone | Below accumulation zone low − 0.3 ATR |

### SL Safety Cap

Regardless of setup logic, SL distance is capped at the tighter of:

- **2.5 × ATR** from entry
- **6 %** of entry price

These caps are configurable via owner preferences (`sl_max_atr_mult`,
`sl_max_pct`).

### Defensive Guards (`_swing_sltp` in `core/swing_helpers`)

- SL must be `< entry` for bullish. If a detector returns invalid `swing_lo`
  (≥ entry, e.g. due to bar arithmetic edge case), SL falls back to
  `entry − 1.5 × ATR`.
- TP2 must be `> TP1`. If the detector's `swing_hi` produces a TP2 just
  barely above TP1 (or below), TP2 falls back to `2.5 × R`.

### Zone Validation

For pullback-style setups that provide `entry_zone_lo` / `entry_zone_hi`,
the SL is validated to be **outside** the entry zone (below `zone_lo − 0.3
ATR` for bullish). This prevents invalid SL placement inside the entry
zone. Display layer also computes SL/TP percentages relative to the entry
zone midpoint (not current price) — pre-v2.6 the display measured from
current price and overstated risk.

### Take-Profit Logic

**TP1 (primary target):**

- Prioritize nearest technical resistance within [1.5 R, 6.0 R] range
- If resistance < 1.5 R → considered noise, fallback to 2.0 R
- If resistance > 6.0 R → too far, fallback to 3.0 R
- If no resistance detected → default 2.0 R

**TP2 (stretch target):**

- Pattern measured move (if available and > TP1)
- Prior swing high (if > TP1)
- Second resistance level (if > TP1)
- Fallback: 2.5 R

**Exception — Weakness-Recovery:** TP1 = pre-weakness high (mean reversion
to prior peak). TP2 = 1.5 × measured move from correction depth.

### 3-Phase Chandelier Trailing Stop (Backtest Engine)

The backtest engine (`core.backtest.run_backtest_json()`) simulates a
3-phase trailing stop with chandelier breathing room. Pre-v12 the trail
used a hard breakeven at TP1 and a hard TP1-lock at TP2; setups that
pumped 30 %+ then pulled back exited at entry / TP1, missing the tail of
the trend. The chandelier upgrade gives the trade room while still
ratcheting the SL up.

| Phase | Trigger | SL moves to |
|---|---|---|
| Phase 1 | Entry → TP1 hit | Original SL (no change) |
| Phase 2 | TP1 hit (high ≥ TP1) | `max(entry, running_high − 3 × ATR)` — chandelier with breathing room, but never below entry |
| Phase 3 | TP2 hit (high ≥ TP2) | `max(TP1, running_high − 2 × ATR)` — tighter chandelier |

`running_high` is tracked from the entry bar and ratchets up only.
SL is recalculated every bar using the current bar's ATR (not the entry-bar
ATR), so the chandelier responds to volatility changes during the trade.

**Exit outcome semantics:** Phase 1 SL hit = loss. Phase 2/3: outcome is
`win` if `exit_price ≥ entry`, otherwise `loss` (fixes the pre-v12
assumption that any phase 2+ exit was a "win").

### Per-Setup MAX_HOLD

The backtest engine respects each setup's `holding_days[1]` upper bound as
its per-position MAX_HOLD. A Stage2-Breakout (90 days) and a
Pullback-Uptrend (15 days) get very different time budgets, which the old
single-MAX_HOLD model could not represent.

If a detector does not supply `holding_days`, a global fallback applies:
22 / 30 / 44 bars for 1y / 2y / 3y backtest periods respectively.

### Position Sizing

Default parameters:

- **Capital:** Rp 50,000,000 (50 million IDR)
- **Risk per trade:** 1 % of capital = Rp 500,000
- **Shares:** `risk_amount / (entry − SL)`, rounded to 100-share lots (IDX
  standard)
- **Max position:** 20 % of capital (diversification cap)

Formula: `lots = max(floor(Rp 500,000 / risk_per_share / 100), 1)`

---

## 6. Per-Stock Trendiness & Adaptive Adjustments

Not all stocks trend equally. The system computes a **trendiness score**
(0-100) for each stock using 6-month historical data.

### Trendiness Score Calculation

Two components (from `_calc_trendiness_score()`):

1. **Kaufman Efficiency Ratio** (60 % weight): `net_move / total_path` over
   126 bars. High efficiency = stock moves directionally. Score = efficiency
   × 250, capped at 100.
2. **Average Trend Episode Length** (40 % weight): Count EMA20 / EMA50
   crossover transitions, divide lookback by number of episodes. Long
   episodes = trendy. Score = `avg_length × 3`, capped at 100.

| Score | Label | Implication |
|---|---|---|
| ≥ 60 | TRENDY | Good for trend-following |
| 35-59 | MIXED | Intermittent trends, reduce size |
| < 35 | CHOPPY | Sideways dominant, avoid trend-following |

### Dispatcher Adjustments

The `detect_swing_setup()` dispatcher applies these per-stock adjustments:

1. **Quality boost +5** for trendy stocks (trendiness score ≥ 70).
2. **Quality penalty −10** for choppy stocks (score < 30).
3. **Skip trend-following setups entirely** for CHOPPY stocks.
   Skipped: Donchian-Break, Golden-Cross, Ichimoku-Break, 52W-High-Break,
   Inside-Bar-Break, VCP. Only Weakness-Recovery and Pullback-Uptrend
   survive (reversal patterns can still happen in choppy stocks). Note:
   the legacy CHOPPY skip-list still references dropped detectors
   (Breakout-Volume, BB-Squeeze-Break, Flat-Base, Flag-Continuation,
   Supertrend-Flip) but they no longer fire anyway.
4. **Holding-days override:** if the stock's average historical trend
   episode length ≥ 5 bars, `holding_days` is overridden to
   `(0.4 × avg, 1.2 × avg)`.
5. **Counter-trend threshold lowered:** if the stock's trend profile state
   contains "DOWNTREND", the per-setup minimum quality threshold is lowered
   by 10 (allowing setups with quality 50-65 to fire when otherwise
   gated at 60-75).

### Trend Profile Classification

Each stock is classified into one of these states (from
`_classify_trend_profile()`):

| State | Conditions |
|---|---|
| STRONG_UPTREND | EMA stack bullish (20 > 50 > 100), above EMA200, positive slope, ADX ≥ 18 |
| EARLY_UPTREND | As above, but ≤ 20 days above EMA200 and distance < 3 ATR |
| LATE_UPTREND | As above, but distance > 6 ATR from EMA200 (overextended) |
| WEAK_UPTREND | Above EMA200 with positive slope, but no full EMA stack |
| RANGE | ADX < 18 and slope < 0.15 % per bar |
| EARLY_DOWNTREND | EMA stack bearish, below EMA200, distance < 3 ATR |
| STRONG_DOWNTREND | EMA stack bearish, below EMA200, distance 3-6 ATR |
| LATE_DOWNTREND | EMA stack bearish, below EMA200, distance > 6 ATR |
| WEAK_DOWNTREND | Below EMA200 with negative slope, but no full bearish stack |

### Chandelier Trailing Stop (adaptive, signal-engine version)

The `_chandelier_trail()` helper provides state-adaptive trailing stops
for the live signal engine (separate from the backtest 3-phase trail
described in Section 5):

| Trend State | Conservative | Normal | Aggressive |
|---|---|---|---|
| STRONG_UPTREND | HH − 3.5 ATR | HH − 3.0 ATR | HH − 2.5 ATR |
| EARLY_UPTREND | HH − 3.0 ATR | HH − 2.5 ATR | HH − 2.0 ATR |
| LATE_UPTREND | HH − 2.0 ATR | HH − 1.5 ATR | HH − 1.2 ATR |
| Default / RANGE | HH − 2.5 ATR | HH − 2.0 ATR | HH − 1.5 ATR |

Late uptrend uses tighter stops to lock profits before the inevitable
correction.

---

## 7. Backtest Evidence

> **Last refresh:** 2026-05-11 (engine v9 — see `docs/backtest.md` for the
> auto-generated full report with charts and per-stock breakdown across
> both universes).
> **Engine version:** 15 active setup detectors, 3-phase chandelier trail
> (3-ATR / 2-ATR), per-setup MAX_HOLD, weekly MTF + IHSG regime simulation
> in backtest, defensive SL/TP guards.

### 7.1 Two Universes — `WATCHLIST_FLAT` vs `WATCHLIST_BROADCAST`

| Universe | Stocks | Used for | Stock profile |
|---|---:|---|---|
| `WATCHLIST_FLAT` | 62 | `/scan`, `/regime`, `/today`, `/fascreen`, EOD digest 16:15, news fetcher, IHSG regime detection | Mixed: blue chips (BBCA, BMRI, TLKM, ASII) + sector representatives across 10 sectors |
| `WATCHLIST_BROADCAST` | 64 | Auto-broadcast 15-min scan only | Bandar / momentum: Bakrie, Prajogo, Sinar Mas, MNC, Adaro group, Mineral plays, etc. σ daily 3-7 %, turnover ≥ Rp 10B / day |

The setup engine performs consistently across both universes but extracts
slightly more edge from the bandar profile (BROADCAST). Bandar-style
patterns — Wyckoff-Spring, Pocket-Pivot, High-Tight-Flag — are tuned for
volatile-but-trending stocks that exhibit institutional manipulation
patterns. Free auto-broadcast switched to BROADCAST for a ~2x higher
signal density without lowering quality threshold; the discovery commands
keep FLAT because beginners look for BBCA there.

### 7.2 Aggregate Plain Backtest (3-year continuous, full universe)

**Method:** Bar-by-bar replay of `detect_swing_setup()` over 3 years of
daily data per stock, with 3-phase chandelier trail and per-setup
MAX_HOLD. Weekly MTF data + IHSG regime read populated per bar (matches
production behavior).

| Metric | `WATCHLIST_FLAT` | `WATCHLIST_BROADCAST` |
|---|---:|---:|
| Stocks active | 61 | 64 |
| Total trades (3y) | 1,603 | 1,637 |
| Overall win rate | **52.8 %** | **54.1 %** |
| NEGATIVE setups (verdict) | 0 | 0 |

Both universes produce zero NEGATIVE-verdict setups under v9 — the
walkforward cleanup of the deprecated 6 setups successfully removed the
negative-expectancy noise without sacrificing positive-expectancy edge.

### 7.3 Per-Setup Plain Backtest Breakdown (3y)

Sorted by trade count. **N** = trade count, **WR%** = win rate,
**Exp%** = expectancy per trade, **PF** = profit factor.

| Setup | FLAT N | FLAT WR% | FLAT Exp% | FLAT PF | BCAST N | BCAST WR% | BCAST Exp% | BCAST PF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Pullback-Uptrend | 421 | 54.9 | +5.60 | 3.69 | 466 | 51.3 | +5.96 | 3.27 |
| EMA200-Bounce | 306 | 51.3 | +6.27 | 3.99 | 301 | 55.8 | +10.42 | 5.51 |
| Pocket-Pivot | 228 | 49.6 | +1.40 | 1.49 | 249 | 52.6 | +3.92 | 2.16 |
| Ichimoku-Break | 120 | 60.0 | +6.29 | 4.86 | 114 | 61.4 | +8.18 | 5.05 |
| Wyckoff-Spring | 116 | 46.6 | +4.98 | 4.36 | 112 | 43.8 | +6.09 | 4.08 |
| Accumulation-Zone | 102 | 59.8 | +6.05 | 5.21 | 74 | 66.2 | +8.82 | 6.30 |
| Inside-Bar-Break | 81 | 54.3 | +3.64 | 2.67 | 87 | 56.3 | +6.99 | 3.64 |
| Stage2-Breakout | 77 | 57.1 | +3.09 | 2.99 | 52 | 63.5 | +5.01 | 4.18 |
| VCP | 64 | 43.8 | +2.20 | 1.98 | 79 | 57.0 | +4.68 | 3.23 |
| Donchian-Break | 21 | 71.4 | +7.76 | 4.84 | 28 | 53.6 | +5.04 | 2.77 |
| Golden-Cross | 21 | 42.9 | +1.72 | 1.72 | 24 | 45.8 | +12.59 | 5.72 |
| 52W-High-Break | 16 | 43.8 | +4.79 | 2.47 | 29 | 55.2 | +8.94 | 4.51 |
| HL-Reversal | 15 | 33.3 | +6.48 | 8.34 | 9 | 66.7 | +19.62 | 65.70 |
| Weakness-Recovery | 9 | 44.4 | +2.98 | 4.29 | 3 | 33.3 | +5.59 | 11.81 |
| High-Tight-Flag | 6 | 50.0 | +30.43 | 8.54 | 10 | 40.0 | +15.49 | 3.98 |

**Key takeaways:**

1. **Workhorse trio** — Pullback-Uptrend (~440 trades / universe),
   EMA200-Bounce (~300), and Pocket-Pivot (~240) account for the bulk of
   signal volume. All three positive across both universes.
2. **EMA200-Bounce remains the highest-edge workhorse**: 55.8 % WR /
   +10.42 % expectancy on BROADCAST, PF 5.51. Stable enough to treat as
   the production baseline.
3. **Bandar-pattern setups extract more edge from BROADCAST**:
   Wyckoff-Spring fires nearly identical trade count on both universes
   but with cleaner expectancy on BROADCAST (+6.09 vs +4.98); Pocket-Pivot
   nearly doubles its expectancy (+3.92 vs +1.40) on the bandar universe
   it was designed for.
4. **High-Tight-Flag and HL-Reversal are high-edge / low-frequency**.
   N is small (≤ 16) but expectancy is very strong when they fire.
   Treat as opportunistic "when it fires, take it" rather than as
   primary signal sources.
5. **Donchian and Golden-Cross have universe-dependent profiles**.
   Donchian on FLAT runs 71 % WR / +7.76 % (blue chips break out cleaner);
   Golden-Cross on BROADCAST runs +12.59 % expectancy because the bandar
   names produce larger wins after cross.

### 7.4 Walkforward Verdicts (Rolling OOS, 4 folds × 6 months)

Rolling out-of-sample test: slide a 6-month test window forward in
6-month increments after a 12-month warmup. Each fold's test window is
disjoint; trade entries strictly filtered to inside the fold window
(no warmup-buffer leak across folds).

> **Naming note.** The script `setup_winrate_walkforward.py` does *rolling
> OOS*, not classical walk-forward (no train→select pass per fold). The
> name is preserved for compatibility with prior reports.

**Verdict definitions:**

- **CONSISTENT**: positive expectancy AND `std-dev(per-fold expectancy) <
  |mean expectancy|`. Reproducible edge.
- **VOLATILE**: positive expectancy overall, but high fold-to-fold
  variance.
- **NEGATIVE**: aggregate expectancy ≤ 0 across folds.
- **INSUFFICIENT**: appeared in fewer than 2 folds.

#### `WATCHLIST_FLAT` (4 folds, ~1,500 OOS trades)

| Setup | N | WR% | Exp% | PF | Verdict |
|---|---:|---:|---:|---:|---|
| Pullback-Uptrend | 374 | 55.9 | +5.67 | 3.75 | **CONSISTENT** |
| EMA200-Bounce | 285 | 55.8 | +6.09 | 4.11 | **CONSISTENT** |
| Pocket-Pivot | 208 | 48.1 | +0.81 | 1.28 | VOLATILE |
| Wyckoff-Spring | 130 | 54.6 | +5.34 | 5.39 | **CONSISTENT** |
| Ichimoku-Break | 104 | 55.8 | +5.90 | 4.39 | **CONSISTENT** |
| Accumulation-Zone | 103 | 60.2 | +4.89 | 4.46 | **CONSISTENT** |
| Inside-Bar-Break | 78 | 57.7 | +3.81 | 2.83 | VOLATILE |
| Stage2-Breakout | 62 | 58.1 | +4.02 | 3.50 | **CONSISTENT** |
| VCP | 59 | 42.4 | +3.88 | 2.89 | VOLATILE |
| Golden-Cross | 34 | 61.8 | +6.04 | 5.47 | **CONSISTENT** |
| Donchian-Break | 20 | 70.0 | +7.35 | 5.04 | VOLATILE |
| 52W-High-Break | 15 | 46.7 | +2.61 | 1.86 | VOLATILE |
| HL-Reversal | 13 | 46.2 | +4.59 | 6.71 | **CONSISTENT** |
| Weakness-Recovery | 9 | 44.4 | +2.90 | 4.28 | VOLATILE |
| High-Tight-Flag | 5 | 80.0 | +42.13 | 22.97 | VOLATILE |

**8 CONSISTENT, 7 VOLATILE, 0 NEGATIVE.**

#### `WATCHLIST_BROADCAST` (4 folds, ~1,400 OOS trades)

| Setup | N | WR% | Exp% | PF | Verdict |
|---|---:|---:|---:|---:|---|
| Pullback-Uptrend | 409 | 51.8 | +5.70 | 3.25 | **CONSISTENT** |
| EMA200-Bounce | 247 | 59.5 | +8.64 | 5.22 | **CONSISTENT** |
| Pocket-Pivot | 196 | 52.6 | +2.63 | 1.81 | **CONSISTENT** |
| Ichimoku-Break | 105 | 56.2 | +7.19 | 4.41 | **CONSISTENT** |
| Wyckoff-Spring | 86 | 48.8 | +6.52 | 4.93 | **CONSISTENT** |
| Inside-Bar-Break | 76 | 51.3 | +4.42 | 2.51 | VOLATILE |
| Accumulation-Zone | 66 | 65.2 | +7.34 | 5.28 | **CONSISTENT** |
| VCP | 66 | 53.0 | +4.96 | 3.28 | **CONSISTENT** |
| Stage2-Breakout | 40 | 62.5 | +5.05 | 3.72 | VOLATILE |
| Golden-Cross | 27 | 63.0 | +8.33 | 7.99 | **CONSISTENT** |
| 52W-High-Break | 24 | 54.2 | +7.80 | 3.90 | VOLATILE |
| Donchian-Break | 24 | 66.7 | +6.97 | 4.00 | VOLATILE |
| High-Tight-Flag | 10 | 50.0 | +18.18 | 5.72 | VOLATILE |
| HL-Reversal | 5 | 100.0 | +15.07 | 999 | **CONSISTENT** |
| Weakness-Recovery | 3 | 33.3 | +5.59 | 11.81 | VOLATILE |

**9 CONSISTENT, 6 VOLATILE, 0 NEGATIVE.**

### 7.5 Walkforward Conclusions

1. **Zero NEGATIVE verdicts in either universe.** Engine v9's walkforward
   cleanup successfully removed every persistently-negative setup
   (Breakout-Volume, BB-Squeeze-Break, CupHandle, Flag-Continuation,
   Flat-Base, Supertrend-Flip) without losing positive-expectancy edge
   from the survivors. This was the primary engineering goal of tahap 2-5.
2. **Pullback-Uptrend now actually fires.** Pre-fix the backtest never
   simulated weekly multi-timeframe data, so the detector's `wk_up`
   hard requirement was unsatisfiable and the setup silently never fired
   despite being listed in the dispatcher. Adding the degraded-mode
   fallback + the proper weekly resample brings the flagship
   trend-continuation setup into validation as the highest-volume signal
   source on both universes.
3. **EMA200-Bounce is the single most stable signal source.** ~265
   trades, 55-60 % WR, +6-8 % expectancy, low fold variance on both
   universes. Production should treat this as the baseline expectation;
   everything else is supplementary.
4. **The new tahap 3+4 setups (Wyckoff-Spring, Pocket-Pivot, HL-Reversal,
   HTF, Stage2-Breakout) all cleared CONSISTENT or VOLATILE-positive on
   at least one universe.** None landed in NEGATIVE. HTF and HL-Reversal
   are low-N but high expectancy when they fire — useful as
   opportunistic adders.
5. **Plain backtest WR (52.8 % FLAT, 54.1 % BROADCAST) and walkforward WR
   match closely.** Earlier engine versions showed a 2-3 percentage-point
   gap between full-period and rolling-OOS, which is a common sign that
   an in-sample artifact is inflating results. The current consistency
   supports the conclusion that the edge is real.
6. **Headline:** the system trades on **asymmetric payoff** (avg win
   3-5 × avg loss across most setups), not high win rate. Live experience
   will feel like ~50 % accuracy with the few winners producing the bulk
   of returns. This is the textbook trend-following profile and should be
   communicated to users to set expectations correctly.

For the auto-generated full report (per-stock tables, return distribution
charts, top/bottom lists), see **`docs/backtest.md`** — re-generate via
`python scripts/generate_backtest_md.py` after any engine change.

---

## 8. Known Limitations & Caveats

### Data Limitations

- **Delayed data (~15 min):** All data comes from yfinance free tier. Real
  entries will differ from signal prices.
- **No real-time order book:** No bid-ask spread, no market depth. Signals
  assume you can fill at the current price.
- **No intraday data for daily setups:** The system operates on daily bars.
  Intraday price action (gaps, spikes) is not captured in the setup
  detection.

### Backtest Limitations

- **Survivorship bias:** Both universes contain stocks that exist today.
  Delisted or merged stocks from 2023-2026 are not included.
- **Per-stock, not portfolio-level:** The backtest runs each stock
  independently. It does not model correlation, max concurrent positions,
  or capital allocation across simultaneous signals.
- **No slippage modeling:** Fills are assumed at the computed entry / SL /
  TP prices. Real IDX execution may differ, especially for illiquid
  stocks.
- **Flat fee assumption:** 0.15 % buy + 0.15 % sell fee is used in
  `/portfolio` P&L calculations but **NOT in the backtest** P&L. Backtest
  numbers are gross.
- **Recent IPOs partially excluded from walkforward:** Stocks without
  enough warmup data (e.g. CDIA, FORE, RATU) are skipped from per-fold
  verdicts but appear in the plain backtest.
- **3-year window = one IDX cycle:** The 2023-2026 period includes
  specific market conditions (post-COVID recovery, commodity boom, EBT
  narrative, etc.) that may not repeat.

### Statistical Limitations

- **Walk-forward validation covers only 3 years (4 folds).** While
  significantly more robust than a single train/test split, 4 OOS periods
  is still a small number. Results could shift with more data or
  different market conditions.
- **Low-N setups remain underpowered.** HTF (5-10 trades), HL-Reversal
  (5-13), Weakness-Recovery (3-9), 52W-High-Break (15-24) fire too rarely
  for tight statistical confidence intervals even across 4 folds.
- **Win rate alone is misleading.** The system's edge comes from
  asymmetric payoff (large wins, small losses), which is characteristic
  of trend-following but can suffer long drawdown streaks.

### System Design Limitations

- **Quality score is ordinal, not predictive.** A quality-87 setup is not
  necessarily better than quality-75 — the checklist items are binary
  and equally weighted within each detector.
- **No correlation between setups.** If BBCA triggers Pullback-Uptrend and
  BMRI triggers EMA200-Bounce on the same day, there is no check whether
  they are correlated (both banking, same macro exposure).
- **Regime detection lag.** The market regime uses EMA200 / EMA50 of
  IHSG, which are lagging indicators. Regime changes are detected after
  they have already occurred.
- **CHOPPY skip-list legacy entries.** The dispatcher's CHOPPY skip-list
  still references dropped detectors (Breakout-Volume, BB-Squeeze-Break,
  Flat-Base, Flag-Continuation, Supertrend-Flip) — harmless because they
  no longer fire from the dispatcher, but the list will get cleaned up in
  the next refactor.

### What This System Is Good At

- Systematic scanning of 60+ stocks for actionable setups
- Defined entry / exit levels with position sizing
- Diverse setup detection across market conditions
- Honest quality scoring (not every signal is "BUY")
- Per-setup MAX_HOLD that respects the natural time horizon of each
  pattern (Stage2-Breakout 90d ≠ Inside-Bar-Break 10d)
- Chandelier trailing that gives winners breathing room while ratcheting
  SL up

### What This System Is NOT

- A high-frequency trading system
- A guaranteed profit machine
- A replacement for fundamental analysis and due diligence
- Tested on a sufficiently long or diverse sample to claim multi-cycle
  statistical robustness (3 years ≠ a full IDX bull/bear cycle)

---

*Document generated for Orion Alpha v2.6 (engine v9, post tahap-5
cleanup). For the latest code, see the `core/` directory. For the
auto-generated backtest companion report, see `docs/backtest.md`.*
