# Orion (SignalBot IDX) — CLAUDE.md

## Project Overview

**Orion** (formerly SignalBot IDX) is a multi-platform bot for Indonesian stock market (BEI/IDX) analysis. Telegram-first, with Discord + Web dashboard secondary. Satu analysis engine (`core/`) dikonsumsi oleh 3 interface:

- **Telegram bot** (`telegram_bot/`) — **primary**, 20+ commands, inline keyboards, SaaS tiered (Free/Starter/Pro), AI agents
- **Discord bot** (`bot.py`) — 37 commands, Discord embeds + UI buttons, scheduled broadcasts
- **Web dashboard** (`dashboard/`) — FastAPI + lightweight-charts, akses via browser

Karakteristik:
- Tracks **60+ stocks** (WATCHLIST) + **149 stocks** (ALL_IDX) + personal watchlists
- Modular architecture: `core/` (analysis) + 3 interface layers + `ai/` (LLM agents)
- Targets Indonesian retail investors; UI text is in **Indonesian**
- 134 pytest tests (pure-fn, no network)

## Tech Stack

- **Language**: Python 3.10+
- **Telegram**: python-telegram-bot 21.0+ (async, long-polling, inline keyboards, job queue)
- **Discord**: discord.py 2.3.0+
- **Web**: FastAPI + uvicorn + Jinja2 + lightweight-charts (frontend)
- **AI**: google-genai (Gemini 2.5 Flash) + ollama (Qwen 2.5 3B fallback)
- **Data**: yfinance (OHLCV, delayed ~15 min), pandas, numpy
- **Charts**: mplfinance, matplotlib (white theme, light-green bullish candles)
- **Export**: openpyxl (XLSX dengan formatting)
- **DB**: SQLite (5 DB terpisah: signals, portfolio, alerts, prefs, watchlist)
- **Testing**: pytest 9+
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
├── ai/                         # LLM agents (Gemini + Ollama fallback)
│   ├── agent.py                # Orion AI (general analysis via tools)
│   ├── portfolio_agent.py      # Portfolio AI (owner, manage trades)
│   ├── portfolio_parser.py     # Regex fast-path (no LLM for structured cmds)
│   ├── content_agent.py        # Channel content writer
│   ├── trading_agents.py       # Trading frameworks
│   └── swing_explainer.py      # Deterministic swing alert narasi
├── telegram_bot/               # Telegram interface (primary, 20+ commands)
│   ├── main.py                 # Entry point — python -m telegram_bot.main
│   ├── config.py               # Load TELEGRAM_TOKEN + OWNER_TELEGRAM_ID
│   ├── formatting.py           # MarkdownV2 + HTML formatters
│   ├── keyboards.py            # Inline keyboard builders (signal, upgrade, quick_help)
│   ├── loading.py              # Loading-state UX (async ctx manager)
│   ├── broadcast.py            # Auto swing broadcast 15-menit + per-user filter
│   └── handlers/
│       ├── basic.py            # /start, /help, /ping, /status, /upgrade, /unknown
│       ├── signal.py           # /signal, /chart, /price, /ihsg + callbacks
│       ├── market.py           # /regime, /scan
│       ├── fundamental.py      # /fa, /news
│       ├── analysis.py         # /swing, /sizing, /fascan, /backtest
│       ├── screener.py         # /fascreen (custom FA filter)
│       ├── alerts.py           # /alert personal price trigger + background checker
│       ├── watchlist.py        # /watchlist personal (add/del/scan)
│       ├── portfolio_chat.py   # /portfolio mode + inline keyboard
│       ├── debrief.py          # /debrief trade stats (owner)
│       ├── export.py           # /export portfolio XLSX (owner)
│       ├── prefs.py            # /prefs configurable defaults
│       ├── calculator.py       # /kalkulator (Avg Down/Up/Sizing/Porto)
│       ├── edu.py              # /edu topik + kamus
│       ├── tutorial.py         # /tutorial 5-step walkthrough
│       ├── ai_chat.py          # Mode router (orion/portfolio/content/trading)
│       ├── content_chat.py     # /content
│       ├── trading_chat.py     # /trading
│       ├── group.py            # Group chat → forward hasil ke DM
│       └── admin.py            # /addpremium, /checkuser, /listusers, /cachestats
├── tests/                      # pytest (134 tests, no network)
│   └── conftest.py             # Set SIGNALBOT_DATA_DIR ke /tmp/signalbot_test_data
├── data/                       # SQLite DB + cache (auto-generated, gitignored)
│   ├── signals.db              # Journal + setup memory
│   ├── portfolio.db            # Posisi personal (owner)
│   ├── alerts.db               # Price alerts + broadcast log
│   ├── prefs.db                # Per-user preferences
│   ├── watchlist.db            # Personal watchlist
│   ├── cache.json
│   └── backups/                # Daily DB snapshots (rotated 7 hari)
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

### telegram_bot/ Structure (Primary Interface)

Telegram adalah interface primer sejak v2.2. Modular, 20+ commands, 3 SaaS tier (Free/Starter/Pro). AI agents hanya untuk owner.

**Core files:**
| File | Description |
|------|-------------|
| `config.py` | Load `TELEGRAM_TOKEN` + `OWNER_TELEGRAM_ID` dari `.env` |
| `formatting.py` | MarkdownV2 + HTML formatters. Helper `esc()` untuk MarkdownV2, `html.escape()` untuk HTML |
| `keyboards.py` | Inline keyboard builders: `signal_keyboard`, `upgrade_keyboard`, `quick_help_keyboard`, dll |
| `loading.py` | `Loading` async ctx mgr — edit "⏳ loading..." message jadi hasil akhir |
| `broadcast.py` | Auto swing alert tiap 15-menit jam bursa. Scan union (default + semua personal watchlist), filter per-user sebelum kirim |
| `main.py` | Entry point — register semua handlers + background job queue |

**Free tier (semua user):**
| Handler | Commands |
|---------|----------|
| `basic.py` | `/start`, `/help`, `/ping`, `/status`, `/upgrade`, `/tutorial`, `/unknown` |
| `signal.py` | `/signal`, `/chart`, `/price`, `/ihsg` (5 signal/hari free limit) |
| `market.py` | `/regime`, `/scan` |
| `fundamental.py` | `/fa`, `/news` |
| `edu.py` | `/edu`, kamus 30+ istilah |
| `tutorial.py` | `/tutorial` 5-step walkthrough + callback nav |

**Starter+ (Rp 49k/bln):**
| Handler | Commands |
|---------|----------|
| `analysis.py` | `/swing`, `/sizing`, `/fascan` |
| `screener.py` | `/fascreen` (custom FA filter: pe<15 roe>15 score>60) |
| `alerts.py` | `/alert` personal price trigger + 15-min checker job |
| `watchlist.py` | `/watchlist` personal (max 50 saham, union dgn default saat broadcast/scan) |
| `calculator.py` | `/kalkulator` (Avg Down/Up, Position Sizing, Avg Porto) |

**Pro (Rp 99k/bln):**
| Handler | Commands |
|---------|----------|
| `analysis.py` | `/backtest` + auto swing broadcast 15-menit + unlimited signal |

**Owner-only (private, via `OWNER_TELEGRAM_ID` check):**
| Handler | Commands |
|---------|----------|
| `portfolio_chat.py` | `/portfolio` mode + inline keyboards + `callback_portfolio` |
| `debrief.py` | `/debrief` trade stats (win rate, profit factor, per-code) |
| `export.py` | `/export` XLSX dengan formatting (bold header, P&L color, summary row) |
| `prefs.py` | `/prefs`, `/prefs set KEY VALUE`, `/prefs reset` |
| `ai_chat.py` | Mode router: Orion AI / Portfolio / Content / Trading |
| `content_chat.py`, `trading_chat.py` | `/content`, `/trading` — mode switcher |
| `admin.py` | `/addpremium`, `/checkuser`, `/listusers`, `/cachestats` |

### Callback Query Patterns

Pattern: `<prefix>:<action>[:<param>]`

- `signal:`, `chart:`, `detail:`, `sr:`, `swing:` → signal handler
- `scan:` → market
- `fa:`, `news:` → fundamental
- `help:`, `upgrade:` → basic
- `calc:` → calculator
- `edu:` → edu
- `tut:` → tutorial
- `pf:` → portfolio mode buttons
- `alert:` → alert confirmation
- `wl:` → watchlist confirmation
- `swex:` → swing explain button (broadcast alert)

**Commands total (20+):**
- Free: `/start`, `/help`, `/ping`, `/tutorial`, `/status`, `/upgrade`, `/signal`, `/chart`, `/price`, `/ihsg`, `/regime`, `/scan`, `/fa`, `/news`, `/edu`
- Starter+: `/swing`, `/sizing`, `/fascan`, `/fascreen`, `/alert`, `/watchlist`, `/kalkulator`
- Pro: `/backtest` + auto broadcast
- Owner: `/portfolio`, `/debrief`, `/export`, `/prefs`, `/ai`, `/content`, `/trading`, `/aireset`, `/poreset`, `/creset`

**Callback query pattern:** `action:param[:param2]` (e.g. `chart:BBCA:3mo`, `scan:Perbankan`, `wl:clear_confirm`)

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

### SaaS Tier Gating

Feature access via `core.saas.can_use_X(user_id)` → bool. Current gates:
- `can_use_chart`, `can_use_fa`, `can_scan_all`, `can_use_backtest`, `can_use_swing`, `can_use_sizing`, `can_use_fascan`, `can_use_kalkulator`, `can_receive_broadcast`, `can_use_alert` (Pro), `can_use_watchlist` (Pro)

Pattern di handler:
```python
if not saas.can_use_X(uid):
    await update.message.reply_text(
        "🔒 Fitur ini mulai paket Starter ...",
        reply_markup=upgrade_keyboard(),
    )
    return
```

### Portfolio System (owner-only)

- `core/portfolio.py`: SQLite, `add_position`, `close_position`, `calc_pnl`
- **Fee integration**: `calc_pnl` auto-deduct buy+sell fee dari `prefs.buy_fee` / `prefs.sell_fee` (default 0.15% each). Return both `gross_pnl` dan `raw_pnl` (NET).
- **Date override**: `add_position(date_open="2026-04-15")` via natural language parsing → catat trade lampau
- **Equity formula**: `equity = modal + realized + floating`, `cash = modal + realized - committed`
- **Progress bar**: unicode ▰▱ 10-segmen di summary output
- **AI agent**: `ai/portfolio_agent.py` dengan regex fast-path (`ai/portfolio_parser.py`) — command terstruktur instant tanpa LLM

### Personal Watchlist + Auto Broadcast

- `core/watchlist.py`: per-user DB, max 50 saham
- Broadcast `telegram_bot/broadcast.py` scan **union** (WATCHLIST_FLAT 62 + all personal codes)
- Per-user filter sebelum kirim: alert code X cuma dikirim ke user yg memiliki X di (default ∪ personal)
- `wl.get_effective_codes(uid)` = kombinasi default + personal user ini
- `wl.get_all_active_codes()` = union dari semua user (untuk batch scan sekali)

### Reliability Patterns

- **yfinance retry**: `_yf_retry(fn, attempts=3, backoff=0.6)` di `core/data.py` wrap semua call
- **Persistent broadcast state**: `alerts.broadcast_log` table — mark-sent SEBELUM kirim, survive restart
- **DB migrations**: `core/migrations.py` pakai `PRAGMA user_version`. Modul call `run_migrations(DB_PATH, [(1, "name", fn_v1), (2, "name", fn_v2)])` saat load.
- **Auto-backup**: `core/backup.py::backup_all()` dipanggil di bot startup → copy semua DB ke `data/backups/<db>.YYYY-MM-DD`, rotasi 7 hari
- **Test isolation**: `tests/conftest.py` set `SIGNALBOT_DATA_DIR=/tmp/signalbot_test_data` SEBELUM import modul → tests ga pernah touch production DB. Semua DB module pakai `core.paths.db_path()` yang respect env var.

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
- **Telegram HTML escaping**: lebih mudah dari MarkdownV2 — tag yg didukung cuma `<b>`, `<i>`, `<code>`, `<pre>`, `<a>`. User-input (notes, code, dll) WAJIB di-`html.escape()` sebelum disisipkan ke template HTML. Kalau tidak, karakter `<` atau `&` dari user input bakal bikin parse error
- **Jangan wipe production DB saat testing!** Tests HARUS isolated via `SIGNALBOT_DATA_DIR` env var. Contoh berbahaya: `from core.portfolio import clear_all_positions; clear_all_positions()` tanpa set env var → hapus DB user beneran. Kalau nambah DB module baru, pakai `core.paths.db_path(filename)` bukan hardcoded path
- **Running tests**: `pytest tests/ -q`. Conftest set `SIGNALBOT_DATA_DIR=/tmp/signalbot_test_data` otomatis. 134 test, <3 detik, no network
- **DB backup**: otomatis dijalankan saat `python -m telegram_bot.main` startup via `core.backup.backup_all()`. Restore manual: `cp data/backups/portfolio.db.YYYY-MM-DD data/portfolio.db`
