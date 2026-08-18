# 🤖 Orion Alpha v3.0

> **Quantitative swing-trading engine untuk saham Bursa Efek Indonesia (BEI/IDX)** — Telegram-first bot dengan 15 algoritmik setup detector, backtest walkforward, dan AI-powered analysis.

[![Telegram](https://img.shields.io/badge/Telegram-orion__idx__bot-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/orion_idx_bot)
[![Discord](https://img.shields.io/badge/Discord-Community-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discord.gg/rSAPFDgewe)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-220_passed-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)
![Version](https://img.shields.io/badge/version-3.0-00D4AA?style=for-the-badge)
![License](https://img.shields.io/badge/license-MIT-green?style=for-the-badge)

<p align="center">
  <b>
    <a href="https://t.me/orion_idx_bot">📱 Try the Bot</a> ·
    <a href="https://discord.gg/rSAPFDgewe">💬 Join Discord</a> ·
    <a href="docs/strategy.md">📊 Strategy Docs</a> ·
    <a href="docs/backtest.md">🧪 Backtest Report</a>
  </b>
</p>

---

## 🎯 What is Orion Alpha?

Orion Alpha adalah **automated swing-trading signal system** untuk saham Indonesia yang:

- 🔬 Menjalankan **15 algoritmik setup detector** (Donchian, VCP, Wyckoff Spring, Stage 2, dll) setiap 15 menit
- 📊 Menghasilkan sinyal **BUY/SELL/NETRAL** dengan Entry Zone, Stop Loss, dan Take Profit yang presisi
- 🇮🇩 Menggunakan **fraksi harga resmi BEI** (tick size) untuk semua level trading
- 🧪 Divalidasi melalui **4-fold walkforward backtest** pada 1,000+ trade historis
- 🤖 Dilengkapi **AI analysis** (Gemini 2.5 Flash + Qwen 3B lokal)

**0 setup NEGATIVE** across semua walkforward fold — setiap detector punya edge positif yang terukur.

---

## ✨ Key Features

| Kategori | Fitur |
|----------|-------|
| 🔍 **Swing Engine** | 15 active setup detectors: Pullback-Uptrend, Donchian, VCP, EMA200-Bounce, Wyckoff-Spring, Pocket-Pivot, Stage2-Breakout, High-Tight-Flag, dll — [full methodology](docs/strategy.md) |
| 📊 **Technical Analysis** | RSI, MACD, Bollinger Band, EMA (20/50/100/200), Supertrend, Ichimoku, ADX, ATR, OBV, MFI, CMF, Stochastic, PSAR |
| 📈 **Chart Engine** | TradingView-style candlestick, Entry/SL/TP zones, pattern shading, setup trigger marker, watermark |
| 🇮🇩 **IDX Tick Size** | Semua level dibulatkan sesuai aturan fraksi harga BEI (Rp 1/2/5/10/25) |
| 🧮 **Fundamental** | Scoring 0–100 (Valuasi, Profitabilitas, Kesehatan, Growth) + Graham Number |
| 🔬 **Backtest** | Historical simulation swing engine + walkforward (rolling OOS) + 3-phase chandelier trailing stop |
| 🔔 **Auto Broadcast** | Swing alert setiap 15 menit jam bursa + closing digest harian (Starter+/Pro) |
| 💼 **Portfolio** | Track posisi, fee 0.15% auto, equity breakdown, win rate, journal, XLSX export |
| 🤖 **AI Agents** | Orion Alpha AI (analisis), Portfolio AI (natural language trading), Content AI (draft konten) |
| 📰 **News** | RSS global (Reuters, Investing.com) + Indonesia (CNBC, Bisnis, Kontan) |
| 💳 **SaaS Tiers** | Free (3 signal/hari) · Starter Rp 49k · Pro Rp 99k |

---

## 🔬 How It Works

```
User: /signal BBCA
         │
         ▼
┌─────────────────────────────────────────────────────┐
│  Signal Engine (core/signal_engine.py)               │
│                                                      │
│  1. Fetch OHLCV data (yfinance + proxy)              │
│  2. Calculate 13+ technical indicators               │
│  3. Run 15 swing setup detectors (quality 0-100)     │
│  4. Compute S/R levels from peaks/troughs            │
│  5. Determine trend state (Bull/Bear/Range)          │
│  6. Generate Entry Zone, SL, TP1-TP3 (tick-rounded)  │
│  7. Score overall signal (BUY/SELL/NETRAL)            │
│                                                      │
│  Output: signal dict + chart PNG + formatted text     │
└─────────────────────────────────────────────────────┘
         │
         ▼
   Telegram / Discord / Web Dashboard
```

---

## 🤖 Telegram Bot Commands

### 📌 Getting Started
```
/start        Welcome + quick links
/tutorial     Walkthrough 5-step interaktif
/help         Menu bantuan dengan tombol kategori
/ping         Latency check
/status       Plan + kuota harian
/upgrade      Info paket + metode bayar
```

### 📊 Analisis (Free — 3 signal/hari)
```
/signal KODE  Analisis lengkap + tombol [Chart/S&R/FA/Detail/News]
/today        Top 5 setup digest (scan watchlist)
/price KODE   Harga terkini
/ihsg         IHSG + makro (USDIDR/Gold/Oil)
/regime       Kondisi pasar (Bull/Bear/Sideways) + AI narrative
/scan [sektor] Scan watchlist (tombol 10 sektor)
/news [sumber] Berita pasar (tombol Global/ID)
```

### 💎 Starter+ (Rp 49k/bulan)
```
/chart KODE [tgl]  Full chart PNG + Entry/SL/TP + pattern zones
/fa KODE           Fundamental scoring (PE/PB/ROE/Graham)
/swing KODE        Swing screener 15 setup + quality score
/sizing KODE       Position sizing kalkulator
/fascan            Top 10 undervalue dari watchlist
/fascreen          Custom FA filter (pe<15 roe>15 score>60)
/kalkulator        Avg Down/Up/Position Size/Avg Porto
/alert             Personal price alert (custom trigger)
/watchlist         Watchlist pribadi (max 50 saham)
/edu [topik]       Materi edukasi + kamus 30+ istilah
```
> *Plus: Auto swing broadcast 15-menit + Closing digest 16:15 WIB*

### ⚡ Pro (Rp 99k/bulan)
```
/backtest KODE [1y/2y/3y]  Historical simulation
/wfbt KODE                 Walkforward (rolling OOS) backtest
/share KODE                Generate PNG signal card untuk sosmed
                           + Unlimited signal/scan/chart
```

### 👤 Owner Tools
```
/portfolio    Portfolio AI — catat/tutup posisi natural language
/debrief      Trade stats: win rate, profit factor, per-setup
/export       Portfolio XLSX (formatted, color-coded)
/prefs        Edit defaults (modal, risk%, fee, chart period)
/ai           Orion Alpha AI chat
/content      Content AI (draft post)
/trading      Trading framework mode
```

<details>
<summary>💬 Portfolio AI Example Commands</summary>

```
/portfolio
beli BBCA 10 lot 9400 sl 9200 tp1 9700 tgl 15 April
beli TLKM 5 lot 3200 tgl 2026-04-10
tutup BBCA di 9700 tgl 20 April
portofolio ku gimana?
riwayat trade
```
Regex parser deteksi command terstruktur instan (tanpa LLM) → respons <100ms.
</details>

---

## 🔔 Auto Broadcast Schedule (WIB)

| Waktu | Event | Platform |
|-------|-------|----------|
| 09:00–16:00 (tiap 15m) | Swing signal broadcast | Telegram (Starter+/Pro) |
| 09:00–16:00 (tiap 15m) | Price alert checker | Telegram |
| 09:00–16:00 (tiap 15m) | Portfolio SL/TP proximity | Telegram (Owner) |
| 16:15 | Closing digest (top 5 setup) | Telegram (all users) |

---

## 🏗 Architecture

```
┌─────────────────┐                          ┌──────────────────┐
│ telegram_bot/   │                          │  discord_bot/    │
│ (primary)       │                          │  (Cogs, ref)     │
└────────┬────────┘                          └────────┬─────────┘
         │                                            │
         └────────────────────┬───────────────────────┘
                              ▼
                        ┌──────────┐
                        │  core/   │ ← Platform-agnostic engine
                        └──────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
        signal_engine    swing_setups     backtest
        (orchestrator)   (15 detectors)   (simulator)
```

Core engine berdiri sendiri tanpa dependency ke platform apapun. Telegram, Discord, dan Web dashboard semuanya konsumsi dari `core/`.

---

## ⚙️ Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/gencode22/orion-alpha.git
cd orion-alpha
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure `.env`

```bash
cp .env.example .env
```

```env
# Required
TELEGRAM_TOKEN=your_bot_token_from_botfather
OWNER_TELEGRAM_ID=123456789

# Optional: AI features
GEMINI_API_KEY=your_gemini_key      # dari ai.google.dev

# Optional: Yahoo Finance proxy (untuk VPS yang di-block)
YF_PROXY_BASE=https://your-worker.workers.dev
YF_PROXY_SECRET=optional_shared_secret

# Optional: Discord
DISCORD_TOKEN=your_discord_token
```

> **Cara dapat Telegram token:** Buka Telegram → cari `@BotFather` → kirim `/newbot` → copy token.

### 3. Run

```bash
# Telegram bot saja:
python -m telegram_bot.main

# Semua service:
./run.sh
```

### 4. Test

```bash
pytest tests/ -q    # 220 tests, ~5s, no network required
```

---

## 📁 Project Structure

```
orion-alpha/
├── core/                        # Analysis engine (platform-agnostic)
│   ├── signal_engine.py         # 🎯 generate_signal() — main orchestrator
│   ├── swing.py                 # Swing setup dispatcher + SL/TP calculator
│   ├── swing_setups.py          # 15 active + 10 dormant setup detectors
│   ├── data.py                  # yfinance wrappers + IDX tick size rounding
│   ├── yf_proxy.py              # Cloudflare Worker proxy untuk yfinance
│   ├── indicators.py            # RSI, MACD, BB, ATR, Ichimoku, dll
│   ├── patterns.py              # Chart pattern detection (Cup&Handle, Flag)
│   ├── market.py                # IHSG regime, confluence, adaptive weights
│   ├── fundamental.py           # FA scoring + Graham Number
│   ├── backtest.py              # Historical simulation + walkforward
│   ├── charts.py                # Matplotlib chart renderers (TV-style)
│   ├── config.py                # Watchlist, env, timezone
│   ├── tier_config.py           # SaaS tier pricing & features (SSOT)
│   ├── cache.py                 # TTLCache dengan target_date support
│   ├── portfolio.py             # Position tracker + fee-adjusted P&L
│   ├── alerts.py                # Price alerts + broadcast log
│   ├── watchlist.py             # Personal watchlist CRUD
│   ├── journal.py               # Signal journal + setup memory
│   ├── prefs.py                 # Per-user preferences
│   ├── saas.py                  # Tier gating logic
│   ├── migrations.py            # DB versioning (PRAGMA user_version)
│   ├── backup.py                # Auto-backup DB harian
│   └── paths.py                 # Data dir resolver (test-isolatable)
│
├── ai/                          # LLM agents
│   ├── agent.py                 # Orion Alpha AI (general analysis)
│   ├── portfolio_agent.py       # Portfolio AI (owner-mode)
│   ├── portfolio_parser.py      # Regex fast-path parser
│   ├── content_agent.py         # Content writer for social
│   ├── trading_agents.py        # Trading frameworks
│   ├── swing_explainer.py       # Deterministic swing narration
│   ├── threads_writer.py        # Qwen 3B content generator
│   └── regime_narrator.py       # Qwen 3B /regime interpretation
│
├── telegram_bot/                # Primary interface
│   ├── main.py                  # Entry point (long-polling)
│   ├── broadcast.py             # Auto swing alert 15-menit
│   ├── loading.py               # Loading UX helper
│   └── handlers/                # 18 handler modules
│       ├── basic.py             # /start /help /upgrade
│       ├── signal.py            # /signal /chart /price /ihsg
│       ├── market.py            # /regime /scan
│       ├── fundamental.py       # /fa /news
│       ├── analysis.py          # /swing /sizing /fascan /backtest
│       ├── screener.py          # /fascreen
│       ├── alerts.py            # /alert personal
│       ├── watchlist.py         # /watchlist personal
│       ├── portfolio_chat.py    # /portfolio + inline buttons
│       ├── debrief.py           # /debrief stats
│       ├── export.py            # /export XLSX
│       ├── prefs.py             # /prefs
│       ├── calculator.py        # /kalkulator
│       ├── edu.py               # /edu + kamus
│       ├── tutorial.py          # 5-step walkthrough
│       ├── ai_chat.py           # AI mode router
│       ├── content_chat.py      # /content
│       ├── trading_chat.py      # /trading
│       ├── group.py             # Group chat → DM forward
│       └── admin.py             # /addpremium /checkuser
│
├── discord_bot/                 # Discord (Cogs, reference impl)
│   ├── main.py · bot.py
│   └── cogs/ (10 cogs)
│
├── tests/                       # 220 pytest tests (pure, no network, ~5s)
├── docs/                        # Strategy docs + PDF generators
├── data/                        # SQLite DBs + daily backups (auto-generated)
├── requirements.txt
├── .env.example
├── run.sh                       # tmux launcher
└── README.md
```

---

## 🛡 Reliability

| Feature | Detail |
|---------|--------|
| **Auto-backup** | Semua SQLite di-copy ke `data/backups/` saat startup, rotasi 7 hari |
| **yfinance retry** | 3x exponential backoff + Cloudflare Worker proxy support |
| **Broadcast state** | Alert ga double-send setelah bot restart (persistent log) |
| **Test isolation** | Tests jalan di temp dir, production DB aman |
| **DB migrations** | Schema versioning via `PRAGMA user_version` |
| **Thread safety** | Global `_yf_lock` serialisasi yfinance requests |

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|------------|
| Core | Python 3.10+, pandas, NumPy |
| Telegram | python-telegram-bot 21+ (long-polling, inline keyboards) |
| Discord | discord.py 2.3+ (Cogs pattern) |
| AI | Google Gemini 2.5 Flash + Ollama/Qwen 2.5 3B |
| Data | yfinance (OHLCV IDX, ~15min delay) |
| Charts | matplotlib, mplfinance |
| Database | SQLite × 5 DBs (portfolio, alerts, prefs, signals, watchlist) |
| Export | openpyxl (XLSX with formatting) |
| Testing | pytest (220 tests, ~5s, no network) |
| Timezone | pytz (Asia/Jakarta / WIB) |

---

## 📋 Changelog

### v3.0 — IDX Tick Size Precision & Historical Charts
- 🇮🇩 **Fraksi harga resmi BEI** — Entry/SL/TP dibulatkan sesuai tick size (Rp 1/2/5/10/25)
- 📅 **Historical chart fix** — `/chart KODE tanggal` mengevaluasi sinyal berdasarkan tanggal historis
- 🧪 220 pytest tests (100% pass)

### v2.6 — Engine v9 (15 Setup Detectors)
- 🎯 15 active swing detectors (5 added: Wyckoff-Spring, Pocket-Pivot, HL-Reversal, HTF, Stage2)
- 🛡 3-phase chandelier trailing stop
- ⏱ Per-setup MAX_HOLD dari backtest
- 📊 0 NEGATIVE setup across 4-fold walkforward

<details>
<summary>📜 Older versions</summary>

### v2.5.3 — Landing Pages & UX
- Full copy rewrite 5 halaman, mobile UX audit, audience cards, 15-min data delay disclaimer

### v2.4.0 — IHSG /regime & Signal Semantics
- TA summary section, auto IHSG chart, Qwen 3B interpretation, SELL signal bearish guidance, dashboard redesign

### v2.3.0 — Smart Entry/Exit & UI Overhaul
- Entry Now validation (8 criteria), SL safety cap, TP1 resistance-first, TradingView-style charts, /share card, /threads content AI

### v2.2.0 — Portfolio & Automation
- Portfolio tracker (fee, equity, P&L), personal price alert, watchlist, trade debrief, XLSX export, 161 tests

### v2.1.0 — Orion Alpha Launch
- Telegram bot MVP, modular core/ refactor, 20 swing setups (pre-cleanup)

</details>

---

## ⚠️ Disclaimer

> **Bot ini untuk edukasi saja.** Sinyal **bukan rekomendasi investasi**. Selalu lakukan riset sendiri (DYOR) sebelum mengambil keputusan investasi. Data delay ~15 menit (yfinance free tier).

---

## 📄 License

MIT License — feel free to fork & modify.
