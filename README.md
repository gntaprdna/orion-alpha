# 🤖 Orion v2.3.0

> Bot analisis teknikal & fundamental saham Bursa Efek Indonesia (BEI/IDX) — **Telegram-first**, plus Discord bot & Web dashboard. Dulu dikenal sebagai SignalBot IDX.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)
![Telegram](https://img.shields.io/badge/python--telegram--bot-21+-2CA5E0?style=flat&logo=telegram&logoColor=white)
![discord.py](https://img.shields.io/badge/discord.py-2.3+-5865F2?style=flat&logo=discord&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat&logo=fastapi&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-161_tests-0A9EDC?style=flat&logo=pytest&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green?style=flat)

---

## 🌟 Highlights v2.3.0

**Signal engine — Smarter entry/exit:**
- 🎯 **Entry Now validation** — 8 criteria (RSI, BB, MACD, volume, EMA stack, volatility, trend) untuk decide pullback vs entry current
- 🛡 **SL safety cap universal** — max 2.5×ATR atau 6% dari entry, configurable via `/prefs`
- 📈 **TP1 resistance-first** — prioritize level teknikal dalam 1.5R–6R, fallback 2R/3R smart
- 🔒 **Zone validation** — SL wajib di luar entry zone (bullish: below, bearish: above)
- ⚡ **Trigger bar tracking** — marker `▲` di chart nempel di bar where setup actually triggered (5 setup: Golden-Cross, Breakout-Volume, Supertrend-Flip, Donchian-Break, 52W-High-Break)

**UI/UX overhaul:**
- 📊 **Chart full overhaul TradingView-style** — solid teal/slate candles, right-side Y-axis, floating price badge, EMA legend, setup marker dgn quality score, pattern zone shading, watermark
- 💼 **Portfolio clean view** — equity breakdown dengan progress bar ▰▱, Opsi A ringkas (1 baris/trade), pagination + filter + period selector
- 🎨 **Share card dark/light toggle** — `/prefs set share_theme dark|light`, 1080×1350 Instagram-friendly
- 🚨 **Upgrade page refreshed** — plan cards dengan divider ━━━, cleaner hierarchy

**New features:**
- 🎨 **`/share`** — generate PNG kartu signal buat forward ke Threads/IG/grup
- ✍️ **`/threads`** — draft konten Threads pakai Qwen 3B lokal (Morning Brief, Closing, Edu Tip, Swing Alert, Custom)
- 🔔 **Price alert + personal watchlist** — moved to **Pro tier** (Rp 99k/bln)
- 💬 **Admin DM button** di /upgrade — tap langsung buka chat admin
- 📅 **Trade date override** — catat trade lampau dengan `tgl 15 april 2026`

**Reliability:**
- 🔁 **yfinance auto-retry** 3× exponential backoff
- 📝 **Structured error logging** — detect stage mana gagal (df_full/df_display/signal/exception)
- ♻️ **Auto-retry di handler** — kalau yfinance hiccup, retry sekali sebelum give up
- 🧪 **161 unit test** — semua pure-fn, no network, <4s runtime

---

## 🌟 Highlights v2.2.0

- 🤖 **Telegram bot matang** — 20+ commands, inline keyboards di semua fitur, owner-mode AI chat
- 💼 **Portfolio tracker lengkap** — catat posisi, fee 0.15% buy/sell, equity breakdown dengan progress bar
- 🔔 **Personal price alert** — set custom trigger `BBCA >9500`, checker otomatis tiap 15 menit
- ⭐ **Watchlist pribadi** — tambah saham diluar 62 default, broadcast auto-filter per user
- 📊 **Trade debrief** — win rate, avg R:R, per-setup breakdown dari riwayat trade
- 📤 **Export XLSX** — portfolio ke Excel dengan formatting rapi (fee, P&L, color code)
- 🎓 **Tutorial interaktif** — onboarding 5-step untuk user baru
- 🛡 **Auto-backup DB harian** + retry yfinance + test isolation

---

## ✨ Fitur Utama

| Kategori | Fitur |
|----------|-------|
| 📊 **Teknikal** | RSI, MACD, Bollinger Band, EMA, Supertrend, Ichimoku, ADX, ATR, OBV, MFI, CMF, Stochastic, PSAR |
| 🔍 **Swing Screener** | 20 setup otomatis: VCP, Donchian, Pullback, Flat Base, Cup & Handle, Flag, 52W High Break, dll |
| 📈 **Chart** | Candlestick putih-bersih, Full Chart dengan Entry/SL/TP, Pattern Chart |
| 🧮 **Fundamental** | Scoring 0–100 (Valuasi, Profitabilitas, Kesehatan, Growth) + Graham Number |
| 🔬 **Strategy Lab** | Backtest 11 strategi TA dengan biaya IDX realistis + 3-phase trailing stop |
| 🔔 **Alert Otomatis** | Swing broadcast setiap 15 menit (Pro users) + personal price alert custom |
| 💼 **Portfolio Tracker** | Track posisi dgn fee, equity breakdown, win rate, journal, CSV/XLSX export |
| 🤖 **AI Agents** | Orion AI (analisis), Portfolio AI (kelola trade natural language), Content AI |
| 📰 **News** | RSS global (Reuters, Investing.com) + Indonesia (CNBC, Bisnis.com, Kontan) |
| 📚 **Edukasi** | 30 topik, kamus 30+ istilah trading |
| 🌐 **Web Dashboard** | Real-time 60 saham + backtest interaktif + equity curve |
| 💳 **SaaS Tiers** | Free / Starter (Rp 49k) / Pro (Rp 99k) — feature gating built-in |

---

## 🤖 Telegram Bot

### Quick Start

1. Buat bot via [@BotFather](https://t.me/BotFather) → `/newbot` → copy token
2. Isi `TELEGRAM_TOKEN` + `OWNER_TELEGRAM_ID` di `.env`
3. Jalankan: `python -m telegram_bot.main`
4. Ketik `/start` di bot untuk mulai, atau `/tutorial` untuk walkthrough 5-step

### Commands (20+)

**📌 Onboarding & Basic**
```
/start        Welcome + quick links
/tutorial     Walkthrough 5-step untuk user baru
/help         Menu bantuan dengan tombol kategori
/ping         Latency check
/status       Plan + kuota pemakaian
/upgrade      Info paket Starter/Pro + metode bayar
```

**📊 Analisis Saham (Free — 5 signal/hari)**
```
/signal KODE  Analisis lengkap + tombol [Chart/S&R/FA/Detail/News]
/price KODE   Harga terkini
/ihsg         IHSG + makro (USDIDR/Gold/Oil)
/regime       Kondisi pasar (Bull/Bear/Sideways)
/scan [sektor] Scan watchlist (tombol 8 sektor)
/news [sumber] Berita pasar (tombol Global/ID)
```

**💎 Starter+ (Rp 49k/bulan)**
```
/chart KODE   Full chart PNG dengan Entry/SL/TP + pattern
/fa KODE      Fundamental analysis (PE/PB/ROE/Graham)
/swing KODE   Swing screener 20 setup + quality score
/sizing KODE  Position sizing kalkulator
/fascan       Scan top 10 undervalue dari watchlist
/fascreen     Custom FA filter (pe<15 roe>15 score>60)
/kalkulator   Avg Down / Up / Position Size / Avg Porto
/alert        Personal price alert (set trigger custom)
/watchlist    Watchlist pribadi (max 50 saham di luar 62 default)
/edu [topik]  Materi edukasi + kamus
```

**⚡ Pro (Rp 99k/bulan)**
```
/backtest KODE [1y/2y/3y]  Historical simulation swing engine
                             + Auto swing broadcast 15 menit jam bursa
                             + Unlimited signal/scan/chart
```

**👤 Owner-only (private)**
```
/portfolio    Mode Portfolio AI — catat/tutup posisi natural language
              → 💼 Equity breakdown + progress bar alokasi Cash/Open
              → 💹 Realized + 📊 Floating P&L
              → Fee 0.15% buy/sell auto-deducted
/debrief      Trade stats: win rate, profit factor, best/worst, per-code
/export       Portfolio XLSX dengan formatting (bold header, P&L color)
/prefs        Edit default (modal, risk%, fee rate, chart period, dll)
/ai           Mode Orion AI umum (chat analisis saham natural)
/content      Mode Content AI (draft post channel)
/trading      Mode Trading framework
```

### Contoh Command Portfolio AI

```
/portfolio
beli BBCA 10 lot 9400 sl 9200 tp1 9700 tgl 15 April
beli TLKM 5 lot 3200 tgl 2026-04-10
tutup BBCA di 9700 tgl 20 April
portofolio ku gimana?
riwayat trade
BBCA posisiku evaluasi
```

Regex parser deteksi command terstruktur instan (tanpa LLM) → operasi catat/tutup respons <100ms walau Gemini rate limit.

### Inline Keyboards Everywhere

- `/signal` → [⚡ Swing] [📈 Chart] [💰 FA] [📊 Detail] [📰 News]
- `/portfolio` → [📊 Portofolio] [📋 Riwayat] [➕ Cara Beli] [✖️ Cara Tutup] [📤 Export] [🔄 Reset]
- `/alert` / `/watchlist` → konfirmasi destructive ops ("yakin hapus semua?")

### Auto Broadcast (Pro users)

Setiap 15 menit jam bursa (09:00–16:00 WIB Senin-Jumat):
- Scan 62 default + semua kode dari watchlist pribadi Pro users
- Setup dengan quality ≥ 65 → alert otomatis ke DM
- Tombol **[🤔 Jelasin kenapa]** — narasi deterministic reasoning + bias challenge + action item
- Per-user filter: alert saham personal cuma kekirim ke user yg add saham tsb

---

## 🌐 Web Dashboard

FastAPI di `http://localhost:8000`:
- Tabel 60 saham watchlist dengan signal real-time
- Score 0–100 & Confluence 0–12 · Filter per sektor, sort per kolom
- Data makro: IHSG, USD/IDR, Gold, Oil
- Market Regime: BULL / BEAR / KOREKSI / SIDEWAYS
- **Backtest interaktif** dengan equity curve + per-trade chart
- Auto-refresh setiap 5 menit

---

## 📋 Discord Commands (37)

```
!signal [KODE]           Full TA: 12 indikator + scoring + SL/TP
!chart [KODE] [period]   Candlestick chart PNG
!sr [KODE]               Support & Resistance
!mtf [KODE]              Multi-Timeframe (Daily/Weekly/4H)
!scan [sektor]           Scan 60 saham watchlist
!swing [KODE]            Swing screener 20 setup
!fa [KODE]               Analisis fundamental scoring 0-100
!compare [K1] [K2]       Perbandingan fundamental 2 saham
!fascan                  Scan undervalue seluruh watchlist
!lab [KODE] [period]     Strategy Lab backtest 11 strategi
!backtest [KODE] [period] Historical simulation 3-phase trailing
!volume [KODE]           Scan volume spike
!dividend [KODE]         Info dividen lengkap
!regime                  Kondisi pasar IHSG
!sizing [KODE] [modal]   Position sizing
!news [KODE/global/id]   Berita pasar & emiten
!edu [topik]             30 topik edukasi
!replay [KODE]           Validasi akurasi sinyal historis
!help                    Daftar lengkap 37 commands
```

---

## 🏗 Arsitektur

```
┌─────────────────┐   ┌──────────────────┐   ┌─────────────┐
│ telegram_bot/   │   │  dashboard/      │   │   bot.py    │
│ (primary)       │   │  (Web API)       │   │  (Discord)  │
└────────┬────────┘   └────────┬─────────┘   └──────┬──────┘
         │                     │                    │
         └──────────┬──────────┴────────────────────┘
                    ▼
              ┌──────────┐
              │  core/   │ ← satu analysis engine,
              └──────────┘   platform-agnostic
```

3 interface, 1 engine. Tambah fitur analisis di `core/` → semua interface otomatis dapat.

---

## ⚙️ Setup

### 1. Clone & Install

```bash
git clone https://github.com/gencode22/signalbot-idx.git
cd signalbot-idx
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Konfigurasi `.env`

```bash
cp .env.example .env
```

Minimum untuk Telegram bot:
```env
TELEGRAM_TOKEN=your_bot_token_from_botfather
OWNER_TELEGRAM_ID=123456789         # UID lu (dari @userinfobot)

# Opsional AI features
GEMINI_API_KEY=your_gemini_key      # dari ai.google.dev

# Opsional Discord / Dashboard
DISCORD_TOKEN=your_discord_token
```

**Cara dapat Telegram token:** buka Telegram → cari `@BotFather` → kirim `/newbot` → copy token.

### 3. Jalankan

**Telegram saja:**
```bash
python -m telegram_bot.main
```

**Semua service:**
```bash
./run.sh
```

Atau terpisah di tmux panels:
```bash
python bot.py                                                 # Discord
uvicorn dashboard.server:app --host 127.0.0.1 --port 8000     # Dashboard
python -m telegram_bot.main                                   # Telegram
```

---

## 📁 Struktur Project

```
signalbot-idx/
├── core/                       # Analysis engine (platform-agnostic)
│   ├── config.py               # WATCHLIST, env, timezone
│   ├── data.py                 # yfinance wrappers + retry
│   ├── indicators.py           # RSI, MACD, BB, ATR, dll
│   ├── patterns.py             # Chart pattern detection
│   ├── market.py               # Regime, confluence, adaptive weights
│   ├── swing.py                # 20 setup orchestrators
│   ├── swing_setups.py         # Detector per setup
│   ├── fundamental.py          # FA scoring + Graham Number
│   ├── signal_engine.py        # generate_signal (HUB)
│   ├── backtest.py             # Historical simulation
│   ├── charts.py               # matplotlib chart renderers
│   ├── journal.py              # Signal journal + setup memory
│   ├── portfolio.py            # Position tracker + fee-adjusted P&L
│   ├── alerts.py               # Price alerts + broadcast log
│   ├── watchlist.py            # Personal watchlist CRUD
│   ├── prefs.py                # Per-user preferences
│   ├── cache.py                # TTLCache
│   ├── migrations.py           # DB versioning (PRAGMA user_version)
│   ├── backup.py               # Auto-backup DB harian
│   ├── paths.py                # Data dir resolver (test-isolatable)
│   └── saas.py                 # Tier gating
├── ai/                         # Gemini + Ollama LLM agents
│   ├── agent.py                # Orion AI (general)
│   ├── portfolio_agent.py      # Portfolio AI (owner)
│   ├── portfolio_parser.py     # Regex fast-path
│   ├── content_agent.py        # Content writer
│   ├── trading_agents.py       # Trading frameworks
│   └── swing_explainer.py      # Deterministic narrasi swing
├── telegram_bot/
│   ├── main.py                 # Entry point (polling)
│   ├── broadcast.py            # Auto swing alert 15-menit
│   ├── loading.py              # Loading UX helper
│   └── handlers/
│       ├── basic.py            # /start /help /tutorial
│       ├── signal.py           # /signal /chart /price /ihsg
│       ├── market.py           # /regime /scan
│       ├── fundamental.py      # /fa /news
│       ├── analysis.py         # /swing /sizing /fascan /backtest
│       ├── screener.py         # /fascreen
│       ├── alerts.py           # /alert personal
│       ├── watchlist.py        # /watchlist personal
│       ├── portfolio_chat.py   # /portfolio + inline buttons
│       ├── debrief.py          # /debrief stats
│       ├── export.py           # /export XLSX
│       ├── prefs.py            # /prefs configurable defaults
│       ├── calculator.py       # /kalkulator
│       ├── edu.py              # /edu + kamus
│       ├── tutorial.py         # 5-step walkthrough
│       ├── ai_chat.py          # Mode router (Orion/Portfolio/Content/Trading)
│       ├── content_chat.py     # /content
│       ├── trading_chat.py     # /trading
│       ├── group.py            # Group chat → DM forward
│       └── admin.py            # /addpremium /checkuser
├── dashboard/                  # FastAPI + Jinja2
├── bot.py                      # Discord interface
├── tests/                      # 134 pytest tests (pure fn, no network)
│   ├── test_alerts.py
│   ├── test_calculator.py
│   ├── test_debrief.py
│   ├── test_equity.py
│   ├── test_fees.py
│   ├── test_portfolio_parser.py
│   ├── test_prefs.py
│   ├── test_screener.py
│   ├── test_swing_explainer.py
│   ├── test_watchlist.py
│   └── test_cache.py
├── data/                       # SQLite DB + auto-backup (auto-generated)
│   └── backups/                # Daily snapshots (rotated 7 hari)
├── run.sh                      # tmux launcher semua service
├── requirements.txt
├── .env.example
├── CLAUDE.md                   # Arsitektur detail
└── README.md
```

---

## 🛡 Reliability

- **Auto-backup harian** — semua SQLite di-copy ke `data/backups/` saat bot startup, rotasi 7 hari
- **yfinance retry** — 3x exponential backoff buat hindari bot crash saat API hiccup
- **Persistent broadcast state** — alert ga double-send setelah bot restart
- **Test isolation** — tests jalan di `/tmp/signalbot_test_data/`, produksi DB aman
- **DB migrations** — schema versioning via `PRAGMA user_version`, safe ALTER ke depan

---

## 🕐 Jadwal Otomatis (WIB)

| Waktu | Tugas | Platform |
|-------|-------|----------|
| 07:30 | Tip Pagi harian | Discord |
| 08:00 Senin | Weekly Lesson | Discord |
| 08:30 Senin | Weekly Fundamental Brief | Discord |
| 08:45 | Morning Brief (IHSG, makro, top pick) | Discord |
| 09:15 & 15:45 | Auto Signal Scan (top 5 BUY) | Discord |
| 09:00–16:00 tiap 15 min | Swing broadcast (Pro users) | **Telegram** |
| 09:00–16:00 tiap 15 min | Price alert checker | **Telegram** |
| 09:00–16:00 tiap 15 min | Breakout alert scan | Discord |
| 09:00–16:00 tiap 15 min | Portfolio SL/TP proximity alert | **Telegram** (owner) |
| 12:15 | Midday Brief | Discord |
| 16:15 | Closing Brief | Discord |
| 16:30 | Evaluasi Journal | Discord |

---

## 🛠 Tech Stack

- **Python 3.10+** · async stack
- **python-telegram-bot 21+** · long-polling, inline keyboards, job queue
- **discord.py 2.3+** · Discord bot framework
- **FastAPI + uvicorn + Jinja2** · web dashboard
- **google-genai + ollama** · AI agents (Gemini 2.5 Flash + Qwen 2.5 3B fallback)
- **yfinance** · OHLCV data IDX (delay ~15 menit)
- **pandas / numpy** · kalkulasi indikator
- **matplotlib / mplfinance** · chart PNG
- **openpyxl** · XLSX export dengan formatting
- **SQLite + PRAGMA user_version** · 5 DB terpisah (portfolio, alerts, prefs, signals, watchlist)
- **pytest** · 134 unit test (pure-fn, no network)
- **pytz** · WIB timezone (Asia/Jakarta)

---

## 🆕 Changelog v2.2.0

**Telegram (primary focus)**
- ✨ 10 commands baru: `/alert`, `/watchlist`, `/debrief`, `/export`, `/prefs`, `/tutorial`, `/fascreen`, dll
- 💼 Portfolio AI upgrade: regex fast-path, fee integration, equity breakdown + progress bar, tanggal override
- 🔔 Swing broadcast improvements: persistent log, per-user watchlist filter, deterministic narasi button
- 🎨 UI/UX overhaul: inline keyboards di semua fitur, loading feedback, HTML-safe formatting
- 🐛 Fix parser "tutup X lot di Y" bug, SL/TP proximity false-positive

**Reliability**
- 🛡 Auto-backup DB harian dengan rotasi 7 hari
- 🔁 yfinance retry wrapper (3x exponential backoff)
- 🧪 134 unit test dengan test-data isolation (no more production wipe)
- 📐 DB migration scaffolding (`PRAGMA user_version`)

**Chart**
- 🎨 White theme dengan light-green bullish / abu bearish candle — clean & clear

**v2.1.0 (Orion rename)**
- ✨ Telegram bot MVP (10 commands)
- 🏗 Refactor modular `core/` + 3 interface layer
- 📊 Backtest di dashboard
- ⚡ 20 swing setups

---

## ⚠️ Disclaimer

> Bot ini untuk **edukasi** saja. Sinyal **bukan rekomendasi investasi**. Selalu DYOR sebelum keputusan investasi. Data delay ~15 menit (yfinance free tier).

---

## 📄 License

MIT License — feel free to fork & modify.
