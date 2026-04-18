# 🤖 Orion v2.1.0

> Multi-platform bot (Discord + Web + Telegram) untuk analisis teknikal & fundamental saham Bursa Efek Indonesia (BEI/IDX). Sebelumnya dikenal sebagai SignalBot IDX.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)
![discord.py](https://img.shields.io/badge/discord.py-2.3+-5865F2?style=flat&logo=discord&logoColor=white)
![Telegram](https://img.shields.io/badge/python--telegram--bot-21+-2CA5E0?style=flat&logo=telegram&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat&logo=fastapi&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green?style=flat)
![Status](https://img.shields.io/badge/status-active-brightgreen?style=flat)

---

## ✨ Fitur Utama

| Kategori | Fitur |
|----------|-------|
| 📊 **Teknikal** | RSI, MACD, Bollinger Band, EMA, Supertrend, Ichimoku, ADX, ATR, OBV, MFI, CMF, Stochastic, PSAR |
| 🔍 **Swing Screener** | 20 setup otomatis: VCP, Donchian, Pullback, Flat Base, Cup & Handle, Flag, dll |
| 📈 **Chart** | Candlestick + indikator PNG, Full Chart dengan Entry/SL/TP, Pattern Chart |
| 🧮 **Fundamental** | Scoring 0–100: Valuasi, Profitabilitas, Kesehatan, Growth + Graham Number |
| 🔬 **Strategy Lab** | Backtest & bandingkan 11 strategi TA dengan biaya IDX realistis |
| 🔔 **Alert Otomatis** | Breakout resistance/support setiap 15 menit jam bursa |
| 📰 **News** | RSS global (Reuters, Investing.com) + Indonesia (CNBC ID, Bisnis.com, Kontan) |
| 📚 **Edukasi** | 30 topik (teknikal, fundamental, makro, corporate action, strategi trading), kamus 30+ istilah |
| 📝 **Journal** | Log sinyal otomatis + evaluasi akurasi harian |
| 🌐 **Web Dashboard** | Dashboard real-time 60 saham: harga, signal, score, confluence, backtest |
| 🤖 **Telegram Bot** | 10 commands MVP untuk trader pemula + inline keyboards interaktif |

---

## 🏗 Arsitektur

```
┌─────────────┐    ┌──────────────────┐    ┌─────────────────┐
│  bot.py     │    │  dashboard/      │    │  telegram_bot/  │
│  (Discord)  │    │  (Web API)       │    │  (Telegram)     │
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

3 interface, 1 analysis engine. Tambah fitur analisis di `core/` → semua interface otomatis dapat.

---

## 🌐 Web Dashboard

Dashboard web FastAPI di `http://localhost:8000`:
- Tabel 60 saham watchlist dengan signal real-time
- Score 0–100 & Confluence 0–12
- Data makro: IHSG, USD/IDR, Gold, Oil
- Market Regime: BULL / BEAR / KOREKSI / SIDEWAYS
- **Backtest interaktif** dengan equity curve + per-trade chart
- Filter per sektor, sort per kolom, search kode
- Auto-refresh setiap 5 menit

---

## 🤖 Telegram Bot

Bot ramah pemula dengan 10 commands + inline keyboards:

```
/start       → Welcome + onboarding
/help        → Menu bantuan (tombol kategori)
/ping        → Latency check

/signal KODE → Analisis lengkap (tombol: Chart/S&R/FA/Detail/News)
/chart KODE  → Full chart PNG dengan Entry/SL/TP + pattern
/price KODE  → Harga terkini
/ihsg        → IHSG + makro (USDIDR/Gold/Oil)

/regime      → Kondisi pasar (Bull/Bear/Sideways)
/scan        → Scan watchlist per sektor (tombol 8 sektor)

/fa KODE     → Fundamental analysis (PE/PB/ROE/Graham)
/news        → Berita pasar (filter: Global/Indonesia)
```

**Setup:** buat bot via [@BotFather](https://t.me/BotFather) di Telegram, copy token ke `.env`, jalankan `python -m telegram_bot.main`.

---

## 📋 Discord Commands

```
!signal [KODE]            → Full TA: 12 indikator + scoring + SL/TP
!chart [KODE] [period]    → Candlestick chart PNG
!sr [KODE]                → Support & Resistance
!mtf [KODE]               → Multi-Timeframe (Daily/Weekly/4H)
!scan [sektor]            → Scan 60 saham watchlist
!swing [KODE]             → Swing screener 20 setup
!fa [KODE]                → Analisis fundamental scoring 0-100
!compare [K1] [K2]        → Perbandingan fundamental 2 saham
!fascan                   → Scan undervalue seluruh watchlist
!lab [KODE] [period]      → Strategy Lab backtest 11 strategi
!backtest [KODE] [period] → Historical simulation dengan 3-phase trailing stop
!volume [KODE]            → Scan volume spike
!dividend [KODE]          → Info dividen lengkap
!regime                   → Kondisi pasar IHSG saat ini
!sizing [KODE] [modal]    → Kalkulasi position sizing
!news [KODE/global/id]    → Berita pasar & emiten
!edu [topik]              → Materi edukasi 30 topik
!replay [KODE]            → Validasi akurasi sinyal historis
!help                     → Daftar lengkap 37 commands
```

---

## ⚙️ Setup

### 1. Clone & Install

```bash
git clone https://github.com/gencode22/signalbot-idx.git
cd signalbot-idx
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Konfigurasi `.env`

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Discord (optional kalau tidak pakai Discord bot)
DISCORD_TOKEN=your_bot_token_here
SIGNAL_CHANNEL_ID=123456789
BRIEF_CHANNEL_ID=123456789
EDU_CHANNEL_ID=123456789
ALERT_CHANNEL_ID=123456789
JOURNAL_CHANNEL_ID=123456789

# Telegram (optional kalau tidak pakai Telegram bot)
# Dapat dari @BotFather di Telegram → /newbot
TELEGRAM_TOKEN=your_telegram_bot_token_here
```

**Cara dapat Telegram token:**
1. Buka Telegram, cari `@BotFather`
2. Kirim `/newbot` → ikuti instruksi
3. Copy token yang diberikan ke `.env`

### 3. Jalankan

**Semua sekaligus (Discord + Dashboard + Telegram):**

```bash
./run.sh
# Pilih [5] untuk jalankan semua
```

**Atau terpisah:**

```bash
# Terminal 1 — Discord bot
python bot.py

# Terminal 2 — Web dashboard
uvicorn dashboard.server:app --host 127.0.0.1 --port 8000 --reload

# Terminal 3 — Telegram bot
python -m telegram_bot.main
```

---

## 📁 Struktur Project

```
signalbot-idx/
├── core/                       # Analysis engine (platform-agnostic)
│   ├── config.py               # Env vars, WATCHLIST, TIPS, EDU_TOPICS
│   ├── data.py                 # get_df, get_price, RSS news fetchers
│   ├── indicators.py           # RSI, MACD, BB, ATR, dll
│   ├── patterns.py             # Chart pattern detection
│   ├── market.py               # Market regime, confluence, adaptive weights
│   ├── swing_helpers.py        # Scoring helpers
│   ├── swing_setups.py         # 20 swing setup detectors
│   ├── swing.py                # Swing orchestrators
│   ├── fundamental.py          # FA + Graham Number
│   ├── journal.py              # SQLite journal + setup memory
│   ├── charts.py               # matplotlib chart renderers
│   ├── backtest.py             # Historical simulation
│   └── signal_engine.py        # generate_signal HUB
├── bot.py                      # Discord interface (37 commands)
├── dashboard/                  # Web dashboard (FastAPI)
│   ├── server.py
│   ├── static/ (app.js, style.css)
│   └── templates/index.html
├── telegram_bot/               # Telegram interface (10 commands MVP)
│   ├── main.py
│   ├── config.py, formatting.py, keyboards.py
│   └── handlers/ (basic, signal, market, fundamental)
├── data/                       # SQLite DB + cache (auto-generated)
├── run.sh                      # Launcher: jalankan semua service
├── requirements.txt
├── .env.example
├── CLAUDE.md                   # Dokumentasi arsitektur untuk AI coding
└── README.md
```

---

## 🕐 Jadwal Otomatis (WIB)

| Waktu | Tugas |
|-------|-------|
| 07:30 | Tip Pagi harian |
| 08:00 Senin | Weekly Lesson |
| 08:30 Senin | Weekly Fundamental Brief |
| 08:45 | Morning Brief (IHSG, makro, top pick) |
| 09:15 & 15:45 | Auto Signal Scan (top 5 BUY) |
| 09:00–16:00 | Breakout Alert setiap 15 menit |
| 12:15 | Midday Brief |
| 16:15 | Closing Brief |
| 16:30 | Evaluasi Journal |

*Catatan: Jadwal otomatis hanya berjalan di Discord bot. Telegram bot saat ini hanya menjawab command on-demand.*

---

## 🛠 Tech Stack

- **Python 3.10+** — core language
- **discord.py 2.3+** — Discord bot framework
- **python-telegram-bot 21+** — Telegram bot framework (async, long-polling)
- **FastAPI + uvicorn** — web dashboard server
- **lightweight-charts** — dashboard candlestick chart (frontend)
- **yfinance** — data OHLCV IDX (delay ~15 menit)
- **pandas / numpy** — kalkulasi indikator
- **mplfinance / matplotlib** — chart generation
- **SQLite** — signal journal storage
- **pytz** — timezone WIB (Asia/Jakarta)

---

## 🆕 Changelog v2.1.0 (Orion)

- ✨ **Telegram bot MVP** — 10 commands + inline keyboards untuk trader pemula
- 🏗 **Refactor modular** — pecah `bot.py` 14k baris ke `core/` + 3 interface layer
- 📊 **Backtest di dashboard** — equity curve + per-trade chart + setup breakdown
- 🎨 **Dashboard UI overhaul** — sticky nav tabs, top movers, slide panel detail
- ⚡ **20 swing setups** (sebelumnya 16): tambah VCP, Flat Base, 52W High Break, dll
- 🐛 **Fix IHSG regime price** + 3-phase trailing stop di backtest

---

## ⚠️ Disclaimer

> Bot ini dibuat untuk tujuan **edukasi** semata. Sinyal yang dihasilkan **bukan rekomendasi investasi resmi**. Selalu lakukan riset mandiri (DYOR) sebelum mengambil keputusan investasi.

---

## 📄 License

MIT License — feel free to fork & modify.
