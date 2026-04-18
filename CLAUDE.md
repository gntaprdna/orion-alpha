# SignalBot IDX — CLAUDE.md

## Project Overview

**SignalBot IDX** is a multi-platform bot for Indonesian stock market (BEI/IDX) analysis. It provides technical analysis, fundamental analysis, market monitoring, news aggregation, and financial education. Satu analysis engine (`core/`) dikonsumsi oleh 3 interface:

- **Discord bot** (`bot.py`) — 37 commands, Discord embeds + UI buttons, scheduled broadcasts
- **Web dashboard** (`dashboard/`) — FastAPI + lightweight-charts, akses via browser
- **Telegram bot** (`telegram_bot/`) — 10 commands MVP, inline keyboards, target trader pemula

Karakteristik:
- Tracks **60+ stocks** across 9 sectors
- Modular architecture: `core/` (analysis) + 3 interface layers
- Targets Indonesian retail investors; UI text is in **Indonesian**

## Tech Stack

- **Language**: Python 3.10+
- **Discord**: discord.py 2.3.0+
- **Telegram**: python-telegram-bot 21.0+ (async, long-polling)
- **Web**: FastAPI + uvicorn + Jinja2 + lightweight-charts (frontend)
- **Data**: yfinance (OHLCV, delayed ~15 min), pandas, numpy
- **Charts**: mplfinance, matplotlib
- **DB**: SQLite (signals journal + setup memory)
- **Other**: python-dotenv, pytz (WIB/Asia/Jakarta), feedparser (RSS)

## Project Structure

```
signalbot-idx/
├── core/                       # Analysis engine (NO Discord dependency)
│   ├── __init__.py
│   ├── config.py               # Env vars, WATCHLIST, WIB, TIPS, EDU_TOPICS, KAMUS
│   ├── data.py                 # get_df, get_price, get_macro, RSS news fetchers
│   ├── indicators.py           # RSI, MACD, BB, ATR, ADX, Supertrend, PSAR, dll
│   ├── patterns.py             # Chart patterns (Double Top/Bottom, H&S, Wedge, dll)
│   ├── market.py               # get_market_regime, confluence, cache, adaptive weights
│   ├── swing_helpers.py        # Scoring helpers (trend profile, trendiness, chandelier, SL/TP)
│   ├── swing_setups.py         # 20 setup detectors (Pullback, Breakout, VCP, dll)
│   ├── swing.py                # Orchestrators: detect_breakout, analyze_swing, detect_swing_setup
│   ├── fundamental.py          # get_fundamental, analyze_fundamental (Graham Number)
│   ├── journal.py              # SQLite journal + setup memory
│   ├── charts.py               # generate_full_chart, generate_chart (matplotlib)
│   ├── backtest.py             # run_backtest_json (historical simulation)
│   └── signal_engine.py        # generate_signal, mtf_signal, analyze_sr (HUB)
├── bot.py                      # Discord interface (commands, views, loops, embeds)
├── dashboard/                  # Web dashboard (FastAPI)
│   ├── server.py               # API endpoints — import langsung dari core/
│   ├── static/ (app.js, style.css)
│   └── templates/index.html
├── telegram_bot/               # Telegram interface (MVP, 10 commands)
│   ├── __init__.py
│   ├── config.py               # Load TELEGRAM_TOKEN dari .env
│   ├── formatting.py           # MarkdownV2 formatters + signal message
│   ├── keyboards.py            # Inline keyboard builders
│   ├── main.py                 # Entry point — python -m telegram_bot.main
│   └── handlers/
│       ├── basic.py            # /start, /help, /ping
│       ├── signal.py           # /signal, /chart, /price, /ihsg
│       ├── market.py           # /regime, /scan
│       └── fundamental.py      # /fa, /news
├── data/                       # SQLite DB + cache
│   ├── signals.db
│   └── cache.json
├── requirements.txt
├── .env                        # DISCORD_TOKEN + TELEGRAM_TOKEN + channel IDs (not committed)
├── .env.example
├── README.md
└── venv/
```

## Setup & Run

```bash
# Install dependencies
source venv/bin/activate
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env with the tokens you need:
#   DISCORD_TOKEN, SIGNAL_CHANNEL_ID, BRIEF_CHANNEL_ID, EDU_CHANNEL_ID, ALERT_CHANNEL_ID  (untuk Discord)
#   TELEGRAM_TOKEN                                                                        (untuk Telegram — dapat dari @BotFather)

# Run Discord bot
python bot.py

# Run dashboard (from root, NOT from inside dashboard/)
uvicorn dashboard.server:app --reload --host 127.0.0.1 --port 8000

# Run Telegram bot (from root)
python -m telegram_bot.main
```

## Architecture

### Layered Design

```
┌─────────────┐    ┌──────────────────┐    ┌─────────────────┐
│  bot.py     │    │  dashboard/      │    │  telegram_bot/  │
│  (Discord)  │    │  server.py       │    │  main.py        │
│             │    │  (Web API)       │    │  (Telegram)     │
└──────┬──────┘    └────────┬─────────┘    └────────┬────────┘
       │                    │                       │
       └─────────────┬──────┴───────────────────────┘
                     │
                     ▼
            ┌──────────────────┐
            │   core/          │
            │   (Analysis      │
            │    Engine)       │
            └──────────────────┘
```

Semua 3 interface (`bot.py`, `dashboard/server.py`, `telegram_bot/main.py`) import fungsi analisis **langsung dari `core/`**. Satu source of truth, tidak ada duplikasi logika. Pola ini memudahkan tambah interface baru (mobile app, WhatsApp, dll).

### Dependency Flow (within core/)

Dependencies flow **one-way** — no circular imports:

```
config
  ↓
data
  ↓
indicators
  ↓                     ↓
patterns             market
  ↓                     ↓
  └───→ swing_helpers ──┘
              ↓
         swing_setups
              ↓
            swing
              ↓
       signal_engine  ←──  fundamental, journal, charts, backtest
```

### bot.py Structure (Discord Layer Only)

| Section | Description |
|---------|-------------|
| Header (1-150) | Imports from core/ + Discord setup |
| Embed builders | `signal_embed`, `swing_embed`, `fundamental_embed`, `breakout_embed`, etc. |
| UI Views | `SignalView`, `FAView`, `LabView`, `HelpView` (discord.py buttons) |
| Discord helpers | `score_bar`, `score_label`, `confluence_bar`, `risk_bar`, `_trunc` |
| Lab module | `_run_lab_backtest`, `LabView`, `_lab_compare_chart` |
| Broadcast builders | `build_morning_brief`, `build_midday_brief`, `build_closing_brief`, `build_weekly_brief` |
| Help system | `_help_home`, `_help_teknikal`, etc. + `HelpView` |
| 37 `@bot.command` handlers | `!signal`, `!chart`, `!sr`, `!mtf`, `!scan`, `!fa`, `!backtest`, `!swing`, dll |
| 6 `@tasks.loop` background tasks | `auto_signal_loop`, `market_brief_loop`, `edu_loop`, `breakout_alert_loop`, `reentry_alert_loop`, `journal_eval_loop` |
| Event handlers | `on_ready`, `on_command_error`, `status_rotation` |
| Discord-specific journal | `log_signal_to_journal`, `_build_outcome_embed`, `evaluate_pending_signals` |

### telegram_bot/ Structure (Telegram Layer)

Modular (tidak single-file seperti bot.py), target scope MVP: 10 commands + inline keyboards.

| File | Description |
|------|-------------|
| `config.py` | Load `TELEGRAM_TOKEN` dari `.env` + validate (exit kalau kosong) |
| `formatting.py` | MarkdownV2 formatters — signal message, price, regime, scan, FA, news. Semua text di-escape pakai regex (helper `esc()`). Style: **ramah pemula** dengan label seperti "Target 1: Rp X (naik Y%)" |
| `keyboards.py` | 5 inline keyboard builders: `signal_keyboard`, `chart_period_keyboard`, `scan_sektor_keyboard`, `news_source_keyboard`, `help_keyboard` |
| `main.py` | Entry point — build `Application`, register 11 command handlers + 8 callback handlers, run `app.run_polling()` |
| `handlers/basic.py` | `/start`, `/help`, `/ping` + `callback_help` (tombol kategori help) |
| `handlers/signal.py` | `/signal`, `/chart`, `/price`, `/ihsg` + callbacks (`signal`, `chart`, `detail`, `sr`) |
| `handlers/market.py` | `/regime`, `/scan` + `callback_scan` (tombol sektor) |
| `handlers/fundamental.py` | `/fa`, `/news` + callbacks (`fa`, `news`) |

**Commands MVP (10):**
- Basic: `/start`, `/help`, `/ping`
- Analisis: `/signal`, `/chart`, `/price`, `/ihsg`, `/fa`
- Market: `/regime`, `/scan`
- News: `/news`

**Callback query pattern:** `action:param[:param2]` (e.g. `chart:BBCA:3mo`, `scan:Perbankan`, `fa:BBCA`)

**Belum ada (Phase 2 planned):** `/backtest`, `/swing`, `/pattern`, `/compare`, `/sizing`, `/trail`, `/dividend`, `/edu`, `/kamus`, `/fascan`, background broadcast loops, personal alerts, user watchlist.

## Key Design Patterns

### Signal Scoring (Confluence)
- Each indicator contributes ±1 to ±2 points
- Confluence score 0–12 shows indicator alignment
- Adaptive weights per regime (Bull/Bear/Sideways) via `core.market.get_adaptive_weights()`
- Final label: STRONG BUY / BUY / NETRAL / SELL / STRONG SELL

### Swing Setup Engine (20 setups)
- Located at `core/swing_setups.py`
- Bullish (17): pullback_uptrend, breakout_volume, golden_cross_fresh, reversal_support, ichimoku_break, cup_handle, flag_continuation, weakness_recovery, donchian_breakout, ema200_bounce, supertrend_flip, bb_squeeze_breakout, 52week_high_breakout, inside_bar_breakout, accumulation_zone, vcp, flat_base
- Bearish (3): rejection_downtrend, breakdown_volume, reversal_resistance
- Each returns `{setup_type, direction, quality (0-100), entry, swing_lo/hi, checklist, holding_days}`
- Dispatcher `core.swing.detect_swing_setup()` picks highest quality, applies regime-aware adjustments

### Fundamental Scoring
- 0–100 scale: Valuation (P/E, P/B, PEG) + Profitability (ROE, Net Margin, ROA) + Health (D/E, Current Ratio) + Growth (EPS/Revenue CAGR)
- Graham Number calculated for margin of safety

### Backtest
- `core/backtest.py` : `run_backtest_json(code, period)` replays `detect_swing_setup` bar-by-bar
- 3-phase trailing stop: entry→TP1 (SL original), TP1→TP2 (SL to entry), past TP2 (SL to TP1)
- Returns JSON-safe dict consumed by both Discord (`!backtest` command) and dashboard (`/api/backtest` endpoint)

### Tickers
- Yahoo Finance format with `.JK` suffix (e.g., `BBCA.JK`)

### Timezone
- All schedules in **WIB (Asia/Jakarta, UTC+7)**
- Market hours: 09:00–16:00 Mon–Fri

### Scheduled Tasks (WIB)
| Time | Task |
|------|------|
| 07:30 | Daily tip |
| Mon 08:00 | Weekly lesson |
| Mon 08:30 | Weekly brief |
| 08:45 | Morning brief |
| 09:15 & 15:45 | Auto signal scan |
| Every 15 min (09:00–16:00) | Breakout alert scan |
| 12:15 | Midday brief |
| 13:00 | Daily quiz |
| 16:15 | Closing brief |
| Every 30 min | Re-entry alert scan |

### News Sources
- Global: Reuters, Investing.com (RSS)
- Indonesia: CNBC ID, Bisnis.com, Kontan (RSS)
- Company news: yfinance news API

## Important Notes

- **Modular architecture** — `core/` is platform-agnostic (no Discord, no Telegram, no FastAPI deps). Future interfaces (mobile app, WhatsApp, LINE) should import from `core/` directly, mengikuti pola `bot.py`, `dashboard/server.py`, dan `telegram_bot/`
- **Educational purpose only** — bot includes disclaimer: not official investment advice
- **Data is delayed ~15 min** (yfinance free tier)
- All user-facing text and embeds are in **Indonesian (Bahasa Indonesia)**
- When modifying analysis logic: edit in `core/`, **all 3 interfaces** (Discord, dashboard, Telegram) automatically benefit
- When modifying interface-specific UI: edit di folder interface-nya (`bot.py`, `dashboard/`, atau `telegram_bot/`). Jangan taruh code platform-specific di `core/`
- **Telegram MarkdownV2 escaping**: karakter `_*[]()~`> #+-=|{}.!` WAJIB di-escape pakai `\`. Pakai helper `esc()` dari `telegram_bot/formatting.py`. Kalau pesan error dengan "can't find end of italic entity", biasanya ada `~` atau `_` yang belum di-escape
