# Orion Alpha v2.6 — CLAUDE.md

## Project Overview

**Orion Alpha** (formerly SignalBot IDX) is a multi-platform bot for Indonesian stock market (BEI/IDX) analysis. **Telegram-first** (primary, deployed to Railway). Discord interface exists in repo but currently inactive. Satu analysis engine (`core/`) dikonsumsi oleh 2 interface layer:

- **Telegram bot** (`telegram_bot/`) — **primary, production**, 20+ commands, inline mode, callback keyboards, SaaS tiered (Free/Starter/Pro), AI agents, JobQueue scheduler
- **Discord bot** (`discord_bot/`) — refactored ke Cogs pattern, currently **not deployed**. Code di-maintain untuk parity reference, format helpers parallel ke telegram_bot

> **Note:** The web dashboard / landing pages live in a separate repo and Vercel project. This repo is bots only.

Karakteristik:
- Tracks **62 stocks** (WATCHLIST_FLAT general) + **59 stocks** (WATCHLIST_BROADCAST bandar/momentum) + **149 stocks** (ALL_IDX) + personal watchlists
- **Swing engine v9 final**: 15 active setup detectors (5 dropped historically as NEGATIVE/INSUFFICIENT, 5 added tahap 3+4)
- Modular architecture: `core/` (analysis) + `telegram_bot/` (interface) + `ai/` (LLM agents)
- Targets Indonesian retail investors; UI text in **Indonesian**
- **213 pytest tests** (pure-fn, no network), ~5s runtime
- **Public endpoint**: [t.me/orion_idx_bot](https://t.me/orion_idx_bot)
- **Deployment**: Railway auto-deploy dari GitHub `gencode22/orion-alpha:main` branch

## Tech Stack

- **Language**: Python 3.10+
- **Telegram**: python-telegram-bot 21.0+ (async, long-polling, inline keyboards, job queue)
- **Discord**: discord.py 2.3.0+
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
├── discord_bot/                # Discord interface — Cogs pattern
│   ├── main.py                 # Entry: python -m discord_bot.main
│   ├── bot.py                  # bot instance + on_ready + status_rotation
│   ├── embeds.py               # signal/swing/fa/breakout/brief embed builders
│   ├── views.py                # SignalView, FAView, HelpView
│   ├── helpers.py              # score_bar, risk_bar, _trunc
│   ├── lab.py                  # Strategy Lab: _run_lab_backtest + LabView
│   └── cogs/
│       ├── basic.py            # !ping
│       ├── help_cog.py         # !help
│       ├── signal.py           # !signal !chart !sr !mtf !fullchart !pattern
│       ├── market.py           # !price !ihsg !scan !regime !brief !breakout !volume
│       ├── fundamental.py      # !fa !compare !fascan !dividend
│       ├── analysis.py         # !swing !sizing !trail !correlasi !backtest !btswing !wfbt !lab !labmatrix !replay
│       ├── news.py             # !news !watchlist
│       ├── edu.py              # !edu !kamus
│       ├── journal.py          # !stats !journal !winrate !reentry
│       └── tasks.py            # 6 background loops (auto_signal, market_brief, edu, breakout_alert, reentry, journal_eval)
├── bot_legacy.py               # Exact copy of monolith pre-refactor (rollback safety, not loaded)
├── ai/                         # LLM agents (Gemini + Ollama fallback)
│   ├── agent.py                # Orion AI (general analysis via tools)
│   ├── portfolio_agent.py      # Portfolio AI (owner, manage trades)
│   ├── portfolio_parser.py     # Regex fast-path (no LLM for structured cmds)
│   ├── content_agent.py        # Channel content writer
│   ├── trading_agents.py       # Trading frameworks
│   ├── swing_explainer.py      # Deterministic swing alert narasi
│   ├── threads_writer.py       # Qwen 3B Threads content generator
│   └── regime_narrator.py      # Qwen 3B /regime interpretation (TTL cache)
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
├── docs/                       # PDF generator scripts (PDFs gitignored)
│   ├── generate_commands_pdf.py
│   ├── generate_guide.py
│   └── generate_quant_presentation.py
├── tests/                      # pytest (213 tests, no network)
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

# Run Discord bot (cogs-based structure)
python -m discord_bot.main
# (Legacy bot.py sudah dihapus. bot_legacy.py disimpan sebagai rollback backup, tidak di-load)

# Run Telegram bot (from root)
python -m telegram_bot.main
```

## Architecture

### Layered Design

```
┌──────────────────┐         ┌─────────────────┐
│  discord_bot/    │         │  telegram_bot/  │
│  main.py         │         │  main.py        │
│  (Discord)       │         │  (Telegram)     │
└────────┬─────────┘         └────────┬────────┘
         │                            │
         └──────────────┬─────────────┘
                        │
                        ▼
               ┌──────────────────┐
               │   core/          │
               │   (Analysis      │
               │    Engine)       │
               └──────────────────┘
```

Kedua interface (`discord_bot/main.py`, `telegram_bot/main.py`) import fungsi analisis **langsung dari `core/`**. Satu source of truth, tidak ada duplikasi logika. Pola ini memudahkan tambah interface baru (mobile app, WhatsApp, dll). Web dashboard terpisah di repo lain — juga import dari `core/` via package install / submodule.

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

Telegram = interface primer sejak v2.2, deployed ke Railway. 20+ commands, inline mode, 16-command bot menu (`/` hamburger), 3 SaaS tier (Free/Starter/Pro). AI agents hanya untuk owner.

**Core files:**
| File | Description |
|------|-------------|
| `config.py` | Load `TELEGRAM_TOKEN` + `OWNER_TELEGRAM_ID` dari `.env` |
| `formatting.py` | MarkdownV2 + HTML formatters. Helper `esc()` untuk MarkdownV2, `html.escape()` untuk HTML. **Note:** `fmt_rupiah/fmt_pct/fmt_num` already return escaped strings — JANGAN wrap dengan `esc()` lagi (double-escape bug) |
| `keyboards.py` | Inline keyboard builders: `signal_keyboard` (with optional sl/tp1 quick-action row), `upgrade_keyboard`, `quick_help_keyboard`, `help_keyboard` (7 categories), dll |
| `loading.py` | `Loading` async ctx mgr — edit "⏳ loading..." message jadi hasil akhir |
| `ticker_resolve.py` | `fuzzy_match(query, limit)` + `resolve_or_suggest(query)` — fuzzy ticker matching (prefix → substring → bigram-overlap fallback) |
| `broadcast.py` | Auto swing alert tiap 15-menit jam bursa. Scan `WATCHLIST_BROADCAST` (59 bandar/momentum) + personal codes. Dedup 1-per-stock/day + upgrade exception (gap ≥15 quality) |
| `main.py` | Entry point — register semua handlers, BotCommand menu via `_set_bot_commands` post_init, JobQueue scheduler |

**Free tier (semua user):**
| Handler | Commands |
|---------|----------|
| `basic.py` | `/start`, `/help`, `/ping`, `/status`, `/upgrade`, `/unknown`. Bot menu (`/`) shows 16 popular commands |
| `signal.py` | `/signal` (3/hari Free limit), `/chart`, `/price`, `/ihsg`. Fuzzy ticker fallback kalau typo. Quick-action row (Alert SL, Alert TP1, +Watchlist) di signal card |
| `market.py` | `/regime`, `/scan` |
| `fundamental.py` | `/fa`, `/news` |
| `today.py` | `/today` — top 5 setup digest (scan WATCHLIST_FLAT untuk Free, +personal untuk Starter+) |
| `edu.py` | `/edu`, kamus 30+ istilah |
| `tutorial.py` | `/tutorial` 5-step walkthrough + callback nav |
| `inline.py` | Inline mode `@orion_idx_bot KODE` di chat manapun → preview card. Free preview, "Analisis Lengkap (DM)" button → deep-link ke /signal yang deduct quota |
| `closing_digest.py` | `closing_digest_job` 16:15 WIB Mon-Fri — top 5 setup brief broadcast ke SEMUA user (Free=preview top 3 + upgrade CTA, Starter+=full top 5). `/closingtest` (owner) untuk manual trigger |

**Starter+ (Rp 49k/bln):**
| Handler | Commands |
|---------|----------|
| `analysis.py` | `/swing`, `/sizing`, `/fascan` |
| `screener.py` | `/fascreen` (custom FA filter: pe<15 roe>15 score>60) |
| `alerts.py` | `/alert` personal price trigger + 15-min checker job |
| `watchlist.py` | `/watchlist` personal (max 50 saham, union dgn default saat broadcast/scan) |
| `calculator.py` | `/kalkulator` (Avg Down/Up, Position Sizing, Avg Porto) |
| `broadcast.py` | Auto swing alert 15-menit jam bursa (1-per-stock/day dedup + upgrade exception) |

**Pro (Rp 99k/bln):**
| Handler | Commands |
|---------|----------|
| `analysis.py` | `/backtest`, `/wfbt` historical backtest + walk-forward |
| `share.py`    | `/share` PNG signal card (sosial sharing) |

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
- `qalert:CODE:type:price` → one-tap "Alert SL/TP1" dari signal card (sets price alert via `add_alert`)
- `wl:` → watchlist confirmation
- `qwl:CODE` → one-tap "+Watchlist" dari signal card
- `swex:` → swing explain button (broadcast alert)

**Commands total (20+ + inline mode):**
- Free: `/start`, `/help`, `/ping`, `/tutorial`, `/status`, `/upgrade`, `/today`, `/signal`, `/chart`, `/price`, `/ihsg`, `/regime`, `/scan`, `/fa`, `/news`, `/edu`. Plus inline mode `@orion_idx_bot KODE` di chat manapun.
- Starter+: `/swing`, `/sizing`, `/fascan`, `/fascreen`, `/alert`, `/watchlist`, `/kalkulator`. Plus auto-broadcast 15-min + EOD digest 16:15 (full detail).
- Pro: `/backtest`, `/wfbt`, `/share` PNG card.
- Owner: `/portfolio`, `/debrief`, `/export`, `/prefs`, `/ai`, `/content`, `/trading`, `/aireset`, `/poreset`, `/creset`, `/closingtest`, `/addpremium`, `/checkuser`, `/listusers`.

**Callback query pattern:** `action:param[:param2]` (e.g. `chart:BBCA:3mo`, `scan:Perbankan`, `wl:clear_confirm`)

## Key Design Patterns

### Signal Scoring (Confluence)
- Each indicator contributes ±1 to ±2 points
- Confluence score 0–12 shows indicator alignment
- Adaptive weights per regime (Bull/Bear/Sideways) via `core.market.get_adaptive_weights()`
- Final label: STRONG BUY / BUY / NETRAL / SELL / STRONG SELL

### Swing Setup Engine (15 active, 7 dormant)
- Located at `core/swing_setups.py`. Detector codepath retained untuk dormant setups (restore-able).
- **Active (15)** — di dispatcher `core.swing.bullish_detectors`:
  Pullback-Uptrend, EMA200-Bounce, Donchian-Break, Weakness-Recovery, VCP,
  High-Tight-Flag (HTF), 52W-High-Break, Wyckoff-Spring, Pocket-Pivot,
  HL-Reversal, Inside-Bar-Break, Golden-Cross, Ichimoku-Break,
  Accumulation-Zone, Stage2-Breakout (Weinstein 30W).
- **Dormant (7)** — masih di swing_setups.py tapi NOT di dispatcher:
  - 3 bearish (long-only IDX): Rejection-Downtrend, Breakdown-Volume, Reversal-Resistance
  - 1 reversal disabled: Reversal-Support (replaced by Wyckoff-Spring)
  - 3 dropped tahap 5: Flat-Base (1 trade INSUFFICIENT), Flag-Continuation (NEGATIVE), Supertrend-Flip (NEGATIVE post-tightening), Breakout-Volume (NEGATIVE 5 iterations), BB-Squeeze-Break (NEGATIVE), CupHandle (NEGATIVE)
- Each returns `{setup_type, direction, quality (0-100), entry, swing_lo/hi, checklist, holding_days, ...}`
- Dispatcher `core.swing.detect_swing_setup()`:
  1. Run all detectors, collect candidates
  2. Apply per-emiten adjustments (trendiness boost/penalty, holding_days override)
  3. Filter by per-setup `PER_SETUP_MIN_Q` map (counter-trend gets -10)
  4. Sort by quality DESC, tie-break by priority map → return best
- **Defensive guards** in `core/swing_helpers.py:_swing_sltp`:
  - SL must be < entry untuk bullish (fallback ke entry - 1.5×ATR kalau detector kasih invalid swing_lo)
  - TP2 must be > TP1 (fallback ke 2.5R kalau swing_hi/R2 just barely > TP1)
- **Engine validation (walkforward v13, 4 folds × 6mo)**:
  - 51 stocks broadcast universe: 1,368 trades, WR 54.9%, 9 CONSISTENT, 0 NEGATIVE
  - 84 stocks combined universe: 2,132 trades, WR 53.6%, 9 CONSISTENT, 0 NEGATIVE
  - Top 5 CONSISTENT setups: Pullback-Uptrend, EMA200-Bounce, Pocket-Pivot, Wyckoff-Spring, Golden-Cross

### Fundamental Scoring
- 0–100 scale: Valuation (P/E, P/B, PEG) + Profitability (ROE, Net Margin, ROA) + Health (D/E, Current Ratio) + Growth (EPS/Revenue CAGR)
- Graham Number calculated for margin of safety

### Backtest
- `core/backtest.py` : `run_backtest_json(code, period)` replays `detect_swing_setup` bar-by-bar
- **Chandelier trailing stop** (post v12 upgrade):
  - Phase 1 (entry → TP1): SL = original (detector swing_lo)
  - Phase 2 (TP1 → TP2): SL = max(entry, running_high - 3×ATR)
  - Phase 3 (TP2+):       SL = max(TP1, running_high - 2×ATR)
  - Per-bar updates `running_high`, ratchets only up
- **Per-setup MAX_HOLD**: respects `setup["holding_days"][1]` upper bound (e.g. Stage2-Breakout 90d, Pullback-Uptrend 15d). Falls back to global MAX_HOLD `{1y:22, 2y:30, 3y:44}` if detector tidak supply.
- **Weekly MTF + IHSG regime simulation** (post v6 fidelity fix):
  - `_build_weekly_indicators(df)`: resample daily → W-FRI weekly + EMA20/MACD/RSI for `mtf_data["Weekly"]`
  - `_load_ihsg_snapshot()` + `_ihsg_regime_at(ts)`: load `data/backtest_snapshots/IHSG.pkl` once, return regime label per bar (BULL_TREND/BEAR_TREND/SIDEWAYS/CORRECTION_UPTREND). Mirrors `core.market.get_market_regime()` logic.
  - Pre-fix: backtest passed `mtf_data={}` and `regime="UNKNOWN"` → Pullback-Uptrend `wk_up` hard-req silently never satisfied.
- Returns JSON-safe dict consumed by Telegram (`/backtest`, `/wfbt`)

### Tickers
- Yahoo Finance format with `.JK` suffix (e.g., `BBCA.JK`)

### Timezone
- All schedules in **WIB (Asia/Jakarta, UTC+7)**
- Market hours: 09:00–16:00 Mon–Fri

### SaaS Tier Gating

Feature access via `core.saas.can_use_X(user_id)` → bool. Current gates:
- `can_use_chart`, `can_use_fa`, `can_scan_all`, `can_use_swing`, `can_use_sizing`, `can_use_fascan`, `can_use_kalkulator`, `can_use_alert`, `can_use_watchlist`, `can_receive_broadcast` (semua Starter+); `can_use_backtest` (Pro only)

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
- Broadcast `telegram_bot/broadcast.py` scan **union** of `WATCHLIST_BROADCAST` (59 bandar/momentum) + `wl.get_all_personal_codes()` (semua personal saham dari Starter+/Pro user)
- Per-user filter sebelum kirim: alert code X cuma dikirim ke user yg memiliki X di (broadcast default ∪ personal)
- `wl.get_effective_codes(uid)` = `WATCHLIST_FLAT` + personal user ini (untuk `/today`, `/scan`)
- `wl.get_all_personal_codes()` = union personal dari semua user (no defaults — broadcast supplies default)
- `wl.get_all_active_codes()` = backward-compat = `WATCHLIST_FLAT` ∪ all personal codes
- **Dedup model (post v8 Opsi C)**: `broadcast_log` table dengan kolom `quality`. `broadcast_get_existing(date, code)` return entry quality tertinggi untuk (date, code). 1 alert per stock per hari. **Upgrade exception**: kalau quality baru ≥ existing + 15, kirim sebagai "🔼 UPGRADE: <code> setup naik" alert. Estimasi noise reduction 40-60% vs (sent_date, code, setup_type) dedup pre-fix.

### Universe Constants (`core/config.py`)

3 universe distinct, dipakai di context berbeda:

| Constant | Size | Used by |
|----------|-----:|---------|
| `WATCHLIST_FLAT` | 62 | `/scan`, `/regime`, `/fascreen`, `/today` (Free + Starter+ default), EOD digest 16:15, news fetcher, `core.market` regime detection |
| `WATCHLIST_BROADCAST` | 59 | Auto-broadcast 15-min scan only. Bandar/momentum stocks dengan σ 3-7%, turnover ≥Rp 10B/d, trending. Distinct dari WATCHLIST_FLAT karena setup engine perform jauh lebih baik di sini (validated v9: WR 54.9% vs 53.6% combined) |
| `ALL_IDX_STOCKS` | 149 | `/fa`, FA screener fallback, full-IDX backtest snapshots |

`WATCHLIST` sektor-grouped dict + `SEKTOR_MAP` untuk `/scan <sektor>` query.

### Reliability Patterns

- **yfinance retry**: `_yf_retry(fn, attempts=3, backoff=0.6)` di `core/data.py` wrap semua call
- **yfinance IHSG lag patch**: `_patch_ihsg_last_candle()` di `core/data.py` — `^JKSE` history endpoint lag ~1 hari. Append last candle dari `Ticker.fast_info` (OHLC + volume proxy dari avg 20d). Defensive: skip kalau `previous_close` mismatch atau fast_info error.
- **Persistent broadcast state**: `alerts.broadcast_log` table — mark-sent SEBELUM kirim, survive restart
- **DB migrations**: `core/migrations.py` pakai `PRAGMA user_version`. Modul call `run_migrations(DB_PATH, [(1, "name", fn_v1), (2, "name", fn_v2)])` saat load.
- **Auto-backup**: `core/backup.py::backup_all()` dipanggil di bot startup → copy semua DB ke `data/backups/<db>.YYYY-MM-DD`, rotasi 7 hari
- **Test isolation**: `tests/conftest.py` set `SIGNALBOT_DATA_DIR=/tmp/signalbot_test_data` SEBELUM import modul → tests ga pernah touch production DB. Semua DB module pakai `core.paths.db_path()` yang respect env var.

### Signal & Display Semantic Patterns

- **S/R filter at source**: `signal_engine.generate_signal()` + `analyze_sr()` return `support` hanya level `< price`, `resist` hanya `> price`. Sort: support descending (terdekat dulu), resist ascending. Prevent wrong-side levels reach downstream handlers.
- **SELL signal display**: Level dari signal engine selalu struktur bullish (SL<entry<TP) regardless of direction. Untuk SELL signal:
  - Telegram `format_signal_simple`: hide "Level Trading", show "🚪 Panduan Bearish" dengan resistance exit guidance
  - `/chart` caption: skip Entry/SL/TP section
  - `generate_full_chart(code, period, skip_levels=True)`: chart image ga render Entry zone/SL/TP lines/setup marker
- **`skip_levels` param**: universal gate di `generate_full_chart` untuk index (IHSG/^JKSE) + SELL signals. Handler detect via `is_index or is_bearish`.
- **Bearish pct sign**: format swing/broadcast pakai `fmt_pct()` auto-sign (no hardcoded `+`/`-` prefix) supaya bearish tampil `-10%` not `+-10%`.
- **SL/TP % reference (post v2.6 fix)**: `format_signal_simple` + `format_swing` calculate SL/TP percentage relative to **entry zone midpoint** (kalau ada), bukan current price. User real-world entry di zone — pre-fix display "-10.81% SL" misleading karena dari current price (real risk dari entry zone mid cuma -5.7%). Reference: `(ez_lo + ez_hi) / 2`.
- **MarkdownV2 escaping rules**:
  - `fmt_rupiah/fmt_pct/fmt_num` already return MarkdownV2-escaped strings — **JANGAN wrap dengan `esc()` lagi** (double-escape bug — bug ditemukan + di-fix di today.py, closing_digest.py, inline.py).
  - Command nama dengan underscore (e.g. `/signal_KODE`) di italic span harus escaped: `/signal\\_KODE` — kalau tidak, italic span gak ketutup → "can't find end of italic entity" BadRequest.
  - Float interpolation langsung ke MD2 message bahaya — `{score}/100` saat score=75.5 produces unescaped `.` → BadRequest. Cast ke int dulu: `int(round(score))`.
- **Qwen narrator caching**: `ai/regime_narrator.py` pakai TTL cache 10 menit + inflight lock supaya generation 10-30 detik di CPU ga block user request. Cache-miss → fire background task, user request return instant. Cache-hit next 10 menit.

### Scheduled Tasks (WIB)

**Telegram bot (production, Railway)** — registered via `app.job_queue` di `telegram_bot/main.py`:

| Time | Job | Audience |
|------|-----|----------|
| Every 15 min (09:00–16:00, Mon-Fri) | `run_swing_broadcast` — auto swing alert scan WATCHLIST_BROADCAST + personal | Starter+/Pro (`saas.get_broadcast_users()`) |
| Every 15 min | `portfolio_alert_job` — owner SL/TP proximity check | Owner |
| Every 15 min | `check_alerts_job` — personal price alerts trigger check | Per-user |
| 16:15 WIB Mon-Fri | `closing_digest_job` — top 5 setup brief, scan WATCHLIST_FLAT | All users (Free=preview top 3 + upgrade CTA, Starter+=full top 5) |

Discord-only schedules (currently inactive, kept di `discord_bot/cogs/tasks.py` untuk reference):

| Time | Task (Discord) |
|------|----------------|
| 07:30 | Daily tip |
| Mon 08:00 | Weekly lesson |
| Mon 08:30 | Weekly brief |
| 08:45 | Morning brief |
| 12:15 | Midday brief |
| 13:00 | Daily quiz |
| 16:15 | Closing brief (Discord version) |
| Every 30 min | Re-entry alert scan |

### News Sources
- Global: Reuters, Investing.com (RSS)
- Indonesia: CNBC ID, Bisnis.com, Kontan (RSS)
- Company news: yfinance news API

## Important Notes

- **Modular architecture** — `core/` is platform-agnostic (no Discord, no Telegram, no FastAPI deps). Future interfaces (mobile app, WhatsApp, LINE) should import from `core/` directly, mengikuti pola `discord_bot/` dan `telegram_bot/`. The web dashboard repo follows the same pattern
- **Educational purpose only** — bot includes disclaimer: not official investment advice
- **Data is delayed ~15 min** (yfinance free tier)
- All user-facing text and embeds are in **Indonesian (Bahasa Indonesia)**
- When modifying analysis logic: edit in `core/`, **both bots** (Discord + Telegram) automatically benefit; the dashboard repo picks it up on its next sync
- When modifying interface-specific UI: edit di folder interface-nya (`discord_bot/` atau `telegram_bot/`). Jangan taruh code platform-specific di `core/`
- **Telegram MarkdownV2 escaping**: karakter `_*[]()~`> #+-=|{}.!` WAJIB di-escape pakai `\`. Pakai helper `esc()` dari `telegram_bot/formatting.py`. Kalau pesan error dengan "can't find end of italic entity", biasanya ada `~` atau `_` yang belum di-escape
- **Telegram HTML escaping**: lebih mudah dari MarkdownV2 — tag yg didukung cuma `<b>`, `<i>`, `<code>`, `<pre>`, `<a>`. User-input (notes, code, dll) WAJIB di-`html.escape()` sebelum disisipkan ke template HTML. Kalau tidak, karakter `<` atau `&` dari user input bakal bikin parse error
- **Jangan wipe production DB saat testing!** Tests HARUS isolated via `SIGNALBOT_DATA_DIR` env var. Contoh berbahaya: `from core.portfolio import clear_all_positions; clear_all_positions()` tanpa set env var → hapus DB user beneran. Kalau nambah DB module baru, pakai `core.paths.db_path(filename)` bukan hardcoded path
- **Running tests**: `pytest tests/ -q`. Conftest set `SIGNALBOT_DATA_DIR=/tmp/signalbot_test_data` otomatis. **213 tests, ~5 detik**, no network. Per-detector tests at `tests/test_swing_setups.py` (positive trigger + negative skip per setup; 5 new setups added 2026-05-10).
- **DB backup**: otomatis dijalankan saat `python -m telegram_bot.main` startup via `core.backup.backup_all()`. Restore manual: `cp data/backups/portfolio.db.YYYY-MM-DD data/portfolio.db`
