# 🤖 Orion Alpha v3.0

> Bot analisis teknikal & fundamental saham Bursa Efek Indonesia (BEI/IDX) — **Telegram-first**, plus Discord bot. Web dashboard hidup di repo terpisah.

[![Telegram](https://img.shields.io/badge/Telegram-orion__idx__bot-2CA5E0?style=flat&logo=telegram&logoColor=white)](https://t.me/orion_idx_bot)
[![Discord](https://img.shields.io/badge/Discord-Community-5865F2?style=flat&logo=discord&logoColor=white)](https://discord.gg/rSAPFDgewe)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-220_tests-0A9EDC?style=flat&logo=pytest&logoColor=white)
![Version](https://img.shields.io/badge/version-3.0-cyan?style=flat)
![License](https://img.shields.io/badge/license-MIT-green?style=flat)

**Quick links:** [📱 Telegram Bot](https://t.me/orion_idx_bot) · [💬 Discord Server](https://discord.gg/rSAPFDgewe) · [🐙 GitHub](https://github.com/gencode22/orion-alpha) · [📊 Strategy methodology](docs/strategy.md) · [🧪 Backtest report](docs/backtest.md)

---

## 🌟 Highlights v3.0

**Presisi Fraksi Harga BEI/IDX & Fix Chart Historis:**
- 🇮🇩 **Presisi Fraksi Harga Resmi BEI (Tick Size):** Seluruh kalkulasi level trading (**Entry Zone**, **Stop Loss**, dan **Take Profit 1–3**) kini secara otomatis dibulatkan tepat mengikuti aturan fraksi harga resmi Bursa Efek Indonesia:
  - `< Rp 200`: Tick Rp 1
  - `Rp 200 – < Rp 500`: Tick Rp 2
  - `Rp 500 – < Rp 2.000`: Tick Rp 5
  - `Rp 2.000 – < Rp 5.000`: Tick Rp 10
  - `≥ Rp 5.000`: Tick Rp 25
  - *SL & Entry Low* dibulatkan ke bawah (*floor*); *TP1–TP3 & Entry High* dibulatkan ke atas (*ceil*).
- 📅 **Historical Chart Signal Resolution Fix:** Command `/chart KODE [tanggal]` (mis. `/chart CUAN 2026-08-12`) kini secara presisi mengevaluasi sinyal dan merender garis Entry, SL, dan TP berdasarkan tanggal historis yang diminta (sebelumnya terikat pada status sinyal hari berjalan).
- 🧪 **220 pytest unit tests** (~5s, no network) — lulus 100% termasuk pengujian pembulatan fraksi harga BEI & historical signal resolution.

---

## 🌟 Highlights v2.6

**Engine v9 (post tahap-5 cleanup):**
- 🎯 **15 active swing setup detectors** — 6 setups dropped post-walkforward (Breakout-Volume, BB-Squeeze, CupHandle, Flag-Continuation, Flat-Base, Supertrend-Flip) for persistent NEGATIVE/INSUFFICIENT verdicts; 5 added tahap 3+4 (Wyckoff-Spring, Pocket-Pivot, HL-Reversal, High-Tight-Flag, Stage2-Breakout)
- 🛡 **3-phase chandelier trail** — Phase 2 SL = max(entry, running_high − 3×ATR), Phase 3 = max(TP1, running_high − 2×ATR). Pre-fix breakeven cut tail of multi-bagger winners
- ⏱ **Per-setup MAX_HOLD** — backtest respects detector `holding_days[1]` upper bound (Stage2 90d, Pullback-Uptrend 15d, Inside-Bar 10d) instead of one global cap
- ✅ **Backtest fidelity** — weekly MTF resample + IHSG regime simulation per bar; Pullback-Uptrend now actually fires (was silently never satisfied pre-fix)
- 📡 **Hybrid ticker resolution** — non-whitelist IDX stocks resolvable via fuzzy match
- 📨 **Channel auto-post** — morning brief 08:30 + closing recap 16:30
- 📊 **0 NEGATIVE setups** across 4-fold walkforward on either universe (FLAT 8/15 CONSISTENT, BROADCAST 9/15 CONSISTENT)
- 🧪 **213 pytest tests** (~5s, no network) — incl. per-detector positive trigger + negative skip per setup

📄 Full methodology in [`docs/strategy.md`](docs/strategy.md). Auto-generated backtest report (per-stock, per-setup × 2 universes) in [`docs/backtest.md`](docs/backtest.md).

---

## 🌟 Highlights v2.5.3

**Landing pages — full marketing + UX overhaul:**
- ✍️ **Copy rewrite** semua 5 halaman public (features, pricing, about, start, index_promo) — outcome-led headlines, concrete proof points, objection-handling FAQs
- 📱 **Mobile UX audit** — CTA buttons full-width di 640px, `@media (hover: none)` disable card transforms pada touch, card body text 13→14px mobile
- ⏱ **Data delay disclaimer** — 15-min notice di pricing (inside risk block) + index_promo (data-note block dengan clock icon)
- 🎯 **New sections** — "Who is this for" audience cards, trust strips, outcome cards, stat strips di 4 halaman
- 🧭 **Explore Showcase** link di navbar semua halaman
- 📄 **`/start` page** — dedicated onboarding landing (stat strip, step-by-step guide, audience section, free tier callout)

**Reliability & housekeeping:**
- 🐛 **Free tier fix** — 3 signals/day (corrected dari dokumentasi 5 yang keliru)
- 📁 **`docs/` folder** — PDF generator scripts dipindah dari root, generated PDFs di-gitignore

---

## 🌟 Highlights v2.4.0

**IHSG /regime overhaul:**
- 📊 **TA summary section** di /regime — RSI, MACD, EMA stack, ADX, Vol, ATR, S/R dengan filter by-price
- 📈 **Auto-send IHSG chart** 3M dengan inline keyboard period selector (3M/6M/1Y/3Y)
- 🧠 **Qwen 2.5 3B interpretation** — 2-3 kalimat narasi actionable "Interpretasi Hari Ini" dengan TTL cache 10 menit + concurrency guard
- 🔧 **yfinance IHSG lag patch** — append last candle dari `fast_info` (yfinance history endpoint lag ~1 hari untuk ^JKSE)
- 🎯 **skip_levels param** di `generate_full_chart` — untuk index/SELL ga render Entry/SL/TP zones (misleading)

**Signal semantic fixes:**
- 🚪 **SELL signal bearish guidance** — menggantikan Level Trading bullish (Entry/SL/TP) yang misleading dengan exit guidance di resistance terdekat
- 🛡 **S/R filter at source** — support < price, resist > price (auto-filter di `signal_engine.py`, defensive untuk semua handler)
- 🔧 **format_swing bearish pct** — fix double-sign (+-10%) pakai `fmt_pct` auto-sign
- 🔧 **broadcast bearish pct** — fix sama pattern untuk swing alert broadcast
- 🔧 **Chart caption pattern key** — `p["pattern"]` bukan `p["name"]` (tadinya selalu "?")

**Dashboard redesign:**
- 🏠 **Landing page di `/`** — features-focused, compact intro dengan 2 main CTAs (Telegram + Discord), dashboard di `/app`
- 🎨 **Tech stack logos** via Simple Icons CDN (Python, FastAPI, pandas, NumPy, SQLite, Telegram, Discord, Gemini, Ollama)
- 🖼 **Transparent Orion Alpha logo** — konstelasi + "ORION" gold, background dihapus, 83KB (was 1.1MB)
- 🎯 **CTA unified system** — button base class + brand-colored variants (Telegram cyan, Discord blurple)
- 🐛 **Dashboard signal display fix** — mirror Telegram: hide Entry/SL/TP untuk SELL signal, chart image pass skip_levels

**Watermark & branding:**
- 💧 **Stronger chart watermark** — "O R I O N" 90pt, alpha 0.12 (was 0.04 hampir invisible)
- 🔗 **Chart Telegram URL** — `t.me/orion_idx_bot` (was `OrionIDXBot`)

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
| 🔍 **Swing Screener** | 15 setup aktif: Pullback-Uptrend, EMA200-Bounce, Donchian, VCP, Wyckoff-Spring, Pocket-Pivot, Stage2-Breakout, HTF, dll — see [`docs/strategy.md`](docs/strategy.md) |
| 📈 **Chart** | Candlestick putih-bersih, Full Chart dengan Entry/SL/TP, Pattern Chart |
| 🧮 **Fundamental** | Scoring 0–100 (Valuasi, Profitabilitas, Kesehatan, Growth) + Graham Number |
| 🔬 **Strategy Lab** | Backtest 11 strategi TA dengan biaya IDX realistis + 3-phase trailing stop |
| 🔔 **Alert Otomatis** | Swing broadcast setiap 15 menit (Pro users) + personal price alert custom |
| 💼 **Portfolio Tracker** | Track posisi dgn fee, equity breakdown, win rate, journal, CSV/XLSX export |
| 🤖 **AI Agents** | Orion Alpha AI (analisis), Portfolio AI (kelola trade natural language), Content AI |
| 📰 **News** | RSS global (Reuters, Investing.com) + Indonesia (CNBC, Bisnis.com, Kontan) |
| 📚 **Edukasi** | 30 topik, kamus 30+ istilah trading |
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

**📊 Analisis Saham (Free — 3 signal/hari)**
```
/signal KODE  Analisis lengkap + tombol [Chart/S&R/FA/Detail/News]
/today        Top 5 setup digest (scan WATCHLIST_FLAT)
/price KODE   Harga terkini
/ihsg         IHSG + makro (USDIDR/Gold/Oil)
/regime       Kondisi pasar (Bull/Bear/Sideways)
/scan [sektor] Scan watchlist (tombol 10 sektor)
/news [sumber] Berita pasar (tombol Global/ID)
```

**💎 Starter+ (Rp 49k/bulan)**
```
/chart KODE   Full chart PNG dengan Entry/SL/TP + pattern
/fa KODE      Fundamental analysis (PE/PB/ROE/Graham)
/swing KODE   Swing screener 15 setup aktif + quality score
/sizing KODE  Position sizing kalkulator
/fascan       Scan top 10 undervalue dari watchlist
/fascreen     Custom FA filter (pe<15 roe>15 score>60)
/kalkulator   Avg Down / Up / Position Size / Avg Porto
/alert        Personal price alert (set trigger custom)
/watchlist    Watchlist pribadi (max 50 saham di luar 62 default)
/edu [topik]  Materi edukasi + kamus
+ Auto swing broadcast 15-menit jam bursa
+ Closing digest 16:15 WIB Mon-Fri (full top 5)
```

**⚡ Pro (Rp 99k/bulan)**
```
/backtest KODE [1y/2y/3y]  Historical simulation swing engine
/wfbt KODE                 Walkforward (rolling OOS) backtest
/share KODE                Generate PNG signal card untuk sosial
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
/ai           Mode Orion Alpha AI umum (chat analisis saham natural)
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

### Auto Broadcast (Starter+/Pro users)

Setiap 15 menit jam bursa (09:00–16:00 WIB Senin-Jumat):
- Scan **`WATCHLIST_BROADCAST` (64 bandar/momentum)** + semua kode dari watchlist pribadi Starter+/Pro users
- Setup melewati per-setup quality gate (60–75 tergantung setup) → alert otomatis ke DM
- Tombol **[🤔 Jelasin kenapa]** — narasi deterministic reasoning + bias challenge + action item
- Per-user filter: alert saham personal cuma kekirim ke user yg add saham tsb
- Dedup 1-per-stock/day + upgrade exception (kalau quality baru ≥ existing + 15, kirim sebagai "🔼 UPGRADE")
- Plus **closing digest 16:15** Mon-Fri scan `WATCHLIST_FLAT` → top 5 setup brief broadcast ke SEMUA user (Free=preview top 3 + upgrade CTA, Starter+=full)

---

## 🌐 Web

Web dashboard + landing pages dipindah ke repo terpisah (Vercel project sendiri). Repo ini fokus ke bot saja. Dashboard tetap import dari `core/` mengikuti pola modular yang sama.

---

## 📋 Discord Commands (37) — currently inactive, reference only

> Discord interface refactored ke Cogs pattern di `discord_bot/cogs/` tapi **belum di-deploy**. Code di-maintain untuk parity reference. Semua command di bawah berfungsi dari core engine yang sama dengan Telegram.

```
!signal [KODE]           Full TA: 12 indikator + scoring + SL/TP
!chart [KODE] [period]   Candlestick chart PNG
!sr [KODE]               Support & Resistance
!mtf [KODE]              Multi-Timeframe (Daily/Weekly/4H)
!scan [sektor]           Scan 62 saham watchlist
!swing [KODE]            Swing screener 15 setup aktif
!fa [KODE]               Analisis fundamental scoring 0-100
!compare [K1] [K2]       Perbandingan fundamental 2 saham
!fascan                  Scan undervalue seluruh watchlist
!lab [KODE] [period]     Strategy Lab backtest 11 strategi
!backtest [KODE] [period] Historical simulation 3-phase chandelier trail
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
┌─────────────────┐                          ┌──────────────────┐
│ telegram_bot/   │                          │  discord_bot/    │
│ (primary)       │                          │  (Cogs)          │
└────────┬────────┘                          └────────┬─────────┘
         │                                            │
         └────────────────────┬───────────────────────┘
                              ▼
                        ┌──────────┐
                        │  core/   │ ← satu analysis engine,
                        └──────────┘   platform-agnostic
```

2 bot interface + 1 engine di repo ini. Web dashboard di repo terpisah pakai engine yang sama.

---

## ⚙️ Setup

### 1. Clone & Install

```bash
git clone https://github.com/gencode22/orion-alpha.git
cd orion-alpha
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

# Opsional Discord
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
python -m discord_bot.main      # Discord (Cogs)
python -m telegram_bot.main     # Telegram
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
│   ├── agent.py                # Orion Alpha AI (general)
│   ├── portfolio_agent.py      # Portfolio AI (owner)
│   ├── portfolio_parser.py     # Regex fast-path
│   ├── content_agent.py        # Content writer
│   ├── trading_agents.py       # Trading frameworks
│   ├── swing_explainer.py      # Deterministic narrasi swing
│   ├── threads_writer.py       # Qwen 3B Threads content generator
│   └── regime_narrator.py      # Qwen 3B /regime interpretation (TTL cache)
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
│       ├── ai_chat.py          # Mode router (Orion Alpha/Portfolio/Content/Trading)
│       ├── content_chat.py     # /content
│       ├── trading_chat.py     # /trading
│       ├── group.py            # Group chat → DM forward
│       └── admin.py            # /addpremium /checkuser
├── discord_bot/                # Discord interface — refactored Cogs pattern
│   ├── main.py                 # python -m discord_bot.main
│   ├── bot.py                  # bot instance + lifecycle
│   ├── embeds.py · views.py · helpers.py · lab.py
│   └── cogs/ (10 cogs)         # signal/market/fundamental/analysis/news/edu/journal/tasks/help/basic
├── docs/                       # PDF generator scripts (PDFs gitignored, re-generate from scripts)
│   ├── generate_commands_pdf.py
│   ├── generate_guide.py
│   └── generate_quant_presentation.py
├── bot_legacy.py               # Exact backup pre-refactor (rollback safety, not loaded)
├── tests/                      # 161 pytest tests (pure fn, no network)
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
- **google-genai + ollama** · AI agents (Gemini 2.5 Flash + Qwen 2.5 3B fallback)
- **yfinance** · OHLCV data IDX (delay ~15 menit)
- **pandas / numpy** · kalkulasi indikator
- **matplotlib / mplfinance** · chart PNG
- **openpyxl** · XLSX export dengan formatting
- **SQLite + PRAGMA user_version** · 5 DB terpisah (portfolio, alerts, prefs, signals, watchlist)
- **pytest** · 213 unit test (pure-fn, no network, ~5s) — incl. per-detector positive trigger + negative skip per setup
- **pytz** · WIB timezone (Asia/Jakarta)

---

## 🆕 Changelog v2.5.3

**Landing pages**
- ✍️ Full copy rewrite 5 halaman: outcome-led headlines, concrete proof points, FAQ objection handling
- 📱 Mobile UX audit: CTA full-width 640px, `hover: none` card transforms, card text 13→14px mobile
- ⏱ 15-min data delay disclaimer: pricing + index_promo
- 🎯 New sections: audience cards (3 pages), trust strips, outcome cards, stat strips
- 📄 `/start` page: dedicated onboarding flow
- 🧭 Explore Showcase link di navbar semua halaman

**Fixes**
- 🐛 Free tier: 3 signals/day (was mis-documented as 5)
- 📁 `docs/` folder: PDF scripts pindah dari root, PDFs di-gitignore

---

## 🆕 Changelog v2.4.0

**IHSG /regime**
- 📊 TA summary section (RSI, MACD, EMA stack, ADX, Vol, ATR, S/R filtered)
- 📈 Auto-send IHSG chart 3M dengan period selector (3M/6M/1Y/3Y)
- 🧠 Qwen 2.5 3B interpretation 2-3 kalimat + TTL cache 10 menit + concurrency guard
- 🔧 yfinance ^JKSE lag patch via `Ticker.fast_info` (append last candle)
- 🎯 `skip_levels` param di `generate_full_chart` untuk index/SELL

**Signal semantic fixes**
- 🚪 SELL signal: hide bullish Entry/SL/TP, tampilkan bearish guidance (resistance exit)
- 🛡 S/R filter at source di `signal_engine` (prevent wrong-side levels downstream)
- 🔧 `format_swing` bearish pct sign fix (no more `+-10%`)
- 🔧 `broadcast.py` bearish pct sign fix (same pattern)
- 🔧 Chart caption pattern key (`p["pattern"]` bukan `p["name"]`)

**Dashboard**
- 🏠 Landing page di `/` (features), dashboard moved ke `/app`
- 🎨 Tech stack logos via Simple Icons CDN (9 logo brand)
- 🖼 Transparent Orion Alpha logo (gold constellation + text, 83KB)
- 🎯 Unified CTA system: Telegram (cyan) + Discord (blurple) brand buttons
- 🐛 SELL signal handling di dashboard (mirror Telegram fix)
- 🐛 `api_chart_image` skip_levels untuk IHSG/SELL

**Chart**
- 💧 Stronger watermark "O R I O N" (alpha 0.04 → 0.12)
- 🔗 Telegram URL `t.me/orion_idx_bot`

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
- 🧪 161 unit test dengan test-data isolation (no more production wipe)
- 📐 DB migration scaffolding (`PRAGMA user_version`)

**Chart**
- 🎨 White theme dengan light-green bullish / abu bearish candle — clean & clear

**v2.1.0 (Orion Alpha rename)**
- ✨ Telegram bot MVP (10 commands)
- 🏗 Refactor modular `core/` + 3 interface layer
- 📊 Backtest di dashboard
- ⚡ 20 swing setups (legacy — sekarang 15 active post tahap-5 cleanup)

---

## ⚠️ Disclaimer

> Bot ini untuk **edukasi** saja. Sinyal **bukan rekomendasi investasi**. Selalu DYOR sebelum keputusan investasi. Data delay ~15 menit (yfinance free tier).

---

## 📄 License

MIT License — feel free to fork & modify.
